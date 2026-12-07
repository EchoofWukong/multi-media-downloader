import os
import struct
from PyQt5.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QStackedWidget
from PyQt5.QtCore import Qt, QRectF, QPointF, QBuffer, QIODevice
from PyQt5.QtGui import QPainter, QColor, QPen, QBrush, QPolygonF, QFont, QPixmap, QImage, QIcon
from tiktok import TikTokSayfasi
from instagram import InstagramSayfasi
from youtube import YouTubeSayfasi
from instagram_toplayici import InstagramToplayiciSayfasi
from genel_indirici import GenelIndiriciSayfasi
from ayarlar import AyarlarSayfasi, genel_indiriciyi_bagla, medya_sayfasini_bagla

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _monogram_ciz(painter, cx, cy, boyut):
    s = boyut / 100.0
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)

    sol_x = cx - 28 * s
    orta_x = cx
    sag_x = cx + 28 * s
    ust_y = cy - 26 * s
    orta_y = cy - 4 * s
    alt_y = cy + 20 * s
    ok_uc_y = cy + 34 * s

    mavi = QColor("#6b8aff")
    beyaz = QColor("#ffffff")

    pen_mavi = QPen(mavi, 8.5 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen_mavi)
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(QPointF(sol_x, alt_y), QPointF(sol_x, ust_y))
    painter.drawLine(QPointF(sol_x, ust_y), QPointF(orta_x, orta_y))
    painter.drawLine(QPointF(orta_x, orta_y), QPointF(sag_x, ust_y))
    painter.drawLine(QPointF(sag_x, ust_y), QPointF(sag_x, alt_y + 2 * s))

    ok_bas = QPolygonF([
        QPointF(sag_x - 13 * s, alt_y - 1 * s),
        QPointF(sag_x + 13 * s, alt_y - 1 * s),
        QPointF(sag_x, ok_uc_y),
    ])
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(mavi))
    painter.drawPolygon(ok_bas)

    ic_sol = cx - 17 * s
    ic_sag = cx + 17 * s
    ic_ust = cy - 13 * s
    ic_orta = cy + 6 * s
    ic_alt = cy + 20 * s

    pen_beyaz = QPen(beyaz, 6.5 * s, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
    painter.setPen(pen_beyaz)
    painter.setBrush(Qt.NoBrush)
    painter.drawLine(QPointF(ic_sol, ic_alt), QPointF(ic_sol, ic_ust))
    painter.drawLine(QPointF(ic_sol, ic_ust), QPointF(orta_x, ic_orta))
    painter.drawLine(QPointF(orta_x, ic_orta), QPointF(ic_sag, ic_ust))
    painter.drawLine(QPointF(ic_sag, ic_ust), QPointF(ic_sag, ic_alt - 3 * s))

    painter.restore()


def _pixmap_ico_kaydet(pixmap, ico_yolu):
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    pixmap.scaled(256, 256, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(buf, "PNG")
    png_veri = bytes(buf.data())
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png_veri), 22)
    with open(ico_yolu, "wb") as f:
        f.write(header + entry + png_veri)


def uygulama_ikonu_hazirla():
    icon_png = os.path.join(BASE_DIR, "icon.png")
    icon_ico = os.path.join(BASE_DIR, "icon.ico")

    if os.path.isfile(icon_png):
        pm = QPixmap(icon_png)
    else:
        pm = QPixmap(256, 256)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0a0d18"))
        p.drawRoundedRect(QRectF(0, 0, 256, 256), 48, 48)
        _monogram_ciz(p, 128, 124, 195)
        p.end()

    if not pm.isNull():
        try:
            _pixmap_ico_kaydet(pm, icon_ico)
        except Exception:
            pass
        return QIcon(pm)

    return QIcon()


class SolAltLogoWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(130)
        self.logo_pixmap = self._hazir_logo_yukle()

    def _hazir_logo_yukle(self):
        logo_yolu = os.path.join(BASE_DIR, "logo.png")
        if not os.path.isfile(logo_yolu):
            return None
        img = QImage(logo_yolu).convertToFormat(QImage.Format_ARGB32)
        for y in range(img.height()):
            for x in range(img.width()):
                c = img.pixelColor(x, y)
                if c.red() < 26 and c.green() < 30 and c.blue() < 46:
                    c.setAlpha(0)
                    img.setPixelColor(x, y, c)
        return QPixmap.fromImage(img)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor("#222a45"), 1))
        p.drawLine(20, 4, w - 20, 4)

        if self.logo_pixmap and not self.logo_pixmap.isNull():
            hedef = self.logo_pixmap.scaled(w - 36, h - 18, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap((w - hedef.width()) // 2, (h - hedef.height()) // 2 + 4, hedef)
            return

        _monogram_ciz(p, w / 2.0, 50, 66)

        p.setPen(QColor("#ffffff"))
        font = QFont("Segoe UI", 11, QFont.Bold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 0.4)
        p.setFont(font)
        p.drawText(QRectF(0, 88, w, 28), Qt.AlignHCenter | Qt.AlignVCenter, "Multi Downloader")


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Multi Downloader")
        self.setWindowIcon(uygulama_ikonu_hazirla())
        self.resize(950, 750)
        self.setMinimumSize(800, 600)

        self.setStyleSheet("""
            QMainWindow { background-color: #0a0d18; }
            QWidget { font-family: 'Segoe UI', sans-serif; color: #ffffff; }
            QWidget#solPanel { background-color: #151b2d; border-right: 2px solid #0a0d18; }

            QListWidget { background-color: #151b2d; color: #8a93ad; border: none; padding: 15px; outline: none; }
            QListWidget::item { padding: 15px; border-radius: 8px; font-size: 15px; font-weight: bold; margin-bottom: 5px; }
            QListWidget::item:hover { background-color: #1b2a5e; color: #cdd6f4; }
            QListWidget::item:selected { background-color: #1b2a5e; color: #6b8aff; border-left: 4px solid #6b8aff; }

            QLabel.baslik { font-size: 24px; font-weight: bold; margin-bottom: 5px; }
            QLabel.alt_metin { color: #8a93ad; font-size: 13px; }
            QLineEdit { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px; padding: 10px; font-size: 14px; }
            QLineEdit:focus { border: 2px solid #6b8aff; }

            QPushButton.normal { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px; color: #6b8aff; font-weight: bold; }
            QPushButton.normal:hover { background-color: #1b2a5e; }

            QPushButton.kart { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px; font-size: 14px; font-weight: bold; }
            QPushButton.kart:hover { background-color: #1b2a5e; }
            QPushButton.kart:checked { background-color: #1b2a5e; border: 2px solid #6b8aff; color: #ffffff; }

            QPushButton.indir_btn { background-color: #6b8aff; color: #0a0d18; font-size: 20px; font-weight: bold; border-radius: 14px; }
            QPushButton.indir_btn:hover { background-color: #5574e6; }
            QPushButton.indir_btn:disabled { background-color: #2a3050; color: #8a93ad; }

            QProgressBar { border: none; border-radius: 4px; background-color: #252c4a; color: #ffffff; font-weight: bold; text-align: center; }
            QProgressBar::chunk { background-color: #6b8aff; border-radius: 4px; }

            QTableWidget { background-color: #151b2d; color: #ffffff; border: 1px solid #2a3050; border-radius: 6px; gridline-color: #2a3050; }
            QHeaderView::section { background-color: #0f1424; color: #8a93ad; padding: 8px; font-weight: bold; border: none; }
            QComboBox { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px; padding: 10px; color: #ffffff; font-size: 14px; font-weight: bold; }
            QComboBox QAbstractItemView {
                background-color: #151b2d;
                color: #ffffff;
                selection-background-color: #1b2a5e;
                selection-color: #6b8aff;
                border: 1px solid #2a3050;
                outline: none;
            }
        """)

        merkez = QWidget()
        self.setCentralWidget(merkez)
        layout = QHBoxLayout(merkez)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sol_panel = QWidget()
        sol_panel.setObjectName("solPanel")
        sol_panel.setFixedWidth(220)
        sol_layout = QVBoxLayout(sol_panel)
        sol_layout.setContentsMargins(0, 0, 0, 8)
        sol_layout.setSpacing(0)

        self.sol_menu = QListWidget()
        self.sol_menu.addItems(["📸 Instagram Medya", "▶️ YouTube", "🎵 TikTok", "👥 IG Toplayıcı", "⬇️ Genel İndirici", "⚙️ Ayarlar"])

        self.sol_logo = SolAltLogoWidget()

        sol_layout.addWidget(self.sol_menu, 1)
        sol_layout.addWidget(self.sol_logo)

        self.sayfalar = QStackedWidget()
        self.ig_sayfa = InstagramSayfasi()
        self.yt_sayfa = YouTubeSayfasi()
        self.tt_sayfa = TikTokSayfasi()
        self.toplayici_sayfa = InstagramToplayiciSayfasi()
        self.genel_sayfa = GenelIndiriciSayfasi()
        self.ayarlar_sayfa = AyarlarSayfasi()

        self.sayfalar.addWidget(self.ig_sayfa)
        self.sayfalar.addWidget(self.yt_sayfa)
        self.sayfalar.addWidget(self.tt_sayfa)
        self.sayfalar.addWidget(self.toplayici_sayfa)
        self.sayfalar.addWidget(self.genel_sayfa)
        self.sayfalar.addWidget(self.ayarlar_sayfa)

        genel_indiriciyi_bagla(self.genel_sayfa)
        for sayfa in (self.ig_sayfa, self.yt_sayfa, self.tt_sayfa):
            medya_sayfasini_bagla(sayfa)

        layout.addWidget(sol_panel)
        layout.addWidget(self.sayfalar)

        self.sol_menu.currentRowChanged.connect(self.sayfalar.setCurrentIndex)
        self.sol_menu.setCurrentRow(0)

    def closeEvent(self, event):
        for sayfa in (self.ig_sayfa, self.yt_sayfa, self.tt_sayfa, self.toplayici_sayfa, self.genel_sayfa):
            if hasattr(sayfa, "durdur"):
                sayfa.durdur()
        event.accept()
