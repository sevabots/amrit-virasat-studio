# -*- coding: utf-8 -*-
"""
ui_kit.py — ਨਵੀਆਂ ਟੈਬਾਂ (Stems, Media Lab, Editor) ਦੇ ਸਾਂਝੇ ਹਿੱਸੇ (2026-10-27)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Job        ਭਾਰੀ ਕੰਮ background ਵਿੱਚ (GUI ਨਹੀਂ ਰੁਕਦਾ) + progress
  JobHost    run_job(...) — job ਚਲਾਓ, progress bar/ਸੁਨੇਹਾ ਆਪੇ, ਗ਼ਲਤੀ ਸਾਫ਼ ਲਿਖਤ ਵਿੱਚ
  Player     ਆਵਾਜ਼/ਵੀਡੀਓ ਚਲਾਓ (Qt6 QtMultimedia; ਨਾ ਹੋਵੇ ਤਾਂ Mac ਦਾ afplay)
  DropZone   ਫਾਈਲ ਖਿੱਚ ਕੇ ਛੱਡੋ
  btn, logbox, pick_open, pick_save, reveal, open_path
"""
import inspect
import os
import shutil
import subprocess
import sys
import traceback

from PySide6.QtCore import QFile, QObject, QThread, QTimer, QUrl, Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QFrame, QLabel, QMessageBox, QProgressBar, QPushButton, QTextEdit,
                               QVBoxLayout)

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    QTMM_OK = True
except Exception:
    QTMM_OK = False

FILTERS = {
    "audio": "ਆਵਾਜ਼ (*.wav *.mp3 *.m4a *.flac *.ogg *.aiff *.aif *.opus *.aac)",
    "video": "ਵੀਡੀਓ (*.mp4 *.mov *.mkv *.webm *.avi *.m4v)",
    "media": "ਆਵਾਜ਼/ਵੀਡੀਓ (*.wav *.mp3 *.m4a *.flac *.ogg *.aiff *.opus *.aac *.mp4 *.mov *.mkv *.webm *.avi *.m4v)",
    "image": "ਤਸਵੀਰ (*.png *.jpg *.jpeg *.webp)",
    "srt": "Subtitles (*.srt)",
    "text": "ਲਿਖਤ (*.txt *.md)",
    "any": "ਸਭ ਫਾਈਲਾਂ (*)",
}


# Button roles (2026-12-04). Panels pass a colour per button; the old neon fills (#00ff88 green, #00aaff cyan,
# #ffcc00 yellow, #aa44ff purple) with black text made every screen look like a poster. The colour now only picks
# a role: one filled primary (the Studio's rose accent), a quiet outlined secondary, and a muted danger.
_ROLE = {"danger": ("#c83748", "#ff3b3b", "#ff6b6b", "#ff4444", "#e53935"),
         "secondary": ("#00aaff", "#2979ff", "#4fc3f7")}
_QSS = {
    "primary": ("QPushButton{background:#e23a62;color:#ffffff;border:1px solid #e23a62;border-radius:6px;"
                "padding:6px 12px;font-weight:600;}"
                "QPushButton:hover{background:#ec4f74;border-color:#ec4f74;}"
                "QPushButton:pressed{background:#c42f53;}"
                "QPushButton:disabled{background:#2a2230;color:#7d7486;border-color:#2a2230;}"),
    "secondary": ("QPushButton{background:#1a1f30;color:#dfe6ff;border:1px solid #3d4a72;border-radius:6px;"
                  "padding:6px 12px;font-weight:600;}"
                  "QPushButton:hover{background:#222a42;border-color:#5a6aa0;}"
                  "QPushButton:pressed{background:#151a28;}"
                  "QPushButton:disabled{color:#6b7090;border-color:#2a2f45;}"),
    "danger": ("QPushButton{background:#2a1418;color:#ff9a9a;border:1px solid #6e2a35;border-radius:6px;"
               "padding:6px 12px;font-weight:600;}"
               "QPushButton:hover{background:#3a1a20;border-color:#93394a;}"
               "QPushButton:pressed{background:#22100f;}"
               "QPushButton:disabled{color:#7a5a5f;border-color:#3a2226;}"),
}


def button_role(color) -> str:
    c = str(color or "").lower()
    for role, cols in _ROLE.items():
        if c in cols:
            return role
    return "primary"


