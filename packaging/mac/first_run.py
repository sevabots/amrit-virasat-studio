"""First-launch setup for Amrit Virasat.app (run by launcher.sh with uv's managed Python 3.12).

Makes venv/ (with pip, because '📦 Install best AI' and the yt-dlp updater use `python -m pip`), installs
requirements.txt, and makes sure ffmpeg + ffprobe exist (Homebrew's if present, else static-ffmpeg's arm64 builds
linked into bin/). Shows a small window with the live output; --no-window prints it instead (tests).
Exit 0 = ready. Any failure leaves venv/.req_hash unwritten, so the next launch tries again.
"""
import argparse
import os
import queue
import shutil
import subprocess
import sys
import threading
import platform
from pathlib import Path


def steps(a):
    py = str(Path(a.venv) / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
    yield "Making the Python environment", [a.uv, "venv", "--seed", "--allow-existing", "--python", sys.executable, a.venv]
    yield "Installing the Studio's libraries (about 1 GB, a few minutes)", [a.uv, "pip", "install", "--python", py, "-r",
                                                                        str(Path(a.app) / "requirements.txt")]
    # VIRASAT_FORCE_STATIC_FFMPEG=1: tests take the no-Homebrew path on a Mac that has Homebrew's ffmpeg
    if os.environ.get("VIRASAT_FORCE_STATIC_FFMPEG") or not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        yield "Getting ffmpeg", [a.uv, "pip", "install", "--python", py, "static-ffmpeg"]
        link = ("import static_ffmpeg.run as r, os, shutil, sys\n"
                "f, p = r.get_or_fetch_platform_executables_else_raise()\n"
                "for src, name in ((f, 'ffmpeg'), (p, 'ffprobe')):\n"
                "    dst = os.path.join(sys.argv[1], name + ('.exe' if os.name == 'nt' else ''))\n"
                "    os.path.lexists(dst) and os.remove(dst)\n"
                "    shutil.copy2(src, dst) if os.name == 'nt' else os.symlink(src, dst)\n"
                "print('ffmpeg ready:', f)\n")
        yield "Linking ffmpeg", [py, "-c", link, a.bin]


def run_all(a, say):
    for title, cmd in steps(a):
        say(f"\n▶ {title}\n")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            say(line)
        if p.wait() != 0:
            say(f"\n✗ failed: {title} (exit {p.returncode})\n")
            return False
    say("\n✓ Ready. Opening the Studio…\n")
    return True


def main():
    ap = argparse.ArgumentParser()
    for k in ("uv", "venv", "app", "bin"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--no-window", action="store_true")
    a = ap.parse_args()
    if a.no_window:
        return 0 if run_all(a, lambda s: print(s, end="", flush=True)) else 1

    import tkinter as tk
    root = tk.Tk()
    root.title("Amrit Virasat — first-time setup")
    root.geometry("720x420")
    tk.Label(root, text="Setting up Amrit Virasat Studio (one time, needs internet, a few minutes)\n"
                        "ਪਹਿਲੀ ਵਾਰ ਤਿਆਰੀ — ਇੱਕੋ ਵਾਰ, ਕੁਝ ਮਿੰਟ", font=("Helvetica", 14), pady=10).pack()
    box = tk.Text(root, font=("Menlo", 10), bg="#111", fg="#ddd", wrap="word")
    box.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    q, result = queue.Queue(), {}

    def worker():
        result["ok"] = run_all(a, q.put)
        q.put(None)

    def pump():
        while True:
            try:
                s = q.get_nowait()
            except queue.Empty:
                break
            if s is None:
                if result.get("ok"):
                    root.after(800, root.destroy)
                else:
                    tk.Label(root, text="Setup failed. Check the internet and open the app again. "
                                        "Copy the text above if you ask for help.", fg="red").pack(pady=6)
                return
            print(s, end="", flush=True)                 # also into launch.log
            box.insert("end", s)
            box.see("end")
        root.after(100, pump)

    threading.Thread(target=worker, daemon=True).start()
    root.after(100, pump)
    root.mainloop()
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
