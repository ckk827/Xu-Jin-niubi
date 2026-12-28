"""Generate Inno Setup wizard BMP artwork using PySide6 (zero extra dependencies)."""
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import Qt, QRect, QPointF
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QGuiApplication, QImage, QLinearGradient,
    QPainter, QPainterPath, QPolygonF, QRadialGradient,
)

app = QGuiApplication(sys.argv[:1])
fid_bold = QFontDatabase.addApplicationFont(r"C:\Windows\Fonts\msyhbd.ttc")
fid_reg = QFontDatabase.addApplicationFont(r"C:\Windows\Fonts\msyh.ttc")
fam_bold = QFontDatabase.applicationFontFamilies(fid_bold)[0] if fid_bold >= 0 else "Microsoft YaHei"
fam_reg = QFontDatabase.applicationFontFamilies(fid_reg)[0] if fid_reg >= 0 else fam_bold
root = Path(r"D:\大三上大模型软件课设")
out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "packaging" / "assets"
out_dir.mkdir(parents=True, exist_ok=True)

frog = QImage(str(root / "soulband-demo" / "static" / "milk" / "frog.png"))
assert not frog.isNull(), "Missing frog.png"

# 1. Wizard sidebar (164 x 314, 24-bit BMP)
W, H = 164, 314
img = QImage(W, H, QImage.Format_RGB888)
p = QPainter(img)
p.setRenderHint(QPainter.Antialiasing, True)
p.setRenderHint(QPainter.SmoothPixmapTransform, True)

grad = QLinearGradient(0, 0, 0, H)
grad.setColorAt(0.0, QColor("#184537"))
grad.setColorAt(0.55, QColor("#24604d"))
grad.setColorAt(1.0, QColor("#35745d"))
p.fillRect(0, 0, W, H, grad)

# Warm sunlit halo behind frog
halo = QRadialGradient(QPointF(W / 2, 170), 82)
halo.setColorAt(0.0, QColor(255, 240, 178, 120))
halo.setColorAt(0.6, QColor(143, 198, 158, 65))
halo.setColorAt(1.0, QColor(143, 198, 158, 0))
p.setPen(Qt.NoPen)
p.setBrush(halo)
p.drawEllipse(QPointF(W / 2, 170), 82, 82)

# Soft cream hill at bottom
p.setBrush(QColor("#f8f7ef"))
p.drawEllipse(QRect(-44, 224, W + 88, 130))

# Four-point golden stars
p.setBrush(QColor(255, 229, 144, 235))
for sx, sy, sr in [(28, 92, 6), (136, 78, 5), (130, 132, 3.5), (34, 146, 3.5)]:
    poly = QPolygonF([
        QPointF(sx, sy - sr), QPointF(sx + sr * 0.28, sy - sr * 0.28),
        QPointF(sx + sr, sy), QPointF(sx + sr * 0.28, sy + sr * 0.28),
        QPointF(sx, sy + sr), QPointF(sx - sr * 0.28, sy + sr * 0.28),
        QPointF(sx - sr, sy), QPointF(sx - sr * 0.28, sy - sr * 0.28),
    ])
    p.drawPolygon(poly)

# Frog centered on hill
fw = 128
fh = round(frog.height() * fw / frog.width())
scaled = frog.scaled(fw, fh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
p.drawImage((W - scaled.width()) // 2, 246 - scaled.height(), scaled)

# Brand texts
p.setPen(QColor("#fffaf0"))
f_title = QFont(fam_bold, 18, QFont.Bold)
p.setFont(f_title)
p.drawText(QRect(0, 18, W, 32), Qt.AlignCenter, "宿伴")

p.setPen(QColor("#ffe284"))
f_sub = QFont(fam_bold, 8, QFont.DemiBold)
f_sub.setLetterSpacing(QFont.AbsoluteSpacing, 1.5)
p.setFont(f_sub)
p.drawText(QRect(0, 50, W, 18), Qt.AlignCenter, "SOULBAND")

p.setPen(QColor("#21594c"))
f_foot = QFont(fam_bold, 9, QFont.Bold)
p.setFont(f_foot)
p.drawText(QRect(0, 260, W, 22), Qt.AlignCenter, "寝室的第五位伙伴")

p.setPen(QColor("#627368"))
f_ver = QFont(fam_reg, 8)
p.setFont(f_ver)
p.drawText(QRect(0, 282, W, 18), Qt.AlignCenter, "v0.8.2")
p.end()
assert img.save(str(out_dir / "wizard_sidebar.bmp"), "BMP")

# 2. Small top-right icon (55 x 55, 24-bit BMP)
S = 55
sm = QImage(S, S, QImage.Format_RGB888)
sm.fill(QColor("#f8f7ef"))
p2 = QPainter(sm)
p2.setRenderHint(QPainter.Antialiasing, True)
p2.setRenderHint(QPainter.SmoothPixmapTransform, True)
path = QPainterPath()
path.addRoundedRect(2, 2, S - 4, S - 4, 12, 12)
p2.fillPath(path, QColor("#21594c"))
f_sm = frog.scaled(42, 42, Qt.KeepAspectRatio, Qt.SmoothTransformation)
p2.drawImage((S - f_sm.width()) // 2, (S - f_sm.height()) // 2 + 2, f_sm)
p2.end()
assert sm.save(str(out_dir / "wizard_small.bmp"), "BMP")

print("Generated BMPs successfully:", out_dir)