def btn(text, color=None, fg="#000", tip=None, slot=None):
    b = QPushButton(text)
    if color:
        b.setStyleSheet(_QSS[button_role(color)])
        b.setCursor(Qt.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    if slot:
        b.clicked.connect(slot)
    return b


def logbox(height=None):
    t = QTextEdit()
    t.setReadOnly(True)
    t.setStyleSheet("background:#080810;color:#d0d0e0;font-size:12px;border:1px solid #1e1e2e;")
    if height:
        t.setFixedHeight(height)
    return t


def heading(text, sub=""):
    lbl = QLabel(f"<b style='color:#F4A848;font-size:14px'>{text}</b>"
                 + (f"<span style='color:#8a8fb0'> — {sub}</span>" if sub else ""))
    lbl.setWordWrap(True)
    return lbl


def _start_dir():
    for d in ("~/Downloads", "~/Music", "~/Desktop", "~"):
        p = os.path.expanduser(d)
        if os.path.isdir(p):
            return p
    return os.getcwd()


def pick_open(parent, title, kind="media", multi=False, start=None):
    flt = FILTERS.get(kind, FILTERS["any"]) + ";;" + FILTERS["any"]
    if multi:
        ps, _ = QFileDialog.getOpenFileNames(parent, title, start or _start_dir(), flt)
        return ps
    p, _ = QFileDialog.getOpenFileName(parent, title, start or _start_dir(), flt)
    return p


def pick_save(parent, title, suggested, filters="ਸਭ ਫਾਈਲਾਂ (*)"):
    base = suggested if os.path.isabs(str(suggested)) else os.path.join(os.path.expanduser("~/Downloads"), suggested)
    p, _ = QFileDialog.getSaveFileName(parent, title, base, filters)
    return p


def reveal(path):
    """Finder ਵਿੱਚ ਵਿਖਾਓ."""
    path = str(path)
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path] if os.path.isfile(path) else ["open", path])
        else:
            subprocess.Popen(["xdg-open", path if os.path.isdir(path) else os.path.dirname(path)])
    except Exception:
        pass


def open_path(path):
    try:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    except Exception:
        pass


def save_copy(parent, src, suggested_name=None, convert=None):
    """'⬇ ਡਾਊਨਲੋਡ': ਫਾਈਲ ਕਿੱਥੇ ਰੱਖਣੀ ਹੈ ਪੁੱਛੋ ਤੇ ਕਾਪੀ ਕਰੋ. convert(src, dest) ਦਿਓ ਤਾਂ ਕਿਸਮ ਬਦਲ ਕੇ."""
    src = str(src)
    ext = os.path.splitext(src)[1].lower()
    name = suggested_name or os.path.basename(src)
    if ext in (".wav", ".mp3", ".flac", ".m4a", ".ogg"):
        flt = "WAV (*.wav);;MP3 (*.mp3);;FLAC (*.flac);;M4A (*.m4a)"
    elif ext in (".mp4", ".mov", ".mkv", ".webm"):
        flt = "ਵੀਡੀਓ (*.mp4 *.mov *.mkv *.webm)"
    else:
        flt = f"(*{ext});;ਸਭ ਫਾਈਲਾਂ (*)"
    dest = pick_save(parent, "ਕਿੱਥੇ ਸੇਵ ਕਰਾਂ?", name, flt)
    if not dest:
        return None
    try:
        if convert and os.path.splitext(dest)[1].lower() != ext:
            convert(src, dest)
        else:
            shutil.copy2(src, dest)
        return dest
    except Exception as e:
        QMessageBox.warning(parent, "ਸੇਵ ਨਹੀਂ ਹੋਈ", str(e))
        return None


_PROTECTED_NAMES = {
    "Amrit_Virasat", "engines", "studio", "tools", ".venv", ".git",
    "books", "sounds", "media_library", "audiobooks", "pro_outputs",
    "voice_rescue", "stems_library", "notebooks",
}


def _is_protected_path(p) -> bool:
    """Never allow trashing root, $HOME, Studio root, or top-level system/code folders."""
    try:
        rp = os.path.realpath(str(p))
        home = os.path.realpath(os.path.expanduser("~"))
        studio_root = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
        if rp in ("/", home, studio_root):
            return True
        if os.path.dirname(rp) == studio_root and os.path.basename(rp) in _PROTECTED_NAMES:
            return True
    except Exception:
        return True
    return False


