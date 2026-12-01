import os
import json
import time
import subprocess
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QCheckBox, QFrame, QMessageBox
from PyQt5.QtCore import Qt, QSize, QRectF, QPropertyAnimation, pyqtProperty
from PyQt5.QtGui import QPainter, QColor, QFont
from genel_indirici import TEHLIKELI_UZANTILAR

AYAR_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ayarlar.json")
VARSAYILAN = {"oto_ac": False, "klasorde_goster": False, "tehlikeli_calistir": False}
_genel = None


# ---------------- Ayar okuma / yazma ----------------
def ayar_al(anahtar, varsayilan=False):
    veri = dict(VARSAYILAN)
    try:
        with open(AYAR_DOSYASI, "r", encoding="utf-8") as f:
            veri.update(json.load(f))
    except Exception:
        pass
    return veri.get(anahtar, varsayilan)


def ayar_kaydet(anahtar, deger):
    veri = {k: ayar_al(k) for k in VARSAYILAN}
    veri[anahtar] = deger
    try:
        with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(veri, f, indent=4)
    except Exception:
        pass


# ---------------- Genel İndirici'ye dışarıdan bağlanma ----------------
def _senkronla():
    if _genel:
        _genel.oto_ac_cb.setChecked(bool(ayar_al("oto_ac")))
        _genel.guvenlik_cb.setChecked(bool(ayar_al("tehlikeli_calistir")))


def genel_indiriciyi_bagla(sayfa):
    global _genel
    _genel = sayfa
    sayfa.oto_ac_cb.setVisible(False)
    sayfa.guvenlik_cb.setVisible(False)
    _senkronla()
    orijinal = sayfa.indirme_bitti

    def sarmal(kayit_yolu):
        orijinal(kayit_yolu)
        if not kayit_yolu or not ayar_al("klasorde_goster"):
            return
        ext = os.path.splitext(kayit_yolu)[1].lower()
        if ayar_al("oto_ac") and ext in TEHLIKELI_UZANTILAR and not ayar_al("tehlikeli_calistir"):
            return  # zaten klasörde gösterildi
        try:
            subprocess.Popen(['explorer', '/select,', os.path.normpath(kayit_yolu)])
        except Exception:
            pass

    sayfa.indirme_bitti = sarmal


# ---------------- Instagram / YouTube / TikTok sayfaları ----------------
def _klasorde_goster(yol):
    try:
        subprocess.Popen(['explorer', '/select,', os.path.normpath(yol)])
    except Exception:
        pass


def dosyayi_isle(yol):
    """Ayarlara göre dosyayı açar ve/veya klasörde gösterir."""
    ext = os.path.splitext(yol)[1].lower()
    gosterildi = False
    if ayar_al("oto_ac"):
        if ext in TEHLIKELI_UZANTILAR and not ayar_al("tehlikeli_calistir"):
            _klasorde_goster(yol)
            gosterildi = True
        else:
            try:
                os.startfile(yol)
            except Exception:
                pass
    if ayar_al("klasorde_goster") and not gosterildi:
        _klasorde_goster(yol)


def _en_yeni_dosya(klasor, baslangic):
    try:
        yollar = [os.path.join(klasor, f) for f in os.listdir(klasor)]
    except Exception:
        return None
    yollar = [y for y in yollar
              if os.path.isfile(y)
              and os.path.getctime(y) >= baslangic - 2
              and not y.lower().endswith((".part", ".ytdl", ".temp"))]
    return max(yollar, key=os.path.getctime) if yollar else None


def medya_sayfasini_bagla(sayfa):
    """Instagram / YouTube / TikTok sayfalarında indirme bitince ayarları uygular."""
    orijinal = sayfa.baslat

    def yeni_baslat(*_):
        eski_motor = sayfa.motor
        klasor = sayfa.klasor_input.text().strip()
        baslangic = time.time()
        orijinal()
        if sayfa.motor is eski_motor:  # indirme başlamadı (boş link vb.)
            return

        def bitti():
            if "✔" not in sayfa.lbl_durum.text():  # hata varsa dokunma
                return
            yol = _en_yeni_dosya(klasor, baslangic)
            if yol:
                dosyayi_isle(yol)

        sayfa.motor.finished.connect(bitti)

    sayfa.btn_indir.clicked.disconnect()
    sayfa.btn_indir.clicked.connect(yeni_baslat)


