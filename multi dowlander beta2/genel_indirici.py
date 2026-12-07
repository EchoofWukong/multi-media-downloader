import os
import json
import requests
import subprocess
from urllib.parse import urlparse, unquote, parse_qs
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QProgressBar, QFileDialog,
                             QMessageBox, QCheckBox, QListWidget, QListWidgetItem)
from PyQt5.QtCore import QThread, pyqtSignal, Qt
from url_dogrulayici import genel_indirici_dogrula

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GECMIS_DOSYASI = os.path.join(BASE_DIR, "genel_indirici_gecmis.json")

TEHLIKELI_UZANTILAR = (
    ".exe", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse",
    ".msi", ".msp", ".scr", ".com", ".cpl", ".hta", ".wsf", ".wsh",
    ".lnk", ".url", ".reg", ".inf", ".msc", ".jar", ".pif", ".chm",
    ".application", ".scf", ".dll", ".py", ".pyw",
    ".docm", ".xlsm", ".pptm", ".iso", ".img"
)

ISTEK_BASLIKLARI = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}


def _explorer_sec(yol):
    norm_yol = os.path.normpath(yol)
    subprocess.Popen(f'explorer /select,"{norm_yol}"', shell=True)


class IndirmeThread(QThread):
    progress_guncelle = pyqtSignal(int)
    durum_guncelle = pyqtSignal(str)
    tamamlandi = pyqtSignal(str)

    def __init__(self, url, kayit_yolu):
        super().__init__()
        self.url = url
        self.kayit_yolu = kayit_yolu
        self.iptal_edildi = False

    def run(self):
        try:
            self.durum_guncelle.emit("Bağlantı kuruluyor...")
            response = requests.get(self.url, headers=ISTEK_BASLIKLARI, stream=True, timeout=15)
            response.raise_for_status()

            toplam_boyut = int(response.headers.get('content-length', 0))
            if toplam_boyut == 0:
                self.durum_guncelle.emit("Dosya boyutu bilinemiyor, indiriliyor...")

            indirilen = 0
            chunk_size = 1024 * 1024

            with open(self.kayit_yolu, 'wb') as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if self.iptal_edildi:
                        break
                    if chunk:
                        f.write(chunk)
                        indirilen += len(chunk)
                        if toplam_boyut > 0:
                            yuzde = int((indirilen / toplam_boyut) * 100)
                            self.progress_guncelle.emit(yuzde)

            if self.iptal_edildi:
                if os.path.exists(self.kayit_yolu):
                    os.remove(self.kayit_yolu)
                self.durum_guncelle.emit("⚠️ İndirme durduruldu.")
                self.progress_guncelle.emit(0)
                self.tamamlandi.emit("")
                return

            self.durum_guncelle.emit("✅ İndirme Tamamlandı!")
            self.progress_guncelle.emit(100)
            self.tamamlandi.emit(self.kayit_yolu)

        except requests.exceptions.MissingSchema:
            self.durum_guncelle.emit("❌ Hata: Link 'http://' veya 'https://' ile başlamalıdır.")
            self.tamamlandi.emit("")
        except Exception as e:
            if os.path.exists(self.kayit_yolu):
                try:
                    os.remove(self.kayit_yolu)
                except OSError:
                    pass
            self.durum_guncelle.emit(f"❌ İndirme hatası: {str(e)}")
            self.progress_guncelle.emit(0)
            self.tamamlandi.emit("")