def move_to_trash(path) -> tuple:
    """Move a file or folder safely to macOS Trash (recoverable). Returns (ok: bool, err: str)."""
    p = str(path)
    if not p or not os.path.exists(p):
        return False, "ਫਾਈਲ ਨਹੀਂ ਮਿਲੀ"
    if _is_protected_path(p):
        return False, "ਸੁਰੱਖਿਅਤ ਸਿਸਟਮ ਫੋਲਡਰ ਮਿਟਾਇਆ ਨਹੀਂ ਜਾ ਸਕਦਾ"
    try:
        if QFile.moveToTrash(p):
            return True, ""
    except Exception:
        pass
    try:
        trash_dir = os.path.expanduser("~/.Trash")
        os.makedirs(trash_dir, exist_ok=True)
        base = os.path.basename(p.rstrip(os.sep))
        dest = os.path.join(trash_dir, base)
        if os.path.exists(dest):
            import time as _t
            stem, ext = os.path.splitext(base)
            dest = os.path.join(trash_dir, f"{stem}_{int(_t.time())}{ext}")
        shutil.move(p, dest)
        return True, ""
    except Exception as e:
        return False, str(e)


def trash_paths(parent, paths, *, confirm=True, extra_sidecars=False) -> list:
    """Confirm and move selected files/folders to Trash. Returns list of deleted paths."""
    uniq = []
    seen = set()
    for p in (paths or []):
        if p and str(p) not in seen and os.path.exists(str(p)):
            seen.add(str(p))
            uniq.append(str(p))
    if not uniq:
        if parent is not None and confirm:
            QMessageBox.information(parent, "ਕੋਈ ਫਾਈਲ ਨਹੀਂ ਚੁਣੀ",
                                    "ਪਹਿਲਾਂ ਸੂਚੀ ਵਿੱਚੋਂ 1 ਜਾਂ ਵੱਧ ਫਾਈਲਾਂ ਚੁਣੋ।\nSelect one or more files first.")
        return []
    if confirm and parent is not None:
        preview = "\n".join(f"  • {os.path.basename(p.rstrip(os.sep))}" for p in uniq[:8])
        if len(uniq) > 8:
            preview += f"\n  … ਅਤੇ {len(uniq) - 8} ਹੋਰ"
        msg = (f"ਕੀ ਤੁਸੀਂ {len(uniq)} ਚੁਣੀ(ਆਂ) ਫਾਈਲ/ਫੋਲਡਰ Trash (ਰੱਦੀ) ਵਿੱਚ ਭੇਜਣਾ ਚਾਹੁੰਦੇ ਹੋ?\n\n"
               f"{preview}\n\n"
               f"(ਲੋੜ ਪੈਣ ’ਤੇ Mac ਦੇ Trash ਵਿੱਚੋਂ ਵਾਪਸ ਲਿਆ ਸਕਦੇ ਹੋ।)")
        ans = QMessageBox.question(parent, "🗑 ਮਿਟਾਓ · Move to Trash", msg,
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return []
    deleted = []
    errors = []
    for p in uniq:
        ok, err = move_to_trash(p)
        if ok:
            deleted.append(p)
            if extra_sidecars:
                sc = p + ".json"
                if os.path.exists(sc):
                    move_to_trash(sc)
        else:
            errors.append(f"{os.path.basename(p)}: {err}")
    if errors and parent is not None:
        QMessageBox.warning(parent, "ਕੁਝ ਫਾਈਲਾਂ ਨਹੀਂ ਮਿਟੀਆਂ", "\n".join(errors[:6]))
    return deleted


def toggle_select_all(list_widget):
    """Toggle selecting all / clearing selection on a multi-select QListWidget."""
    n = list_widget.count()
    if n == 0:
        return
    if len(list_widget.selectedItems()) == n:
        list_widget.clearSelection()
    else:
        list_widget.selectAll()


class Job(QThread):
    """ਕੋਈ ਵੀ ਭਾਰੀ ਕੰਮ background ਵਿੱਚ. fn ਵਿੱਚ `progress` parameter ਹੋਵੇ ਤਾਂ ਆਪੇ ਜੁੜਦਾ ਹੈ."""
    done = Signal(object)
    fail = Signal(str)
    progress = Signal(int, str)

    def __init__(self, fn, *a, **k):
        super().__init__()
        self.setStackSize(16 * 1024 * 1024)   # macOS QThread default is 512 KB: numpy/OpenBLAS overflowed it (2026-11-27)
        self.fn, self.a, self.k = fn, a, k

    def run(self):
        try:
            k = dict(self.k)
            try:
                if "progress" in inspect.signature(self.fn).parameters and "progress" not in k:
                    k["progress"] = lambda p, m: self.progress.emit(int(p), str(m))
            except (TypeError, ValueError):
                pass
            sc = getattr(self, "screen", None)
            if sc:
                try:                                   # 🧠 this screen's model choice (model_hub.screen)
                    import model_hub
                    with model_hub.screen(sc):
                        self.done.emit(self.fn(*self.a, **k))
                    return
                except ImportError:
                    pass
            self.done.emit(self.fn(*self.a, **k))
        except Exception as e:
            tb = traceback.format_exc(limit=3)
            print(tb, file=sys.stderr)
            self.fail.emit(str(e) or type(e).__name__)


class JobHost:
    """Panel ਵਿੱਚ mixin: self.bar (QProgressBar) ਅਤੇ self.status (QLabel) ਹੋਣ ਤਾਂ ਆਪੇ ਵਰਤੇ ਜਾਂਦੇ ਹਨ."""

    def run_job(self, fn, *a, on_done=None, on_fail=None, busy="⏳ ਕੰਮ ਚੱਲ ਰਿਹਾ ਹੈ…", **k):
        if not hasattr(self, "_jobs"):
            self._jobs = []
        job = Job(fn, *a, **k)
        job.screen = getattr(self, "MODEL_SCREEN", None)
        bar, status = getattr(self, "bar", None), getattr(self, "status", None)
        if status is not None:
            status.setText(busy)
        if bar is not None:
            bar.setValue(0)
            bar.show()

        def prog(p, m):
            if bar is not None:
                bar.setValue(max(0, min(100, p)))
            if status is not None and m:
                status.setText(m)

        def ok(res):
            if bar is not None:
                bar.setValue(100)
            if status is not None and status.text() == busy:
                status.setText("✅ ਪੂਰਾ")
            if on_done:
                on_done(res)

        def bad(msg):
            if bar is not None:
                bar.setValue(0)
            if status is not None:
                status.setText("❌ " + msg.splitlines()[0][:160])
            if on_fail:
                on_fail(msg)
            else:
                QMessageBox.warning(self, "ਕੰਮ ਨਹੀਂ ਹੋਇਆ", msg[:1500])

        job.progress.connect(prog)
        job.done.connect(ok)
        job.fail.connect(bad)
        job.finished.connect(lambda: self._jobs.remove(job) if job in self._jobs else None)
        self._jobs.append(job)
        if not getattr(self, "_jobs_quit_hooked", False):
            self._jobs_quit_hooked = True
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app is not None:
                def _drain_jobs():
                    for j in list(getattr(self, "_jobs", [])):
                        try:
                            if j.isRunning():
                                j.wait(4000)
                        except Exception:
                            pass
                app.aboutToQuit.connect(_drain_jobs)
        job.start()
        return job

    def busy_widgets(self):
        """progress bar + ਸੁਨੇਹਾ (panel ਵਿੱਚ ਰੱਖਣ ਲਈ)."""
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setFixedHeight(14)
        self.bar.setTextVisible(False)
        self.status = QLabel("ਤਿਆਰ")
        self.status.setStyleSheet("color:#9aa1c2;font-size:11px;")
        self.status.setWordWrap(True)
        return self.bar, self.status


class Player(QObject):
    """ਆਵਾਜ਼/ਵੀਡੀਓ ਚਲਾਓ. position(ਸਕਿੰਟ) signal playhead ਲਈ. video_widget ਦਿਓ ਤਾਂ ਵੀਡੀਓ ਵੀ."""
    position = Signal(float)
    stopped = Signal()

    def __init__(self, parent=None, video_widget=None):
        super().__init__(parent)
        self._mp = None
        self._proc = None
        self._end = None
        self._pending = None            # ਨਵੀਂ ਫਾਈਲ ਲੱਦਣ ਤੋਂ ਬਾਅਦ ਜਾਣ ਵਾਲਾ ਸਮਾਂ (ms)
        if QTMM_OK:
            try:
                self._mp = QMediaPlayer(self)
                self._ao = QAudioOutput(self)                    # Qt6: ਆਵਾਜ਼ ਲਈ ਵੱਖਰਾ output
                self._mp.setAudioOutput(self._ao)
                if video_widget is not None:
                    self._mp.setVideoOutput(video_widget)
                self._mp.positionChanged.connect(self._pos)
                self._mp.playbackStateChanged.connect(
                    lambda s: self.stopped.emit() if s == QMediaPlayer.PlaybackState.StoppedState else None)
                self._mp.mediaStatusChanged.connect(self._status)
            except Exception:
                self._mp = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)

    @property
    def native(self):
        return self._mp is not None

    def _pos(self, ms):
        s = ms / 1000.0
        self.position.emit(s)
        if self._end is not None and s >= self._end:
            self.pause()
            self._end = None

    def _status(self, st):
        """A just-loaded file ignores setPosition() (Qt) — apply the wanted start once it is loaded."""
        if self._pending is not None and st in (QMediaPlayer.MediaStatus.LoadedMedia,
                                                QMediaPlayer.MediaStatus.BufferedMedia):
            ms, self._pending = self._pending, None
            self._mp.setPosition(ms)

    def load(self, path):
        if self._mp is not None:
            self._pending = None
            self._mp.setSource(QUrl.fromLocalFile(os.path.abspath(str(path))))
        self._path = str(path)

    def play(self, path=None, start=None, end=None):
        if path:
            self.load(path)
        self._end = end
        if self._mp is not None:
            if start is not None:
                ms = int(max(0.0, start) * 1000)
                if self._mp.mediaStatus() in (QMediaPlayer.MediaStatus.LoadingMedia, QMediaPlayer.MediaStatus.NoMedia):
                    self._pending = ms                         # ਲੱਦਣ ਮਗਰੋਂ (ਪਹਿਲਾਂ ਇਹ 0 ਤੋਂ ਚੱਲ ਪੈਂਦਾ ਸੀ)
                else:
                    self._mp.setPosition(ms)
            self._mp.play()
            return
        self.stop()
        exe = shutil.which("afplay") or shutil.which("ffplay")
        if exe and getattr(self, "_path", None):
            args = [exe, self._path]
            if exe.endswith("ffplay"):
                args = [exe, "-nodisp", "-autoexit", "-loglevel", "quiet"] + (["-ss", str(start)] if start else []) + [self._path]
            self._proc = subprocess.Popen(args)
            self._timer.start(300)

    def _poll(self):
        if self._proc is not None and self._proc.poll() is not None:
            self._proc = None
            self._timer.stop()
            self.stopped.emit()

    def toggle(self):
        if self._mp is not None:
            (self._mp.pause() if self.is_playing() else self._mp.play())
        elif self._proc is not None:
            self.stop()
        else:
            self.play()

    def pause(self):
        if self._mp is not None:
            self._mp.pause()

    def stop(self):
        if self._mp is not None:
            self._mp.stop()
        if self._proc is not None:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None
            self._timer.stop()

    def seek(self, sec):
        if self._mp is not None:
            ms = int(max(0, sec) * 1000)
            if self._pending is not None:
                self._pending = ms
            else:
                self._mp.setPosition(ms)

    def pos_sec(self):
        if self._mp is None:
            return 0.0
        if self._pending is not None:                          # ਹਾਲੇ ਲੱਦ ਰਿਹਾ: ਜਿੱਥੇ ਜਾਣਾ ਹੈ ਉਹੀ ਦੱਸੋ
            return self._pending / 1000.0
        return self._mp.position() / 1000.0

    def duration(self):
        return self._mp.duration() / 1000.0 if self._mp is not None else 0.0

    def is_playing(self):
        if self._mp is not None:
            return self._mp.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        return self._proc is not None

    # ── ⚡ ਲਾਈਵ ਰਫ਼ਤਾਰ (ਸੁਰ ਉਹੀ) — Qt 6.10+ ──
    def live_speed_ok(self):
        """Can the speed change while playing with the pitch kept? (Qt 6.10 pitch compensation)"""
        if self._mp is None:
            return False
        try:
            return self._mp.pitchCompensationAvailability() != QMediaPlayer.PitchCompensationAvailability.Unavailable
        except AttributeError:                                  # PySide6 < 6.10
            return False

    def set_rate(self, rate, keep_pitch=True):
        """Speed while playing. keep_pitch → the pitch stays (when the platform can). Returns True when applied."""
        if self._mp is None:
            return False
        if abs(float(rate) - 1.0) < 1e-9:                      # ਆਮ ਰਫ਼ਤਾਰ ਤੇ ਵਾਪਸੀ ਹਰ ਥਾਂ ਚੱਲਦੀ ਹੈ
            self._mp.setPlaybackRate(1.0)
            return True
        if keep_pitch and not self.live_speed_ok():
            return False
        try:
            if keep_pitch:
                self._mp.setPitchCompensation(True)
            self._mp.setPlaybackRate(float(rate))
            return True
        except Exception:
            return False

    def rate(self):
        return float(self._mp.playbackRate()) if self._mp is not None else 1.0

    def at_end(self):
        """Did the file play to its end (not stopped, not swapped for another file)?"""
        if self._mp is None:
            return self._proc is None
        return self._mp.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia

    def source(self):
        return getattr(self, "_path", None)


