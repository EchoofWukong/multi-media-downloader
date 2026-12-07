import os
import json
import time
import subprocess
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox,
                             QFrame, QMessageBox, QPushButton)
from PyQt5.QtCore import Qt, QSize, QRectF, QPropertyAnimation, pyqtProperty
from PyQt5.QtGui import QPainter, QColor, QFont
from genel_indirici import TEHLIKELI_UZANTILAR

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AYAR_DOSYASI = os.path.join(BASE_DIR, "ayarlar.json")
VARSAYILAN = {"oto_ac": False, "klasorde_goster": False, "tehlikeli_calistir": False}
GECICI_UZANTILAR = (".part", ".ytdl", ".temp", ".tmp")
_genel = None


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


def _senkronla():
    if _genel:
        _genel.oto_ac_cb.setChecked(bool(ayar_al("oto_ac")))
        _genel.guvenlik_cb.setChecked(bool(ayar_al("tehlikeli_calistir")))


def _klasorde_goster(yol):
    if not yol:
        return
    norm_yol = os.path.normpath(yol)
    try:
        if os.path.exists(norm_yol):
            subprocess.Popen(f'explorer /select,"{norm_yol}"', shell=True)
            return
        ust_klasor = os.path.dirname(norm_yol)
        if os.path.isdir(ust_klasor):
            os.startfile(ust_klasor)
    except Exception:
        try:
            klasor = norm_yol if os.path.isdir(norm_yol) else os.path.dirname(norm_yol)
            if os.path.isdir(klasor):
                os.startfile(klasor)
        except Exception:
            pass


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
            return
        _klasorde_goster(kayit_yolu)

    sayfa.indirme_bitti = sarmal


def dosyayi_isle(yol):
    if not yol or not os.path.exists(yol):
        return
    ext = os.path.splitext(yol)[1].lower()
    gosterildi = False
    if ayar_al("oto_ac"):
        if ext in TEHLIKELI_UZANTILAR and not ayar_al("tehlikeli_calistir"):
            _klasorde_goster(yol)
            gosterildi = True
        else:
            try:
                os.startfile(os.path.normpath(yol))
            except Exception:
                pass
    if ayar_al("klasorde_goster") and not gosterildi:
        _klasorde_goster(yol)


def _klasor_durumu(klasor):
    durum = {}
    if not klasor or not os.path.isdir(klasor):
        return durum
    try:
        for ad in os.listdir(klasor):
            if ad.lower().endswith(GECICI_UZANTILAR):
                continue
            tam = os.path.join(klasor, ad)
            if os.path.isfile(tam):
                durum[ad] = os.path.getmtime(tam)
    except Exception:
        pass
    return durum


def _indirilen_dosyayi_bul(motor, klasor, baslangic, onceki_durum):
    dogrudan_yol = getattr(motor, "indirilen_yol", None)
    if dogrudan_yol and os.path.isfile(dogrudan_yol):
        return dogrudan_yol

    guncel_durum = _klasor_durumu(klasor)
    degisenler = []
    for ad, mtime in guncel_durum.items():
        if ad not in onceki_durum or mtime > onceki_durum[ad] + 0.05:
            degisenler.append((mtime, os.path.join(klasor, ad)))

    if degisenler:
        degisenler.sort(key=lambda x: x[0], reverse=True)
        return degisenler[0][1]

    adaylar = []
    for ad, mtime in guncel_durum.items():
        tam = os.path.join(klasor, ad)
        try:
            en_son = max(os.path.getctime(tam), mtime)
            if en_son >= baslangic - 3:
                adaylar.append((en_son, tam))
        except Exception:
            pass

    if adaylar:
        adaylar.sort(key=lambda x: x[0], reverse=True)
        return adaylar[0][1]

    return None


def medya_sayfasini_bagla(sayfa):
    orijinal = sayfa.baslat

    def yeni_baslat(*_):
        eski_motor = sayfa.motor
        klasor = sayfa.klasor_input.text().strip()
        onceki_durum = _klasor_durumu(klasor)
        baslangic = time.time()
        orijinal()
        motor = sayfa.motor
        if motor is eski_motor or not motor:
            return

        def bitti():
            if "✔" not in sayfa.lbl_durum.text():
                return
            yol = _indirilen_dosyayi_bul(motor, klasor, baslangic, onceki_durum)
            if yol:
                dosyayi_isle(yol)

        motor.finished.connect(bitti)

    sayfa.btn_indir.clicked.disconnect()
    sayfa.btn_indir.clicked.connect(yeni_baslat)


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

        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p.drawText(QRectF(0, 8, w - 70, 24), Qt.AlignLeft | Qt.AlignVCenter, self.baslik)
        p.setPen(QColor("#8a93ad"))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(0, 34, w - 70, 20), Qt.AlignLeft | Qt.AlignVCenter, self.aciklama)

        tw, th = 48, 26
        tx, ty = w - tw - 4, (h - th) / 2
        kapali, acik = QColor("#2a3050"), QColor("#6b8aff")
        renk = QColor(*(int(kapali.getRgb()[i] + (acik.getRgb()[i] - kapali.getRgb()[i]) * x) for i in range(3)))
        p.setPen(Qt.NoPen)
        p.setBrush(renk)
        p.drawRoundedRect(QRectF(tx, ty, tw, th), th / 2, th / 2)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(tx + 3 + x * (tw - th), ty + 3, th - 6, th - 6))


