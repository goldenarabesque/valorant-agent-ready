"""Génère ressources/icone.ico et icone.png à partir de l'icône dessinée par l'application."""
import os, sys, io
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QApplication
from agent_ready.ui.icones import pixmap_app

app = QApplication(sys.argv)
dossier = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ressources")
os.makedirs(dossier, exist_ok=True)
images = []
for t in (16, 24, 32, 48, 64, 128, 256):
    buf = QBuffer(); buf.open(QIODevice.WriteOnly); pixmap_app(t).save(buf, "PNG")
    images.append(Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA"))
images[-1].save(os.path.join(dossier, "icone.png"))
images[-1].save(os.path.join(dossier, "icone.ico"), sizes=[im.size for im in images], append_images=images[:-1])
print("ok")
