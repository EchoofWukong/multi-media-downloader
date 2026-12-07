import os
import re
import requests
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
                             QLabel, QProgressBar, QFileDialog, QButtonGroup, QApplication, QComboBox, QMessageBox)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
import yt_dlp
import imageio_ffmpeg
from playwright.sync_api import sync_playwright
from url_dogrulayici import ig_medya_dogrula

KLASOR = os.path.dirname(os.path.abspath(__file__))
COOKIE_DOSYASI = os.path.join(KLASOR, "cookies.txt")
SON_KLASOR_DOSYASI = os.path.join(KLASOR, "son_klasor.txt")

MASAUSTU_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

AYRILMIS_YOLLAR = {"p", "reel", "reels", "stories", "explore", "tv", "accounts", "direct"}


def son_klasoru_al():
    try:
        if os.path.exists(SON_KLASOR_DOSYASI):
            with open(SON_KLASOR_DOSYASI, "r", encoding="utf-8") as f:
                klasor = f.read().strip()
                if os.path.isdir(klasor):
                    return klasor
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Desktop")


def son_klasoru_kaydet(klasor):
    try:
        with open(SON_KLASOR_DOSYASI, "w", encoding="utf-8") as f:
            f.write(klasor)
    except Exception:
        pass


def cerez_oku():
    cerezler = {}
    if not os.path.exists(COOKIE_DOSYASI):
        return cerezler
    try:
        with open(COOKIE_DOSYASI, "r", encoding="utf-8", errors="ignore") as f:
            for satir in f:
                satir = satir.rstrip("\r\n")
                if satir.startswith("#HttpOnly_"):
                    satir = satir[len("#HttpOnly_"):]
                elif not satir.strip() or satir.startswith("#"):
                    continue
                parca = satir.split("\t")
                if len(parca) < 7:
                    parca = satir.split(None, 6)
                if len(parca) >= 7 and "instagram.com" in parca[0]:
                    cerezler[parca[5]] = parca[6].strip()
    except Exception:
        pass
    return cerezler


def kullanici_adi_bul(girdi):
    girdi = girdi.strip()
    m = re.search(r"instagram\.com/([\w.]+)", girdi)
    if m:
        ad = m.group(1)
        return None if ad.lower() in AYRILMIS_YOLLAR else ad
    ad = girdi.strip("@").strip("/")
    return ad if re.fullmatch(r"[\w.]+", ad) else None


def _hata_metni_temizle(hata):
    temiz = re.sub(r"\x1b\[[0-9;]*m", "", str(hata)).strip()
    alt = temiz.lower()
    if "no video formats found" in alt:
        return "Bu gönderide video bulunamadı (yalnızca fotoğraf içeren gönderi olabilir)."
    if "login required" in alt or "rate-limit" in alt or "cookies" in alt:
        return "Instagram girişi gerekli veya istek sınırı aşıldı (cookies.txt dosyasını güncelleyin)."
    if "private" in alt or "not available" in alt or "404" in alt:
        return "Gönderi gizli, silinmiş veya erişilemiyor."
    if "timed out" in alt or "connection" in alt:
        return "Bağlantı zaman aşımına uğradı. İnternet bağlantınızı kontrol edin."
    return temiz[:110]