class AyarlarSayfasi(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(12)

        baslik = QLabel("Ayarlar")
        baslik.setProperty("class", "baslik")
        alt = QLabel("İndirme davranışı ve Instagram Veri Çekici oturum ayarları. Değişiklikler anında kaydedilir.")
        alt.setProperty("class", "alt_metin")
        layout.addWidget(baslik)
        layout.addWidget(alt)
        layout.addSpacing(8)

        indirme_baslik = QLabel("İndirme Ayarları")
        indirme_baslik.setStyleSheet("font-size: 15px; font-weight: bold; color: #cdd6f4;")
        layout.addWidget(indirme_baslik)

        kart = QFrame()
        kart.setStyleSheet("QFrame { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 12px; }")
        ic = QVBoxLayout(kart)
        ic.setContentsMargins(22, 10, 22, 10)

        secenekler = [
            ("oto_ac", "İndirme bitince dosyayı aç", "İndirilen medya veya dosya varsayılan programıyla açılır."),
            ("klasorde_goster", "İndirme bitince klasörde göster", "Dosya Gezgini'nde indirilen dosya seçili olarak gösterilir."),
            ("tehlikeli_calistir", "Tehlikeli dosyaları çalıştır", ".exe, .bat, .ps1 gibi dosyalar. Kapalıyken sadece klasörde gösterilir."),
        ]
        for anahtar, b, a in secenekler:
            cb = Anahtar(b, a)
            cb.setStyleSheet("background: transparent; border: none;")
            cb.setChecked(bool(ayar_al(anahtar)))
            cb.toggled.connect(lambda d, c=cb, k=anahtar: self._degisti(c, k, d))
            ic.addWidget(cb)

        layout.addWidget(kart)
        layout.addSpacing(12)

        ig_baslik = QLabel("Instagram Veri Çekici")
        ig_baslik.setStyleSheet("font-size: 15px; font-weight: bold; color: #cdd6f4;")
        layout.addWidget(ig_baslik)

        ig_kart = QFrame()
        ig_kart.setStyleSheet("QFrame { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 12px; }")
        ig_ic = QHBoxLayout(ig_kart)
        ig_ic.setContentsMargins(22, 18, 22, 18)
        ig_ic.setSpacing(15)

        ig_yazi_layout = QVBoxLayout()
        ig_yazi_layout.setSpacing(4)
        ig_kart_baslik = QLabel("Instagram Oturum Hesabı")
        ig_kart_baslik.setStyleSheet("font-size: 14px; font-weight: bold; color: #ffffff; border: none; background: transparent;")

        oturum_var = os.path.isdir(os.path.join(BASE_DIR, "BotKlasoru"))
        durum_metni = "Kayıtlı tarayıcı oturumu hazır (BotKlasoru)." if oturum_var else "Henüz hesap girişi yapılmamış. Takipçi çekmek için giriş yapın."
        self.lbl_ig_oturum = QLabel(durum_metni)
        self.lbl_ig_oturum.setStyleSheet("font-size: 12px; color: #8a93ad; border: none; background: transparent;")

        ig_yazi_layout.addWidget(ig_kart_baslik)
        ig_yazi_layout.addWidget(self.lbl_ig_oturum)

        self.btn_ig_kurulum = QPushButton("⚙️ Hesap Girişi Yap / Değiştir")
        self.btn_ig_kurulum.setProperty("class", "normal")
        self.btn_ig_kurulum.setFixedSize(220, 42)
        self.btn_ig_kurulum.setCursor(Qt.PointingHandCursor)
        self.btn_ig_kurulum.clicked.connect(self.hesap_kurulum_baslat)

        ig_ic.addLayout(ig_yazi_layout, 1)
        ig_ic.addWidget(self.btn_ig_kurulum)

        layout.addWidget(ig_kart)
        layout.addStretch()

    def hesap_kurulum_baslat(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Hesap Girişi")
        msg.setText(
            "Tamam'a bastığınızda yeni bir terminal penceresi açılacak. "
            "Açılan tarayıcıda Instagram hesabınıza giriş yapıp 'Bilgilerini Kaydet' deyin. "
            "Terminalde ENTER'a basıp bitirdikten sonra IG Toplayıcı sekmesinden tarama yapabilirsiniz."
        )
        msg.exec_()

        self.lbl_ig_oturum.setText("İlk kurulum ekranı (Terminal) açıldı, giriş bekleniyor...")
        self.lbl_ig_oturum.setStyleSheet("font-size: 12px; color: #a6e3a1; border: none; background: transparent;")
        kurulum_betigi = os.path.join(BASE_DIR, "ilk_kurulum.py")
        subprocess.Popen(f'start cmd /k python "{kurulum_betigi}"', cwd=BASE_DIR, shell=True)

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
