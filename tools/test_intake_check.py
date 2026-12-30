# -*- coding: utf-8 -*-
"""
test_intake_check.py — exam for tools/intake_check.py (safe intake gate, 2026-12-13)

Every preset/sample the owner downloads by hand (e.g. from presetshare.com) must pass
this gate before it enters Virasat: virus scan + archive checks + no executables +
source/licence record. Fail closed.

Run: .venv/bin/python -m pytest -q tools/test_intake_check.py
"""
from __future__ import annotations

import io
import json
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import intake_check as ic  # noqa: E402

SRC = "https://presetshare.com/p26152"
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64
EICAR = (b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*")
MACHO = b"\xcf\xfa\xed\xfe" + b"\x00" * 60


def clean_scanner(path):
    return {"ok": True, "infected": False, "detail": "fake: clean", "engine": "fake"}


def infected_scanner(path):
    return {"ok": True, "infected": True, "detail": "fake: Eicar FOUND", "engine": "fake"}


def missing_scanner(path):
    return {"ok": False, "infected": False, "detail": "clamscan not found", "engine": None}


def make_zip(path, entries):
    """entries: list of (name, bytes) or (ZipInfo, bytes)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            z.writestr(name, data)
    return path


def run(tmp_path, f, scanner=clean_scanner, license="unknown", **kw):
    dest = tmp_path / "intake"
    rep = ic.check_file(f, source=SRC, license=license, dest_root=dest, scanner=scanner, **kw)
    return rep, dest


def nothing_stored(dest):
    return not dest.exists() or not any(p.is_file() for p in dest.rglob("*"))


# ---------- accept path ----------

def test_clean_wav_accepted_copied_and_manifest(tmp_path):
    f = tmp_path / "kick.wav"
    f.write_bytes(WAV)
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "ACCEPT", rep
    assert rep["sha256"] == ic.sha256_file(f)
    store = Path(rep["stored_at"])
    assert store.is_dir() and dest in store.parents
    assert (store / "files" / "kick.wav").read_bytes() == WAV
    man = json.loads((store / "manifest.json").read_text())
    for k in ("source", "license", "sha256", "checked_at", "files", "scanner", "publish_ok", "original_name"):
        assert k in man, k
    assert man["source"] == SRC and man["original_name"] == "kick.wav"
    assert man["files"] == ["kick.wav"]


def test_clean_zip_of_presets_extracted(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("Pads/warm.vital", b'{"preset":1}'),
                                         ("Pads/warm.fxp", b"CcnK" + b"\x00" * 40),
                                         ("readme.txt", b"hello")])
    rep, _ = run(tmp_path, f)
    assert rep["verdict"] == "ACCEPT", rep
    store = Path(rep["stored_at"]) / "files"
    assert (store / "Pads" / "warm.vital").read_bytes() == b'{"preset":1}'
    assert sorted(rep["files"]) == ["Pads/warm.fxp", "Pads/warm.vital", "readme.txt"]


def test_open_licence_sets_publish_ok(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    for lic, ok in (("CC0", True), ("cc0-1.0", True), ("CC-BY-4.0", True),
                    ("public domain", True), ("unknown", False), ("", False),
                    ("presetshare personal use", False)):
        rep, _ = run(tmp_path, f, license=lic)
        assert rep["verdict"] == "ACCEPT"
        assert rep["publish_ok"] is ok, (lic, rep["publish_ok"])


def test_same_file_twice_is_idempotent(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    r1, _ = run(tmp_path, f)
    r2, _ = run(tmp_path, f)
    assert r1["stored_at"] == r2["stored_at"]


# ---------- reject paths (fail closed, nothing stored) ----------

def test_scanner_says_infected_rejects(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    rep, dest = run(tmp_path, f, scanner=infected_scanner)
    assert rep["verdict"] == "REJECT" and any("virus" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_scanner_missing_fails_closed(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    rep, dest = run(tmp_path, f, scanner=missing_scanner)
    assert rep["verdict"] == "REJECT" and any("scanner" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_zip_slip_rejected(tmp_path):
    f = make_zip(tmp_path / "evil.zip", [("../../evil.wav", WAV)])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT" and any("path" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)
    assert not (tmp_path / "evil.wav").exists() and not (tmp_path.parent / "evil.wav").exists()


def test_absolute_path_in_zip_rejected(tmp_path):
    f = make_zip(tmp_path / "abs.zip", [("/etc/evil.wav", WAV)])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT"
    assert nothing_stored(dest)


def test_symlink_entry_rejected(tmp_path):
    f = tmp_path / "link.zip"
    zi = zipfile.ZipInfo("pad.vital")
    zi.create_system = 3
    zi.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(f, "w") as z:
        z.writestr(zi, "/etc/passwd")
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT" and any("link" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_executable_disguised_as_preset_rejected_by_magic(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("bass.vital", MACHO)])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT" and any("executable" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


@pytest.mark.parametrize("name,data", [
    ("run.command", b"#!/bin/sh\necho hi\n"),
    ("setup.exe", b"MZ" + b"\x00" * 60),
    ("Installer.pkg", b"xar!" + b"\x00" * 20),
    ("Synth.vst3/Contents/MacOS/Synth", MACHO),
    ("plugin.component/x", b"data"),
    ("helper.sh", b"echo hi"),
    ("tool.py", b"print(1)"),
    ("lib.dylib", MACHO),
    ("thing.xyz", b"unknown type"),
    ("Pad.wav", b"#!/bin/sh\nrm -rf ~\n"),
])
def test_disallowed_member_rejected(tmp_path, name, data):
    f = make_zip(tmp_path / "pack.zip", [("ok.wav", WAV), (name, data)])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT", (name, rep)
    assert nothing_stored(dest)


def test_single_executable_file_rejected(tmp_path):
    f = tmp_path / "preset.fxp"
    f.write_bytes(MACHO)
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT"
    assert nothing_stored(dest)


def test_nested_archive_rejected(tmp_path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("a.wav", WAV)
    f = make_zip(tmp_path / "outer.zip", [("inner.zip", inner.getvalue())])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT" and any("nested" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_zip_bomb_ratio_rejected(tmp_path):
    f = make_zip(tmp_path / "bomb.zip", [("big.wav", b"\x00" * (5 * 1024 * 1024))])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT" and any("bomb" in r.lower() or "ratio" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_total_size_limit(tmp_path):
    f = make_zip(tmp_path / "big.zip", [("a.wav", WAV + b"x" * 5000), ("b.wav", WAV + b"y" * 5000)])
    rep, dest = run(tmp_path, f, max_total_bytes=4000)
    assert rep["verdict"] == "REJECT" and any("size" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_too_many_entries(tmp_path):
    f = make_zip(tmp_path / "many.zip", [("f%03d.wav" % i, WAV) for i in range(30)])
    rep, dest = run(tmp_path, f, max_entries=20)
    assert rep["verdict"] == "REJECT" and any("entries" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


def test_corrupt_zip_rejected(tmp_path):
    f = tmp_path / "broken.zip"
    f.write_bytes(b"PK\x03\x04garbage")
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT"
    assert nothing_stored(dest)


def test_missing_source_rejected(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    rep = ic.check_file(f, source="", license="CC0", dest_root=tmp_path / "intake", scanner=clean_scanner)
    assert rep["verdict"] == "REJECT" and any("source" in r.lower() for r in rep["reasons"])


def test_input_file_never_modified(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("a.wav", WAV)])
    before = ic.sha256_file(f)
    run(tmp_path, f)
    assert ic.sha256_file(f) == before and f.exists()


def test_empty_script_member_still_rejected(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("ok.wav", WAV), ("run.command", b"")])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT", rep
    assert nothing_stored(dest)


def test_zip_renamed_as_preset_is_inspected(tmp_path):
    f = make_zip(tmp_path / "pack.vital", [("ok.wav", WAV), ("run.command", b"#!/bin/sh\n")])
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT", rep
    assert nothing_stored(dest)


def test_other_archive_formats_rejected(tmp_path):
    f = tmp_path / "pack.rar"
    f.write_bytes(b"Rar!\x1a\x07\x00" + b"\x00" * 20)
    rep, dest = run(tmp_path, f)
    assert rep["verdict"] == "REJECT"
    assert nothing_stored(dest)


def test_nested_folders_fully_extracted_and_dirs_not_listed(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("A/", b""), ("A/B/deep.wav", WAV), ("A/top.fxp", b"CcnK")])
    rep, _ = run(tmp_path, f)
    assert rep["verdict"] == "ACCEPT", rep
    store = Path(rep["stored_at"]) / "files"
    assert (store / "A" / "B" / "deep.wav").read_bytes() == WAV
    assert sorted(rep["files"]) == ["A/B/deep.wav", "A/top.fxp"]
    assert not any(p.name.startswith("tmp") for p in Path(rep["stored_at"]).iterdir())


def test_str_paths_and_default_dest(tmp_path, monkeypatch):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    monkeypatch.setattr(ic, "DEFAULT_DEST", tmp_path / "default_intake")
    rep = ic.check_file(str(f), source=SRC, license="CC0", scanner=clean_scanner)
    assert rep["verdict"] == "ACCEPT"
    assert (tmp_path / "default_intake") in Path(rep["stored_at"]).parents


# ---------- real ClamAV ----------

@pytest.mark.skipif(shutil.which("clamscan") is None, reason="clamscan not installed")
def test_real_clamscan_catches_eicar(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_bytes(EICAR)
    rep, dest = run(tmp_path, f, scanner=ic.clamscan_scan)
    assert rep["verdict"] == "REJECT" and any("virus" in r.lower() for r in rep["reasons"])
    assert nothing_stored(dest)


@pytest.mark.skipif(shutil.which("clamscan") is None, reason="clamscan not installed")
def test_real_clamscan_catches_eicar_inside_zip(tmp_path):
    f = make_zip(tmp_path / "pack.zip", [("readme.txt", EICAR)])
    rep, dest = run(tmp_path, f, scanner=ic.clamscan_scan)
    assert rep["verdict"] == "REJECT"
    assert nothing_stored(dest)


@pytest.mark.skipif(shutil.which("clamscan") is None, reason="clamscan not installed")
def test_real_clamscan_clean_file(tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(WAV)
    rep, _ = run(tmp_path, f, scanner=ic.clamscan_scan)
    assert rep["verdict"] == "ACCEPT", rep
    assert "ClamAV" in json.dumps(rep["scanner"])


# ---------- CLI ----------

def test_cli_exit_codes_and_json(tmp_path):
    tool = Path(ic.__file__)
    good = tmp_path / "a.wav"
    good.write_bytes(WAV)
    bad = make_zip(tmp_path / "bad.zip", [("../x.wav", WAV)])
    env_dest = str(tmp_path / "intake")
    base = [sys.executable, str(tool), "--source", SRC, "--license", "CC0", "--dest", env_dest, "--fake-clean-scanner"]
    p = subprocess.run(base + [str(good)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["verdict"] == "ACCEPT"
    p = subprocess.run(base + [str(bad)], capture_output=True, text=True)
    assert p.returncode == 1
    assert json.loads(p.stdout)["verdict"] == "REJECT"