class GenelIndiriciSayfasi(QWidget):
    def __init__(self):
        super().__init__()
        self.thread = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        baslik = QLabel("Genel Dosya İndirici")
        baslik.setProperty("class", "baslik")

        alt_metin = QLabel("Oyun, program veya herhangi bir dosyanın doğrudan indirme linkini yapıştırın.")
        alt_metin.setProperty("class", "alt_metin")

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("İndirme linkini buraya yapıştırın (http:// veya https://)...")

        cb_layout = QHBoxLayout()
        cb_style = "QCheckBox { color: #cdd6f4; font-size: 13px; font-weight: bold; padding: 5px; }"

        self.oto_ac_cb = QCheckBox("İndirme Bittiğinde Otomatik Aç")
        self.oto_ac_cb.setStyleSheet(cb_style)
        self.oto_ac_cb.setChecked(False)

        self.guvenlik_cb = QCheckBox("Tehlikeli Dosyaları (.exe, .bat, .ps1 vb.) Çalıştır")
        self.guvenlik_cb.setStyleSheet(cb_style)
        self.guvenlik_cb.setChecked(False)
        self.guvenlik_cb.setToolTip(f"Kapsanan uzantılar: {', '.join(TEHLIKELI_UZANTILAR)}")

        cb_layout.addWidget(self.oto_ac_cb)
        cb_layout.addWidget(self.guvenlik_cb)
        cb_layout.addStretch()

        self.indir_btn = QPushButton("İNDİR")
        self.indir_btn.setProperty("class", "indir_btn")
        self.indir_btn.setFixedHeight(50)
        self.indir_btn.clicked.connect(self.indirme_baslat)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(25)

        self.durum_label = QLabel("Hazır")
        self.durum_label.setProperty("class", "alt_metin")
        self.durum_label.setStyleSheet("font-size: 14px; font-weight: bold;")

        gecmis_baslik = QLabel("İndirme Geçmişi (Klasörde görmek için çift tıklayın)")
        gecmis_baslik.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 10px; color: #8a93ad;")

        self.gecmis_listesi = QListWidget()
        self.gecmis_listesi.setStyleSheet("""
            QListWidget {
                background-color: #0f1424; border: 2px solid #2a3050; border-radius: 10px;
                padding: 5px; color: #8a93ad; font-size: 13px;
            }
            QListWidget::item { padding: 10px; border-bottom: 1px solid #1b2a5e; }
            QListWidget::item:hover { background-color: #1b2a5e; color: #ffffff; border-radius: 5px; }
        """)
        self.gecmis_listesi.itemDoubleClicked.connect(self.gecmis_cift_tiklandi)

        layout.addWidget(baslik)
        layout.addWidget(alt_metin)
        layout.addWidget(self.url_input)
        layout.addLayout(cb_layout)
        layout.addWidget(self.indir_btn)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.durum_label)
        layout.addWidget(gecmis_baslik)
        layout.addWidget(self.gecmis_listesi)

        self.gecmisi_yukle()

    def durdur(self):
        if self.thread and self.thread.isRunning():
            self.thread.iptal_edildi = True
            self.thread.wait(1500)

    def gecmisi_yukle(self):
        if os.path.exists(GECMIS_DOSYASI):
            try:
                with open(GECMIS_DOSYASI, 'r', encoding='utf-8') as f:
                    gecmis_verileri = json.load(f)
                    if isinstance(gecmis_verileri, list):
                        for veri in gecmis_verileri:
                            if isinstance(veri, dict):
                                self.gecmis_ui_ekle(
                                    veri.get('dosya_adi', 'Bilinmeyen Dosya'),
                                    veri.get('kayit_yolu', ''),
                                    uste_ekle=False
                                )
            except Exception:
                pass

    def gecmisi_kaydet(self, dosya_adi, kayit_yolu):
        gecmis_verileri = []
        if os.path.exists(GECMIS_DOSYASI):
            try:
                with open(GECMIS_DOSYASI, 'r', encoding='utf-8') as f:
                    okunan = json.load(f)
                    if isinstance(okunan, list):
                        gecmis_verileri = okunan
            except Exception:
                pass

        gecmis_verileri.insert(0, {"dosya_adi": dosya_adi, "kayit_yolu": kayit_yolu})

        try:
            with open(GECMIS_DOSYASI, 'w', encoding='utf-8') as f:
                json.dump(gecmis_verileri, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def gecmis_ui_ekle(self, dosya_adi, kayit_yolu, uste_ekle=True):
        item = QListWidgetItem(f"📁 {dosya_adi}")
        item.setData(Qt.UserRole, kayit_yolu)

        if uste_ekle:
            self.gecmis_listesi.insertItem(0, item)
        else:
            self.gecmis_listesi.addItem(item)

    def indirme_baslat(self):
        gecerli, sonuc = genel_indirici_dogrula(self.url_input.text())
        if not gecerli:
            self.durum_label.setText(f"⚠️ {sonuc}")
            QMessageBox.warning(self, "Geçersiz İndirme Linki", sonuc)
            return

        url = sonuc
        dosya_adi = "indirilen_dosya"

        try:
            parsed_url = urlparse(url)
            path_filename = os.path.basename(parsed_url.path)

            if path_filename and '.' in path_filename:
                dosya_adi = unquote(path_filename)
            else:
                params = parse_qs(parsed_url.query)
                if 'name' in params and params['name']:
                    dosya_adi = unquote(params['name'][0])
                    if '.' not in dosya_adi and path_filename and '.' in path_filename:
                        dosya_adi += os.path.splitext(path_filename)[1]
                elif 'filename' in params and params['filename']:
                    dosya_adi = unquote(params['filename'][0])
        except Exception:
            pass

        for uzanti in ('.mp3', '.mp4', '.zip', '.rar', '.exe', '.msi'):
            if '.' not in dosya_adi and uzanti in url.lower():
                dosya_adi += uzanti
                break

        kaydetme_yolu, _ = QFileDialog.getSaveFileName(
            self, "Dosyayı Nereye Kaydetmek İstersiniz?", dosya_adi, "Tüm Dosyalar (*.*)"
        )

        if not kaydetme_yolu:
            self.durum_label.setText("İndirme iptal edildi.")
            return

        self.indir_btn.setEnabled(False)
        self.indir_btn.setText("⏳ İNDİRİLİYOR...")
        self.progress_bar.setValue(0)
        self.durum_label.setText("Bağlanıyor ve indiriliyor...")

        self.thread = IndirmeThread(url, kaydetme_yolu)
        self.thread.progress_guncelle.connect(self.progress_bar.setValue)
        self.thread.durum_guncelle.connect(self.durum_label.setText)
        self.thread.tamamlandi.connect(self.indirme_bitti)
        self.thread.start()

    def indirme_bitti(self, kayit_yolu):
        self.indir_btn.setEnabled(True)
        self.indir_btn.setText("İNDİR")
        self.progress_bar.setValue(0)

        if kayit_yolu:
            self.url_input.clear()
            dosya_adi = os.path.basename(kayit_yolu)

            self.gecmis_ui_ekle(dosya_adi, kayit_yolu, uste_ekle=True)
            self.gecmisi_kaydet(dosya_adi, kayit_yolu)

            if self.oto_ac_cb.isChecked():
                _, ext = os.path.splitext(kayit_yolu)

                try:
                    if ext.lower() in TEHLIKELI_UZANTILAR and not self.guvenlik_cb.isChecked():
                        _explorer_sec(kayit_yolu)
                    else:
                        os.startfile(os.path.normpath(kayit_yolu))
                except Exception as e:
                    QMessageBox.warning(self, "Hata", f"Dosya açılamadı: {e}")

    def gecmis_cift_tiklandi(self, item):
        dosya_yolu = item.data(Qt.UserRole)

        if dosya_yolu and os.path.exists(dosya_yolu):
            try:
                _explorer_sec(dosya_yolu)
            except Exception as e:
                QMessageBox.warning(self, "Hata", f"Klasör açılamadı: {e}")
        else:
            QMessageBox.warning(self, "Hata", "Dosya bulunamadı! Silinmiş veya yeri değiştirilmiş olabilir.")