class IgMotor(QThread):
    ilerleme = pyqtSignal(int, str, str)

    def __init__(self, url, mod, klasor, kalite):
        super().__init__()
        self.url = url
        self.mod = mod
        self.klasor = klasor
        self.kalite = kalite
        self.hatalar = []
        self.indirilen_yol = None
        self.iptal_edildi = False

    def run(self):
        try:
            self.ilerleme.emit(0, "Başlıyor...", "")
            if not os.path.isdir(self.klasor):
                raise RuntimeError("Kayıt klasörü bulunamadı.")
            if self.mod == "photo":
                self.profil_indir()
            else:
                self.medya_indir(self.mod == "audio")
        except Exception as e:
            if self.iptal_edildi:
                self.ilerleme.emit(0, "İptal edildi.", "")
            else:
                self.ilerleme.emit(0, f"Hata: {_hata_metni_temizle(e)}", "")

    def hook(self, d):
        if self.iptal_edildi:
            raise RuntimeError("İndirme kullanıcı tarafından iptal edildi.")
        if d["status"] == "downloading":
            t = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            f = d["downloaded_bytes"] / t if t > 0 else 0
            s = d.get("speed")
            h = f"{s / 1048576:.1f} MB/s" if s else ""
            self.ilerleme.emit(int(f * 100), f"İndiriliyor... %{int(f * 100)}", h)
        elif d["status"] == "finished":
            dosya = d.get("filename")
            if dosya:
                self.indirilen_yol = dosya
            self.ilerleme.emit(95, "Dosya işleniyor...", "")

    def pp_hook(self, d):
        if d.get("status") == "finished":
            fp = (d.get("info_dict") or {}).get("filepath")
            if fp and os.path.isfile(fp):
                self.indirilen_yol = fp

    def medya_indir(self, is_mp3):
        if "instagram.com" not in self.url:
            raise RuntimeError("Video veya ses için geçerli bir Instagram linki girin.")

        opts = {
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "no_color": True,
            "socket_timeout": 20,
            "retries": 3,
            "progress_hooks": [self.hook],
            "postprocessor_hooks": [self.pp_hook],
        }
        if os.path.exists(COOKIE_DOSYASI):
            opts["cookiefile"] = COOKIE_DOSYASI

        temiz_url = self.url.split("?")[0]

        ffmpeg_var = False
        try:
            ffmpeg_yolu = imageio_ffmpeg.get_ffmpeg_exe()
            if os.path.exists(ffmpeg_yolu):
                opts["ffmpeg_location"] = ffmpeg_yolu
                ffmpeg_var = True
        except Exception:
            pass

        if is_mp3:
            opts["outtmpl"] = os.path.join(self.klasor, "%(uploader)s_%(id)s (Ses).%(ext)s")
            opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
            if ffmpeg_var:
                opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192"
                }]
        else:
            opts["outtmpl"] = os.path.join(self.klasor, "%(uploader)s_%(id)s (Instagram).%(ext)s")
            opts["format"] = "best[ext=mp4]/best"

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(temiz_url, download=True)
            if info:
                hazir = ydl.prepare_filename(info)
                if is_mp3 and ffmpeg_var:
                    hazir = os.path.splitext(hazir)[0] + ".mp3"
                elif not is_mp3 and not os.path.isfile(hazir):
                    mp4_aday = os.path.splitext(hazir)[0] + ".mp4"
                    if os.path.isfile(mp4_aday):
                        hazir = mp4_aday
                if os.path.isfile(hazir):
                    self.indirilen_yol = hazir

        if not self.iptal_edildi:
            self.ilerleme.emit(100, "Bitti ✔", "")

    def profil_indir(self):
        user = kullanici_adi_bul(self.url)
        if not user:
            raise RuntimeError("Profil linki veya kullanıcı adı girin.")

        self.ilerleme.emit(15, "Profil bilgileri sorgulanıyor...", "")
        img_url = None

        cerez_dict = cerez_oku()
        playwright_cookies = []
        for isim, deger in cerez_dict.items():
            playwright_cookies.append({
                "name": isim,
                "value": deger,
                "domain": ".instagram.com",
                "path": "/",
                "secure": True
            })

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                context = browser.new_context(
                    user_agent=MASAUSTU_UA,
                    viewport={"width": 1280, "height": 800}
                )

                if playwright_cookies:
                    eklenen = 0
                    for c in playwright_cookies:
                        try:
                            context.add_cookies([c])
                            eklenen += 1
                        except Exception as e:
                            self.hatalar.append(f"Çerez atlandı ({c['name']}): {str(e)[:60]}")
                    self.ilerleme.emit(25, f"{eklenen} adet çerez yüklendi, kontrol ediliyor...", "")
                else:
                    self.ilerleme.emit(25, "Çerez bulunamadı, misafir modunda sorgulanıyor...", "")

                if self.iptal_edildi:
                    return

                try:
                    r_api = context.request.get(
                        f"https://www.instagram.com/api/v1/users/web_profile_info/?username={user}",
                        headers={
                            "X-IG-App-ID": "936619743392459",
                            "X-Requested-With": "XMLHttpRequest",
                            "Referer": f"https://www.instagram.com/{user}/"
                        },
                        timeout=15000
                    )
                    if r_api.ok:
                        u_api = (r_api.json().get("data") or {}).get("user") or {}
                        img_url = u_api.get("profile_pic_url_hd") or u_api.get("profile_pic_url")
                    else:
                        self.hatalar.append(f"API yanıtı: HTTP {r_api.status}")
                except Exception as e:
                    self.hatalar.append(f"API hatası: {str(e)[:80]}")

                if not img_url and not self.iptal_edildi:
                    page = context.new_page()

                    def handle_response(response):
                        nonlocal img_url
                        url = response.url
                        if ("/graphql" in url or "/api/v1/" in url) and response.request.resource_type in ["fetch", "xhr"]:
                            try:
                                json_data = response.json()
                                if "data" in json_data and "user" in json_data["data"]:
                                    u = json_data["data"]["user"]
                                    if u.get("username", "").lower() == user.lower():
                                        img_url = (
                                            u.get("hd_profile_pic_url_info", {}).get("url")
                                            or u.get("profile_pic_url_hd")
                                            or u.get("profile_pic_url")
                                        )
                                elif "user" in json_data and "hd_profile_pic_url_info" in json_data["user"]:
                                    u = json_data["user"]
                                    img_url = u.get("hd_profile_pic_url_info", {}).get("url")
                            except Exception:
                                pass

                    page.on("response", handle_response)
                    self.ilerleme.emit(45, f"@{user} profili yükleniyor...", "")
                    try:
                        page.goto(f"https://www.instagram.com/{user}/", wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(4500)
                        if not img_url:
                            og_img = page.locator('meta[property="og:image"]').get_attribute("content")
                            if og_img and "http" in og_img:
                                img_url = re.sub(r"s\d+x\d+/", "", og_img)
                    except Exception as e:
                        self.hatalar.append(f"Tarayıcı hatası: {str(e)[:80]}")
            finally:
                browser.close()

        if self.iptal_edildi:
            return

        if not img_url:
            raise RuntimeError("Profil fotoğrafı alınamadı. Kullanıcı adı hatalı, hesap gizli veya cookies.txt eksik.")

        self.ilerleme.emit(75, "HD profil fotoğrafı indiriliyor...", "")
        r = requests.get(img_url, headers={"User-Agent": MASAUSTU_UA}, timeout=20)
        if r.status_code != 200 or not r.content:
            raise RuntimeError(f"Fotoğraf indirilemedi (HTTP {r.status_code}).")

        yol = os.path.join(self.klasor, f"{user}_profil.jpg")
        with open(yol, "wb") as f:
            f.write(r.content)

        self.indirilen_yol = yol
        self.ilerleme.emit(100, "Kaydedildi ✔", "")


class InstagramSayfasi(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 30, 40, 30)

        self.setStyleSheet("""
            QComboBox { background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px; padding: 10px; color: #ffffff; font-size: 14px; font-weight: bold; }
            QComboBox:focus { border: 2px solid #6b8aff; }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background-color: #151b2d; color: #ffffff; selection-background-color: #1b2a5e; }
        """)

        baslik = QLabel("Instagram İndirme Araçları")
        baslik.setProperty("class", "baslik")
        layout.addWidget(baslik)

        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Instagram Gönderi, Reels veya Hikaye Linki Girin...")
        self.url_input.setClearButtonEnabled(True)
        self.url_input.setFixedHeight(48)
        self.url_input.returnPressed.connect(self.baslat)

        btn_yapistir = QPushButton("Yapıştır")
        btn_yapistir.setProperty("class", "normal")
        btn_yapistir.setFixedSize(100, 48)
        btn_yapistir.clicked.connect(lambda: self.url_input.setText(QApplication.clipboard().text().strip()))
        url_layout.addWidget(self.url_input)
        url_layout.addWidget(btn_yapistir)
        layout.addLayout(url_layout)
        layout.addSpacing(15)

        self.grup = QButtonGroup(self)
        kart_layout = QHBoxLayout()
        self.btn_video = QPushButton("Video / Reels\nmp4")
        self.btn_ses = QPushButton("Ses\nmp3")
        self.btn_profil = QPushButton("Profil\nFotoğrafı")

        for idx, btn in enumerate([self.btn_video, self.btn_ses, self.btn_profil]):
            btn.setProperty("class", "kart")
            btn.setFixedHeight(75)
            btn.setCheckable(True)
            self.grup.addButton(btn, idx)
            kart_layout.addWidget(btn)
        self.btn_video.setChecked(True)
        self.grup.buttonClicked.connect(self._mod_guncelle)
        layout.addLayout(kart_layout)
        layout.addSpacing(10)

        self.kalite_kutu = QComboBox()
        self.kalite_kutu.addItems(["En İyi Kalite (MP4 - Otomatik)"])
        self.kalite_kutu.setFixedHeight(44)
        self.kalite_kutu.setEnabled(False)
        layout.addWidget(self.kalite_kutu)
        layout.addSpacing(15)

        kayit_layout = QHBoxLayout()
        self.klasor_input = QLineEdit()
        self.klasor_input.setText(son_klasoru_al())
        self.klasor_input.setFixedHeight(44)
        btn_klasor = QPushButton("Klasör seç")
        btn_klasor.setProperty("class", "normal")
        btn_klasor.setFixedSize(100, 44)
        btn_klasor.clicked.connect(self.klasor_sec)
        kayit_layout.addWidget(self.klasor_input)
        kayit_layout.addWidget(btn_klasor)
        layout.addLayout(kayit_layout)
        layout.addSpacing(20)

        self.btn_indir = QPushButton("İNDİR")
        self.btn_indir.setProperty("class", "indir_btn")
        self.btn_indir.setFixedHeight(60)
        self.btn_indir.clicked.connect(self.baslat)
        layout.addWidget(self.btn_indir)
        layout.addSpacing(15)

        durum_layout = QHBoxLayout()
        cerez_durum = "Hazır (cookies.txt aktif)" if os.path.exists(COOKIE_DOSYASI) else "Hazır (cookies.txt bulunamadı)"
        self.lbl_durum = QLabel(cerez_durum)
        self.lbl_durum.setProperty("class", "alt_metin")
        self.lbl_hiz = QLabel("")
        self.lbl_hiz.setProperty("class", "alt_metin")
        self.lbl_hiz.setAlignment(Qt.AlignRight)
        durum_layout.addWidget(self.lbl_durum)
        durum_layout.addWidget(self.lbl_hiz)

        self.bar = QProgressBar()
        self.bar.setFixedHeight(8)
        layout.addLayout(durum_layout)
        layout.addWidget(self.bar)
        layout.addStretch()

        self.motor = None

    def _mod_guncelle(self):
        if self.btn_profil.isChecked():
            self.url_input.setPlaceholderText("Instagram Profil Linki veya Kullanıcı Adı Girin (Örn: natgeo)")
            self.kalite_kutu.setItemText(0, "Orijinal HD Profil Fotoğrafı (JPG)")
        elif self.btn_ses.isChecked():
            self.url_input.setPlaceholderText("Sesi İndirilecek Instagram Gönderi veya Reels Linki Girin...")
            self.kalite_kutu.setItemText(0, "Yüksek Kalite Ses (MP3 - 192 kbps)")
        else:
            self.url_input.setPlaceholderText("Instagram Gönderi, Reels veya Hikaye Linki Girin...")
            self.kalite_kutu.setItemText(0, "En İyi Kalite (MP4 - Otomatik)")

    def durdur(self):
        if self.motor and self.motor.isRunning():
            self.motor.iptal_edildi = True
            self.motor.wait(1500)

    def klasor_sec(self):
        secilen = QFileDialog.getExistingDirectory(self, "Kayıt Yeri Seç")
        if secilen:
            self.klasor_input.setText(secilen)
            son_klasoru_kaydet(secilen)

    def baslat(self):
        if self.motor and self.motor.isRunning():
            return

        ham_girdi = self.url_input.text().strip()
        k = self.klasor_input.text().strip()
        m = "audio" if self.btn_ses.isChecked() else "photo" if self.btn_profil.isChecked() else "video"

        gecerli, sonuc = ig_medya_dogrula(ham_girdi, m)
        if not gecerli:
            self.lbl_durum.setText(f"⚠️ {sonuc}")
            self.lbl_hiz.setText("")
            QMessageBox.warning(self, "Geçersiz Bağlantı / Seçim", sonuc)
            return

        if not k or not os.path.isdir(k):
            uyari = "Geçerli bir kayıt klasörü seçin!"
            self.lbl_durum.setText(f"⚠️ {uyari}")
            QMessageBox.warning(self, "Klasör Hatası", uyari)
            return

        self.btn_indir.setEnabled(False)
        self.bar.setValue(0)
        self.motor = IgMotor(sonuc, m, k, self.kalite_kutu.currentText())
        self.motor.ilerleme.connect(
            lambda y, t, h: (self.bar.setValue(y), self.lbl_durum.setText(t), self.lbl_hiz.setText(h)))
        self.motor.finished.connect(lambda: self.btn_indir.setEnabled(True))
        self.motor.start()