class DropZone(QFrame):
    """ਫਾਈਲਾਂ ਖਿੱਚ ਕੇ ਛੱਡੋ ਜਾਂ ਦਬਾ ਕੇ ਚੁਣੋ."""
    files = Signal(list)

    def __init__(self, text="⬆ ਗੀਤ ਇੱਥੇ ਖਿੱਚ ਕੇ ਛੱਡੋ, ਜਾਂ ਦਬਾ ਕੇ ਚੁਣੋ", kind="media", multi=False, parent=None):
        super().__init__(parent)
        self.kind, self.multi = kind, multi
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(64)
        self.setStyleSheet("DropZone{border:2px dashed #3a4170;border-radius:8px;background:#0d1124;}"
                           "DropZone:hover{border-color:#F4A848;}")
        lay = QVBoxLayout(self)
        self.lbl = QLabel(text)
        self.lbl.setAlignment(Qt.AlignCenter)
        self.lbl.setWordWrap(True)
        self.lbl.setStyleSheet("color:#c8cbe0;font-size:13px;border:none;")
        lay.addWidget(self.lbl)

    def mousePressEvent(self, e):
        r = pick_open(self, "ਫਾਈਲ ਚੁਣੋ", self.kind, self.multi)
        r = r if isinstance(r, list) else ([r] if r else [])
        if r:
            self.files.emit(r)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.files.emit(paths if self.multi else paths[:1])


