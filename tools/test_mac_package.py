"""
test_mac_package.py — the Mac download (packaging/mac/build_dmg.sh) is what we say it is.
ਮੈਕ ਵਾਲੀ download ਦੀ ਜਾਂਚ: ਅੰਦਰ ਸਹੀ ਚੀਜ਼ਾਂ ਹਨ, ਨਿੱਜੀ data ਅਤੇ keys ਨਹੀਂ.

Run:  .venv/bin/python -m pytest -q tools/test_mac_package.py          (after packaging/mac/build_dmg.sh)
      VIRASAT_E2E=1 … also does a real first-run install into a temp folder and opens every tab offscreen (~5 min)

Why the design is a launcher and not a frozen app: the Studio writes its data next to its code (amrit_paths.ROOT)
and installs optional AI with `python -m pip install` (demucs, audio-separator, yt-dlp). Inside a signed .app the
code folder is read-only and a frozen app has no pip. So the .app carries the code + uv, and the first launch puts
code, Python 3.12 and the libraries in ~/Library/Application Support/Amrit Virasat/.
"""
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP = DIST / "Amrit Virasat.app"
RES = APP / "Contents" / "Resources"

pytestmark = pytest.mark.skipif(not APP.exists(), reason="build first: packaging/mac/build_dmg.sh")


def info():
    return plistlib.loads((APP / "Contents" / "Info.plist").read_bytes())


def test_info_plist_keys():
    p = info()
    assert p["CFBundleIdentifier"] == "com.sevabots.virasat"
    assert p["CFBundleName"] == "Amrit Virasat"
    assert p["CFBundleShortVersionString"] == (RES / "VERSION").read_text().strip()
    assert p["NSMicrophoneUsageDescription"]          # recording needs it, else macOS refuses the microphone
    assert p["CFBundleIconFile"] and (RES / (p["CFBundleIconFile"] + ".icns")).exists()
    exe = APP / "Contents" / "MacOS" / p["CFBundleExecutable"]
    assert exe.exists() and os.access(exe, os.X_OK)


def test_launcher_is_valid_bash():
    exe = APP / "Contents" / "MacOS" / info()["CFBundleExecutable"]
    assert subprocess.run(["bash", "-n", str(exe)]).returncode == 0
    # without mac_identity.py the menu bar says "python" and the Dock shows a blank icon (seen 2026-11-25)
    assert "mac_identity.py" in exe.read_text() and (RES / "mac_identity.py").exists()


def test_code_inside_and_personal_data_outside():
    app = RES / "app"
    for need in ("main_v5.py", "amrit_paths.py", "requirements.txt", "studio", "engines", "i18n", "assets", "LICENSE"):
        assert (app / need).exists(), need
    for never in ("audiobooks", "notebooks", "test_artifacts", "_archive", ".git", ".venv", "profile_update.bundle"):
        assert not (app / never).exists(), never
    assert not any(p.name.startswith("notebooks") for p in app.iterdir())


def test_uv_is_bundled_for_apple_silicon():
    uv = RES / "bin" / "uv"
    assert uv.exists() and os.access(uv, os.X_OK)
    assert "arm64" in subprocess.run(["file", str(uv)], capture_output=True, text=True).stdout


def test_no_keys_in_the_bundle():
    if not shutil.which("gitleaks"):
        pytest.skip("gitleaks not installed")
    r = subprocess.run(["gitleaks", "dir", "--no-banner", "--redact", str(RES / "app")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]


def test_signature_seals_the_bundle():
    r = subprocess.run(["codesign", "--verify", "--deep", "--strict", str(APP)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr        # a broken seal shows users "damaged, move to bin"


def test_dmg_exists_and_verifies():
    v = (RES / "VERSION").read_text().strip()
    dmg = DIST / f"AmritVirasat-{v}-arm64.dmg"
    assert dmg.exists()
    assert subprocess.run(["hdiutil", "verify", str(dmg)], capture_output=True).returncode == 0


@pytest.mark.skipif(os.environ.get("VIRASAT_E2E") != "1", reason="slow: set VIRASAT_E2E=1")
def test_first_run_installs_and_every_tab_opens(tmp_path):
    home = tmp_path / "Amrit Virasat"
    env = {**os.environ, "VIRASAT_HOME": str(home), "VIRASAT_SETUP_ONLY": "1", "VIRASAT_FORCE_STATIC_FFMPEG": "1"}
    exe = APP / "Contents" / "MacOS" / info()["CFBundleExecutable"]
    r = subprocess.run([str(exe)], env=env, timeout=1800)
    log = (home / "logs" / "launch.log").read_text()
    assert r.returncode == 0, log[-3000:]
    py = home / "venv" / "bin" / "python"
    assert "Python 3.12" in subprocess.run([str(py), "-V"], capture_output=True, text=True).stdout
    assert subprocess.run([str(py), "-m", "pip", "--version"]).returncode == 0     # 📦 Install best AI uses pip
    for tool in ("ffmpeg", "ffprobe"):                # the no-Homebrew path: static-ffmpeg linked into bin/
        out = subprocess.run([str(home / "bin" / tool), "-version"], capture_output=True, text=True).stdout
        assert out.startswith(f"{tool} version"), tool
    sp = next((home / "venv" / "lib").glob("python3.12/site-packages"))
    assert not list(sp.glob("pyside6_webengine*")), "WebEngine (683 MB) is never imported: keep it out"
    assert list(sp.glob("pyside6_addons*")), "QtMultimedia (video preview, audio) lives in Addons"
    # libraries must WORK, not just import: librosa 0.10.1 imported fine and then failed on first use
    # (pkg_resources missing in Python 3.12 venvs), so every music tool fell back quietly (2026-11-25)
    use = ("import numpy as np, librosa, noisereduce, soundfile, pyloudnorm, faster_whisper\n"
           "y = np.sin(2 * np.pi * 293.66 * np.arange(22050) / 22050).astype('float32')\n"
           "assert librosa.feature.chroma_stft(y=y, sr=22050).shape[0] == 12\n"
           "assert abs(librosa.note_to_hz('D4') - 293.66) < 0.1\n"
           "noisereduce.reduce_noise(y=y, sr=22050)\n"
           "import subprocess, tempfile, os, faster_whisper.audio as fa\n"      # PyAV 16+ broke decode (2026-11-25)
           "mp3 = os.path.join(tempfile.mkdtemp(), 't.mp3')\n"
           "subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=1', mp3], check=True)\n"
           "assert len(fa.decode_audio(mp3)) > 8000\n"
           "print('libraries work')")
    r_use = subprocess.run([str(py), "-W", "ignore", "-c", use], capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{home / 'bin'}:{os.environ['PATH']}"})
    assert r_use.returncode == 0, r_use.stderr[-1500:]
    # second launch must not reinstall
    r2 = subprocess.run([str(exe)], env=env, timeout=120)
    assert r2.returncode == 0 and "installing" not in (home / "logs" / "launch.log").read_text()[len(log):]
    smoke = subprocess.run([str(py), "tools/test_gui_smoke.py"], cwd=home / "app", timeout=900,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PATH": f"{home / 'bin'}:{os.environ['PATH']}"},
                           capture_output=True, text=True)
    assert smoke.returncode == 0, (smoke.stdout + smoke.stderr)[-3000:]