# ---------------- Kayan anahtar ----------------
class Anahtar(QCheckBox):
    def __init__(self, baslik, aciklama):
        super().__init__()
        self.baslik, self.aciklama = baslik, aciklama
        self._x = 0.0
        self.setFixedHeight(64)
        self.setCursor(Qt.PointingHandCursor)
        self._anim = QPropertyAnimation(self, b"konum", self)
        self._anim.setDuration(160)
        self.toggled.connect(self._kaydir)

    @pyqtProperty(float)
    def konum(self):
        return self._x

    @konum.setter
    def konum(self, v):
        self._x = v
        self.update()

    def _kaydir(self, durum):
        self._anim.stop()
        self._anim.setStartValue(self._x)
        self._anim.setEndValue(1.0 if durum else 0.0)
        self._anim.start()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        return QSize(300, 64)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        x = self._x if self._anim.state() == QPropertyAnimation.Running else (1.0 if self.isChecked() else 0.0)

        # yazılar
        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p.drawText(QRectF(0, 8, w - 70, 24), Qt.AlignLeft | Qt.AlignVCenter, self.baslik)
        p.setPen(QColor("#8a93ad"))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(0, 34, w - 70, 20), Qt.AlignLeft | Qt.AlignVCenter, self.aciklama)

        # anahtar
        tw, th = 48, 26
        tx, ty = w - tw - 4, (h - th) / 2
        kapali, acik = QColor("#2a3050"), QColor("#6b8aff")
        renk = QColor(*(int(kapali.getRgb()[i] + (acik.getRgb()[i] - kapali.getRgb()[i]) * x) for i in range(3)))
        p.setPen(Qt.NoPen)
        p.setBrush(renk)
        p.drawRoundedRect(QRectF(tx, ty, tw, th), th / 2, th / 2)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(tx + 3 + x * (tw - th), ty + 3, th - 6, th - 6))


# ---------------- Sayfa ----------------
class AyarlarSayfasi(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(10)

        baslik = QLabel("Ayarlar")
        baslik.setProperty("class", "baslik")
        alt = QLabel("Genel İndirici davranışı. Değişiklikler anında kaydedilir.")
        alt.setProperty("class", "alt_metin")
        layout.addWidget(baslik)
        layout.addWidget(alt)
        layout.addSpacing(10)

        kart = QFrame()
        kart.setStyleSheet("QFrame { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 12px; }")
        ic = QVBoxLayout(kart)
        ic.setContentsMargins(22, 10, 22, 10)

        secenekler = [
            ("oto_ac", "İndirme bitince dosyayı aç", "Dosya varsayılan programıyla açılır."),
            ("klasorde_goster", "İndirme bitince klasörde göster", "Dosya Gezgin'de seçili olarak gösterilir."),
            ("tehlikeli_calistir", "Tehlikeli dosyaları çalıştır", ".exe, .bat, .ps1 gibi dosyalar. Kapalıyken sadece klasörde gösterilir."),
        ]
        for anahtar, b, a in secenekler:
            cb = Anahtar(b, a)
            cb.setStyleSheet("background: transparent; border: none;")
            cb.setChecked(bool(ayar_al(anahtar)))
            cb.toggled.connect(lambda d, c=cb, k=anahtar: self._degisti(c, k, d))
            ic.addWidget(cb)

        layout.addWidget(kart)
        layout.addStretch()

    def _degisti(self, cb, anahtar, durum):
        if anahtar == "tehlikeli_calistir" and durum:
            cevap = QMessageBox.warning(
                self, "Dikkat",
                "İndirilen .exe, .bat, .ps1 gibi dosyalar doğrudan çalıştırılabilir.\n"
                "Sadece güvendiğin kaynaklardan indirirsen aç. Devam edilsin mi?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if cevap != QMessageBox.Yes:
                cb.blockSignals(True)
                cb.setChecked(False)
                cb.blockSignals(False)
                cb.update()
                return
        ayar_kaydet(anahtar, durum)
        _senkronla()