class StudioKnob(QFrame):
    """Pro DAW-style rotary knob (ghumaoun wala button): vertical drag, mouse/trackpad wheel,
    double-click reset, and right-click MIDI CC Learn. Emits valueChanged(float)."""
    valueChanged = Signal(float)
    learnRequested = Signal(object)

    def __init__(self, label, min_val=0.0, max_val=100.0, default=0.0, unit="", decimals=0,
                 accent="#F4A848", midi_cc=None, tip="", parent=None):
        super().__init__(parent)
        self._label = label
        self._min = float(min_val)
        self._max = float(max_val)
        self._default = float(default)
        self._val = float(default)
        self._unit = unit
        self._dec = int(decimals)
        self._accent = accent
        self.midi_cc = midi_cc
        self._learning = False
        self._drag_y = None
        self._drag_val = None
        self.setFixedSize(96, 98)
        self.setCursor(Qt.OpenHandCursor)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)
        if tip:
            self.setToolTip(tip + "\n(Drag up/down or scroll to turn · Double-click = reset · Right-click = MIDI Learn)")
        else:
            self.setToolTip("Drag up/down or scroll to turn · Double-click = reset · Right-click = MIDI Learn")

    def value(self) -> float:
        return self._val

    def setValue(self, v: float, emit: bool = True):
        nv = max(self._min, min(self._max, float(v)))
        if abs(nv - self._val) > 1e-6:
            self._val = nv
            self.update()
            if emit:
                self.valueChanged.emit(self._val)
        else:
            self.update()

    def set_from_midi(self, cc_val: int):
        frac = max(0.0, min(1.0, float(cc_val) / 127.0))
        self.setValue(self._min + frac * (self._max - self._min), emit=True)

    def set_learning(self, on: bool):
        self._learning = bool(on)
        self.update()

    def set_midi_cc(self, cc):
        self.midi_cc = cc
        self._learning = False
        self.update()

    def _frac(self) -> float:
        span = self._max - self._min
        return 0.0 if span <= 0 else (self._val - self._min) / span

    def _fmt(self) -> str:
        s = f"{self._val:.{self._dec}f}" if self._dec > 0 else f"{int(round(self._val))}"
        return f"{s}{self._unit}"

    def paintEvent(self, _e):
        import math
        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # Top label
        p.setPen(QColor("#b8bfd8" if self.isEnabled() else "#5a607a"))
        p.setFont(QFont("Helvetica Neue", 9, QFont.DemiBold))
        p.drawText(QRectF(0, 0, w, 16), Qt.AlignCenter, self._label)

        # Dial geometry (center x=w/2, y=49, r=25)
        cx, cy, r = w / 2.0, 49.0, 24.0
        arc_rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        # Track background (225 deg start to -45 deg = 270 deg sweep clockwise)
        start_deg = 225.0
        sweep_deg = -270.0
        pen_bg = QPen(QColor("#232842"), 4.5, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen_bg)
        p.drawArc(arc_rect, int(start_deg * 16), int(sweep_deg * 16))

        # Active glowing arc
        col = QColor("#ff4d79" if self._learning else (self._accent if self.isEnabled() else "#4a5068"))
        frac = self._frac()
        if frac > 0.002:
            p.setPen(QPen(col, 4.5, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(arc_rect, int(start_deg * 16), int(sweep_deg * frac * 16))

        # Metallic knob body
        kr = r - 5.5
        grad = QRadialGradient(cx - 4, cy - 5, kr * 1.4)
        grad.setColorAt(0.0, QColor("#323854" if self.isEnabled() else "#1e2234"))
        grad.setColorAt(1.0, QColor("#121524"))
        p.setBrush(grad)
        p.setPen(QPen(col if self._learning else QColor("#3c4466"), 1.3))
        p.drawEllipse(QPointF(cx, cy), kr, kr)

        # Pointer needle
        ang = math.radians(start_deg + sweep_deg * frac)
        x1, y1 = cx + math.cos(ang) * (kr * 0.25), cy - math.sin(ang) * (kr * 0.25)
        x2, y2 = cx + math.cos(ang) * (kr * 0.82), cy - math.sin(ang) * (kr * 0.82)
        p.setPen(QPen(col, 2.4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # Value readout + optional MIDI CC tag
        p.setPen(QColor("#eef2ff" if self.isEnabled() else "#6a7088"))
        p.setFont(QFont("Menlo", 9, QFont.Bold))
        val_txt = "MIDI?" if self._learning else self._fmt()
        p.drawText(QRectF(0, 74, w, 15), Qt.AlignCenter, val_txt)
        if self.midi_cc is not None and not self._learning:
            p.setPen(QColor("#7e87ad"))
            p.setFont(QFont("Menlo", 7))
            p.drawText(QRectF(0, 86, w, 12), Qt.AlignCenter, f"CC{self.midi_cc}")
        p.end()

    def mousePressEvent(self, e):
        if not self.isEnabled():
            return
        if e.button() == Qt.LeftButton:
            self._drag_y = e.globalPosition().y()
            self._drag_val = self._val
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag_y is None or not self.isEnabled():
            return
        dy = self._drag_y - e.globalPosition().y()
        sens = 420.0 if (e.modifiers() & Qt.ShiftModifier) else 150.0
        self.setValue(self._drag_val + (dy / sens) * (self._max - self._min))

    def mouseReleaseEvent(self, _e):
        self._drag_y = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, _e):
        if self.isEnabled():
            self.setValue(self._default)

    def wheelEvent(self, e):
        if not self.isEnabled():
            return
        delta = e.angleDelta().y()
        if delta:
            step = (self._max - self._min) * (0.01 if (e.modifiers() & Qt.ShiftModifier) else 0.03)
            self.setValue(self._val + (step if delta > 0 else -step))
            e.accept()

    def _menu(self, pos):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        a_learn = m.addAction("🎹 MIDI Learn (ਘੁਮਾਓ · twist controller knob)")
        a_reset = m.addAction("↺ Reset to default")
        act = m.exec(self.mapToGlobal(pos))
        if act == a_learn:
            self.set_learning(True)
            self.learnRequested.emit(self)
        elif act == a_reset:
            self.setValue(self._default)
