"""Screenshots of the Studio with the samples loaded (offscreen): Arrange with "Mitti di Khushboo", Voice Studio
with the Punjabi paragraph. Usage: python shots_with_content.py SAMPLES_DIR   (cwd = the Studio folder)"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import amrit_paths
amrit_paths.setup()
from PySide6.QtWidgets import QApplication  # noqa: E402

S = sys.argv[1]
app = QApplication(sys.argv)
import main_v5  # noqa: E402  (the Studio's own stylesheet)
app.setStyleSheet(main_v5.STYLE)

from arrange_panel import ArrangePanel  # noqa: E402
from voice_studio_panel import VoiceStudioPanel  # noqa: E402

out = os.path.join(S, "shots")
a = ArrangePanel()
a.resize(1440, 860)
missing = a.open_project(os.path.join(S, "public/folk_geet/mitti_di_khushboo.amritsong"))
a.show()
for _ in range(20):
    app.processEvents()
a.grab().save(os.path.join(out, "virasat-arrange-geet.png"))
print("arrange missing files:", missing)

v = VoiceStudioPanel()
v.resize(1440, 860)
v.load_text(open(os.path.join(S, "public/voice_studio/text_pa.txt"), encoding="utf-8").read(), "ਆਵਾਜ਼ਾਂ ਦੀ ਸਾਂਭ")
v.show()
for _ in range(20):
    app.processEvents()
v.grab().save(os.path.join(out, "virasat-voice-studio.png"))
print("saved")
