# -*- coding: utf-8 -*-
"""
intake_check.py — ਸੁਰੱਖਿਅਤ ਦਾਖਲਾ: safe intake gate for downloaded presets / samples (2026-12-13)

Every preset or sample the owner downloads BY HAND (e.g. one preset from presetshare.com,
whose terms forbid scraping/bulk download) goes through this gate before Virasat uses it.

    .venv/bin/python tools/intake_check.py ~/Downloads/pack.zip \
        --source https://presetshare.com/p26152 --license "presetshare personal use"

Fail closed. Order of checks:
  1. source must be non-empty.
  2. virus scan of the ORIGINAL file (ClamAV clamscan, scans inside archives). Scanner
     missing or erroring -> REJECT. Infected -> REJECT (reason mentions "virus").
  3. if zip: inspect every entry WITHOUT extracting first:
       - absolute path or ".." component -> REJECT ("unsafe path")
       - symlink entry (S_ISLNK on external_attr >> 16) -> REJECT ("symlink")
       - more than max_entries entries -> REJECT ("too many entries")
       - sum of file_size > max_total_bytes -> REJECT ("total size")
       - any entry with file_size / max(compress_size,1) > max_ratio -> REJECT ("zip bomb ratio")
       - nested archive (.zip .rar .7z .tar .gz .tgz .bz2 .xz .dmg .iso) -> REJECT ("nested archive")
       - each member path + its first bytes go through member_problem()
     corrupt zip (zipfile.BadZipFile) -> REJECT.
     not a zip: the single file goes through member_problem().
  4. only if everything passed: copy/extract into dest_root/<sha256[:12]>/files/ and write
     dest_root/<sha256[:12]>/manifest.json. On any REJECT nothing is written to dest_root.
     Extract to a temp dir inside dest_root first, then rename into place (atomic-ish).
  The input file is never modified, moved or executed.

Python 3.9 (the repo's .venv): no `match`, no `X | Y` at runtime. Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable, Dict, List, Optional
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = Path(os.environ.get("AMRIT_INTAKE_DIR", str(ROOT / "media_library" / "intake")))

# Allowlist (lower-case suffix). Anything else -> REJECT ("not allowed type").
ALLOWED_EXT = {
    # audio / midi
    ".wav", ".aif", ".aiff", ".flac", ".mp3", ".ogg", ".mid", ".midi",
    # synth presets / banks / sampler formats (data, not code)
    ".vital", ".vitalbank", ".vitaltable", ".fxp", ".fxb", ".serumpreset", ".h2p",
    ".nmsv", ".ksd", ".adg", ".adv", ".sf2", ".sfz", ".fst", ".xpf",
    # docs / images / data
    ".txt", ".md", ".pdf", ".png", ".jpg", ".jpeg", ".json", ".xml",
}
ARCHIVE_EXT = {".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".dmg", ".iso"}
# Bundle dirs that are code even though they look like folders.
CODE_BUNDLE_SUFFIXES = {".app", ".vst", ".vst3", ".component", ".aaxplugin", ".bundle", ".plugin", ".framework"}
# Magic bytes of executables / installers (check the FIRST bytes of every file).
EXEC_MAGIC = (
    b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce",  # Mach-O
    b"\xca\xfe\xba\xbe",  # Mach-O fat / Java class
    b"\x7fELF", b"MZ", b"#!", b"xar!",
)
OPEN_LICENCES = ("cc0", "cc-by", "cc by", "public domain", "publicdomain")

def sha256_file(path) -> str:
    """Hex sha256 of a file, read in chunks."""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
    return hasher.hexdigest()

def clamscan_scan(path) -> Dict:
    """Run `clamscan --no-summary --scan-archive=yes <path>` (never shell=True).

    Return {"ok": bool, "infected": bool, "detail": str, "engine": str|None}.
    clamscan exit codes: 0 clean, 1 virus found, 2 error.
    - clamscan not on PATH -> ok False, detail "clamscan not found".
    - exit 2 or timeout (300 s) -> ok False.
    - engine = first line of `clamscan --version` (e.g. "ClamAV 1.5.5/28209/...").
    """
    try:
        # Check if clamscan exists
        if shutil.which("clamscan") is None:
            return {"ok": False, "infected": False, "detail": "clamscan not found", "engine": None}

        # Get engine version
        version_proc = subprocess.run(
            ["clamscan", "--version"],
            capture_output=True, text=True, timeout=300
        )
        engine = version_proc.stdout.splitlines()[0] if version_proc.returncode == 0 else None

        # Run scan
        # Note: The requirement says "clamscan --no-summary --scan-archive=yes <path>"
        # We must use a list for argv and never shell=True.
        scan_proc = subprocess.run(
            ["clamscan", "--no-summary", "--scan-archive=yes", str(path)],
            capture_output=True, timeout=300
        )

        if scan_proc.returncode == 0:
            return {"ok": True, "infected": False, "detail": "clean", "engine": engine}
        elif scan_proc.returncode == 1:
            found = [ln.strip() for ln in scan_proc.stdout.decode("utf-8", "replace").splitlines() if ln.strip().endswith("FOUND")]
            return {"ok": True, "infected": True, "detail": "; ".join(found) or "virus found", "engine": engine}
        else:
            return {"ok": False, "infected": False, "detail": f"clamscan error code {scan_proc.returncode}", "engine": engine}

    except subprocess.TimeoutExpired:
        return {"ok": False, "infected": False, "detail": "clamscan timed out", "engine": None}
    except Exception as e:
        return {"ok": False, "infected": False, "detail": str(e), "engine": None}

def member_problem(name: str, head: bytes) -> Optional[str]:
    """Return a reason string if this member (posix path inside the pack, or a single file
    name) is not allowed, else None.
      - any path part whose suffix is in CODE_BUNDLE_SUFFIXES -> "code bundle: ..."
      - suffix in ARCHIVE_EXT -> "nested archive: ..."
      - suffix not in ALLOWED_EXT -> "not allowed type: ..."
      - head starts with any EXEC_MAGIC -> "executable content: ..." (even for .wav/.vital)
    Directory entries (name ends with "/") -> None.
    """
    if name.endswith("/"):
        return None

    path_parts = PurePosixPath(name).parts

    # Requirement 6: check every path part for CODE_BUNDLE_SUFFIXES before the extension allowlist
    for part in path_parts:
        # Use os.path.splitext to get the extension of each part
        _, ext = os.path.splitext(part)
        if ext.lower() in CODE_BUNDLE_SUFFIXES:
            return f"code bundle: {part}"

    # Standard checks
    _, ext = os.path.splitext(name)
    ext_lower = ext.lower()

    if ext_lower in ARCHIVE_EXT:
        return f"nested archive: {name}"

    if ext_lower not in ALLOWED_EXT:
        return f"not allowed type: {name}"

    for magic in EXEC_MAGIC:
        if head.startswith(magic):
            return f"executable content: {name}"

    return None

def is_open_licence(license: str) -> bool:
    """True for CC0 / CC-BY* / public domain (case-insensitive, substring of OPEN_LICENCES)."""
    l_lower = license.lower()
    for lic in OPEN_LICENCES:
        if lic.lower() in l_lower:
            return True
    return False

def check_file(path, source: str, license: str, dest_root=None,
               scanner: Callable[[Path], Dict] = clamscan_scan,
               max_entries: int = 2000, max_total_bytes: int = 2 * 1024 ** 3,
               max_ratio: float = 100.0) -> Dict:
    """Run the gate. Returns a report dict that ALWAYS has:
        verdict "ACCEPT"|"REJECT", reasons [str], sha256, source, license,
        publish_ok bool, scanner (dict from scanner), files [posix paths], stored_at str|None.
    On ACCEPT also writes manifest.json (keys: source, license, sha256, checked_at (ISO UTC),
    files, scanner, publish_ok, original_name) and returns stored_at = that folder.
    Same input twice -> same stored_at (overwrite/keep, never a duplicate folder).
    """
    path = Path(path)
    dest_root = Path(dest_root) if dest_root is not None else Path(DEFAULT_DEST)
    reasons = []  # type: List[str]
    sha256 = sha256_file(path)

    if not (source or "").strip():
        reasons.append("source must be non-empty")

    # 2. virus scan of the original file
    scan_res = scanner(path)
    if not scan_res.get("ok"):
        reasons.append("scanner error (fail closed): %s" % scan_res.get("detail"))
    elif scan_res.get("infected"):
        reasons.append("virus detected: %s" % scan_res.get("detail"))

    # 3. archive inspection. Detect zips by content, not by name (a zip renamed .vital).
    is_zip = zipfile.is_zipfile(path) or path.suffix.lower() == ".zip"
    files = []  # type: List[str]
    if is_zip:
        try:
            with zipfile.ZipFile(path, "r") as z:
                entries = z.infolist()
                if len(entries) > max_entries:
                    reasons.append("too many entries: %d > %d" % (len(entries), max_entries))
                total = 0
                for zi in entries:
                    name = zi.filename
                    parts = PurePosixPath(name).parts
                    if name.startswith("/") or "\\" in name or ".." in parts or (parts and ":" in parts[0]):
                        reasons.append("unsafe path: %s" % name)
                        continue
                    if stat.S_ISLNK(zi.external_attr >> 16):
                        reasons.append("symlink entry: %s" % name)
                        continue
                    if zi.is_dir():
                        prob = member_problem(name.rstrip("/") + "/x.txt", b"")  # catch Foo.app/ dirs
                        if prob and prob.startswith("code bundle"):
                            reasons.append(prob)
                        continue
                    total += zi.file_size
                    if zi.file_size / max(zi.compress_size, 1) > max_ratio:
                        reasons.append("zip bomb ratio: %s" % name)
                        continue
                    with z.open(zi) as fh:
                        head = fh.read(8)
                    prob = member_problem(name, head)
                    if prob:
                        reasons.append(prob)
                    files.append(str(PurePosixPath(name)))
                if total > max_total_bytes:
                    reasons.append("total size %d > %d bytes" % (total, max_total_bytes))
        except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError, OSError) as e:
            reasons.append("corrupt or unreadable zip: %s" % e)
    else:
        with open(path, "rb") as fh:
            head = fh.read(8)
        prob = member_problem(path.name, head)
        if prob:
            reasons.append(prob)
        files = [path.name]

    report = {
        "verdict": "REJECT" if reasons else "ACCEPT",
        "reasons": reasons,
        "sha256": sha256,
        "source": source,
        "license": license,
        "publish_ok": False,
        "scanner": scan_res,
        "files": files if not reasons else [],
        "stored_at": None,
    }
    if reasons:
        return report  # nothing written anywhere

    # 4. ACCEPT: build in a temp dir inside dest_root, then rename into place.
    report["publish_ok"] = is_open_licence(license)
    store = dest_root / sha256[:12]
    dest_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".tmp_intake_", dir=str(dest_root)))
    try:
        fdir = tmp / "files"
        fdir.mkdir()
        if is_zip:
            with zipfile.ZipFile(path, "r") as z:
                for zi in z.infolist():
                    if zi.is_dir():
                        continue
                    out = fdir.joinpath(*PurePosixPath(zi.filename).parts)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(zi) as src, open(out, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        else:
            shutil.copyfile(path, fdir / path.name)
        manifest = {
            "source": source,
            "license": license,
            "sha256": sha256,
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "files": files,
            "scanner": scan_res,
            "publish_ok": report["publish_ok"],
            "original_name": path.name,
        }
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        if store.exists():
            shutil.rmtree(store)
        tmp.rename(store)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    report["stored_at"] = str(store)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    """CLI: intake_check.py FILE --source URL [--license TEXT] [--dest DIR]
    Prints the report as JSON (ensure_ascii=False, indent=2) on stdout.
    Exit 0 on ACCEPT, 1 on REJECT.
    Hidden test flag --fake-clean-scanner (argparse.SUPPRESS help) uses a scanner that
    always returns clean — only for tools/test_intake_check.py."""

    parser = argparse.ArgumentParser(prog="intake_check.py")
    parser.add_argument("file", help="Input file path")
    parser.add_argument("--source", required=True, help="Source URL")
    parser.add_argument("--license", default="unknown", help="License text")
    parser.add_argument("--dest", default=str(DEFAULT_DEST), help="Destination root")
    parser.add_argument("--fake-clean-scanner", action="store_true", help=argparse.SUPPRESS)

    args = parser.parse_args(argv)

    scanner = clamscan_scan
    if args.fake_clean_scanner:
        def fake_scanner(p):
            return {"ok": True, "infected": False, "detail": "fake: clean", "engine": "fake"}
        scanner = fake_scanner

    dest_root = Path(args.dest)

    report = check_file(
        Path(args.file),
        args.source,
        args.license,
        dest_root=dest_root,
        scanner=scanner
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["verdict"] == "ACCEPT" else 1

if __name__ == "__main__":
    sys.exit(main())
