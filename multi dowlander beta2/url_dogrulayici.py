import re
from urllib.parse import urlparse, parse_qs

IG_MEDYA_YOLLARI = {"p", "reel", "reels", "tv", "stories"}
IG_SISTEM_YOLLARI = {
    "explore", "direct", "accounts", "about", "legal", "privacy",
    "terms", "developer", "directory", "lite", "nametag", "session", "web"
}
TT_SISTEM_YOLLARI = {"tag", "music", "discover", "explore", "live", "following", "foryou"}
KULLANICI_RE = re.compile(r"^[a-zA-Z0-9._]{1,30}$")


def _url_normalize(girdi):
    metin = girdi.strip()
    if not metin or " " in metin:
        return metin
    if re.match(r"^https?://", metin, re.IGNORECASE):
        return metin
    if re.match(r"^(www\.|m\.|vm\.|vt\.|music\.|youtu\.be|youtube\.com|instagram\.com|tiktok\.com)", metin, re.IGNORECASE):
        return "https://" + metin
    return metin


def _kullanici_adi_gecerli_mi(ad):
    if not ad or ".." in ad or ad.endswith("."):
        return False
    return bool(KULLANICI_RE.fullmatch(ad))


def girdi_siniflandir(ham_girdi):
    girdi = _url_normalize(ham_girdi)
    if not girdi:
        return {"tur": "empty", "url": "", "kullanici": None}

    if re.match(r"^https?://", girdi, re.IGNORECASE):
        try:
            parsed = urlparse(girdi)
        except Exception:
            return {"tur": "invalid", "url": girdi, "kullanici": None}

        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        if not host or "." not in host:
            return {"tur": "invalid", "url": girdi, "kullanici": None}

        parcalar = [p for p in parsed.path.split("/") if p]
        sorgu = parse_qs(parsed.query)

        if host == "youtu.be":
            if parcalar:
                return {"tur": "yt_media", "url": girdi, "kullanici": None}
            return {"tur": "yt_home", "url": girdi, "kullanici": None}

        if host == "youtube.com" or host.endswith(".youtube.com"):
            if not parcalar:
                if "v" in sorgu:
                    return {"tur": "yt_media", "url": girdi, "kullanici": None}
                if "list" in sorgu:
                    return {"tur": "yt_playlist", "url": girdi, "kullanici": None}
                return {"tur": "yt_home", "url": girdi, "kullanici": None}

            ilk = parcalar[0].lower()
            if ilk.startswith("@") or ilk in {"channel", "c", "user"}:
                return {"tur": "yt_profile", "url": girdi, "kullanici": parcalar[-1].lstrip("@")}
            if ilk == "playlist":
                if "v" in sorgu:
                    return {"tur": "yt_media", "url": girdi, "kullanici": None}
                return {"tur": "yt_playlist", "url": girdi, "kullanici": None}
            if ilk in {"watch", "shorts", "live", "embed", "v"}:
                return {"tur": "yt_media", "url": girdi, "kullanici": None}
            return {"tur": "yt_other", "url": girdi, "kullanici": None}

        if host == "instagram.com" or host.endswith(".instagram.com"):
            if not parcalar:
                return {"tur": "ig_home", "url": girdi, "kullanici": None}

            ilk = parcalar[0].lower()
            if ilk in IG_MEDYA_YOLLARI:
                return {"tur": "ig_media", "url": girdi, "kullanici": None}
            if ilk in IG_SISTEM_YOLLARI:
                return {"tur": "ig_system", "url": girdi, "kullanici": None}
            if len(parcalar) >= 2 and parcalar[1].lower() in IG_MEDYA_YOLLARI:
                return {"tur": "ig_media", "url": girdi, "kullanici": parcalar[0]}

            aday = parcalar[0].lstrip("@")
            if _kullanici_adi_gecerli_mi(aday):
                return {"tur": "ig_profile", "url": girdi, "kullanici": aday}
            return {"tur": "ig_system", "url": girdi, "kullanici": None}

        if host in {"vm.tiktok.com", "vt.tiktok.com"}:
            if parcalar:
                return {"tur": "tt_media", "url": girdi, "kullanici": None}
            return {"tur": "tt_home", "url": girdi, "kullanici": None}

        if host == "tiktok.com" or host.endswith(".tiktok.com"):
            if not parcalar:
                return {"tur": "tt_home", "url": girdi, "kullanici": None}

            ilk = parcalar[0].lower()
            if ilk in TT_SISTEM_YOLLARI:
                return {"tur": "tt_system", "url": girdi, "kullanici": None}
            if ilk == "t" and len(parcalar) >= 2:
                return {"tur": "tt_media", "url": girdi, "kullanici": None}
            if ilk == "v" and len(parcalar) >= 2:
                return {"tur": "tt_media", "url": girdi, "kullanici": None}
            if len(parcalar) >= 3 and parcalar[1].lower() in {"video", "photo"}:
                return {"tur": "tt_media", "url": girdi, "kullanici": parcalar[0].lstrip("@")}
            if ilk.startswith("@") and len(parcalar) == 1:
                aday = parcalar[0].lstrip("@")
                if _kullanici_adi_gecerli_mi(aday):
                    return {"tur": "tt_profile", "url": girdi, "kullanici": aday}
                return {"tur": "tt_system", "url": girdi, "kullanici": None}
            return {"tur": "tt_system", "url": girdi, "kullanici": None}

        return {"tur": "other_url", "url": girdi, "kullanici": None}

    temiz_ad = girdi.lstrip("@").strip("/")
    if _kullanici_adi_gecerli_mi(temiz_ad):
        return {"tur": "username", "url": temiz_ad, "kullanici": temiz_ad}

    return {"tur": "invalid", "url": girdi, "kullanici": None}


def ig_medya_dogrula(ham_girdi, mod):
    bilgi = girdi_siniflandir(ham_girdi)
    tur = bilgi["tur"]

    if tur == "empty":
        return False, "Lütfen bir Instagram linki veya kullanıcı adı girin!"
    if tur.startswith("yt_"):
        return False, "Bu bir YouTube linki! İndirmek için sol menüden '▶️ YouTube' sekmesine geçin."
    if tur.startswith("tt_"):
        return False, "Bu bir TikTok linki! İndirmek için sol menüden '🎵 TikTok' sekmesine geçin."
    if tur == "other_url":
        return False, "Geçersiz link! Bu sekmede yalnızca Instagram bağlantıları veya kullanıcı adları kullanılabilir."
    if tur == "ig_home":
        return False, "Instagram ana sayfa linki girdiniz! Lütfen gönderi, Reels veya profil linki yapıştırın."
    if tur == "ig_system":
        return False, "Bu Instagram sayfası (keşfet, mesajlar veya hesap ayarları) indirilemez."

    if mod in ("video", "audio"):
        if tur == "ig_media":
            return True, bilgi["url"]
        if tur == "ig_profile":
            return False, "Profil linki girdiniz! Video veya ses indirmek için gönderi (/p/), Reels (/reel/) ya da hikaye linki yapıştırın. Profil fotoğrafı için 'Profil Fotoğrafı' seçeneğini seçin."
        if tur == "username":
            return False, "Kullanıcı adı girdiniz! Video veya ses indirmek için gönderi (/p/) ya da Reels (/reel/) linki yapıştırın. Profil fotoğrafı indirecekseniz 'Profil Fotoğrafı' seçeneğini seçin."
        return False, "Geçersiz giriş! Video veya ses indirmek için geçerli bir Instagram gönderi/Reels linki girin."

    if mod == "photo":
        if tur in ("ig_profile", "username"):
            return True, bilgi["kullanici"]
        if tur == "ig_media":
            return False, "Gönderi, Reels veya hikaye linki girdiniz! Profil fotoğrafı indirmek için profil linki (instagram.com/kullanici) veya kullanıcı adı girin."
        return False, "Geçersiz giriş! Profil fotoğrafı indirmek için Instagram profil linki veya kullanıcı adı girin."

    return False, "Geçersiz işlem modu."


def yt_link_dogrula(ham_girdi):
    bilgi = girdi_siniflandir(ham_girdi)
    tur = bilgi["tur"]

    if tur == "empty":
        return False, "Lütfen bir YouTube linki girin!"
    if tur.startswith("ig_"):
        return False, "Bu bir Instagram linki! İndirmek için sol menüden '📸 Instagram Medya' sekmesine geçin."
    if tur.startswith("tt_"):
        return False, "Bu bir TikTok linki! İndirmek için sol menüden '🎵 TikTok' sekmesine geçin."
    if tur == "username":
        return False, "Kullanıcı adı girdiniz! YouTube sekmesinde yalnızca video veya Shorts linki indirilebilir."
    if tur == "other_url" or tur == "invalid":
        return False, "Geçersiz link! Lütfen geçerli bir YouTube video veya Shorts bağlantısı yapıştırın."
    if tur == "yt_home":
        return False, "YouTube ana sayfa linki girdiniz! Lütfen tek bir video veya Shorts linki yapıştırın."
    if tur == "yt_profile":
        return False, "Kanal veya profil linki girdiniz! Lütfen indirmek istediğiniz videonun ya da Shorts'un linkini yapıştırın."
    if tur == "yt_playlist":
        return False, "Oynatma listesi (Playlist) linki girdiniz! Lütfen tek bir video veya Shorts linki yapıştırın."
    if tur == "yt_other":
        return False, "Bu YouTube adresi desteklenmiyor! Lütfen geçerli bir video veya Shorts linki yapıştırın."

    return True, bilgi["url"]


def tt_medya_dogrula(ham_girdi, mod):
    bilgi = girdi_siniflandir(ham_girdi)
    tur = bilgi["tur"]

    if tur == "empty":
        return False, "Lütfen bir TikTok linki veya kullanıcı adı girin!"
    if tur.startswith("yt_"):
        return False, "Bu bir YouTube linki! İndirmek için sol menüden '▶️ YouTube' sekmesine geçin."
    if tur.startswith("ig_"):
        return False, "Bu bir Instagram linki! İndirmek için sol menüden '📸 Instagram Medya' sekmesine geçin."
    if tur == "other_url":
        return False, "Geçersiz link! Bu sekmede yalnızca TikTok bağlantıları veya kullanıcı adları kullanılabilir."
    if tur == "tt_home":
        return False, "TikTok ana sayfa linki girdiniz! Lütfen bir TikTok video linki veya profil adresi yapıştırın."
    if tur == "tt_system":
        return False, "Etiket, müzik veya keşfet sayfası linki indirilemez! Lütfen doğrudan video linki veya profil adresi girin."

    if mod in ("video", "audio"):
        if tur == "tt_media":
            return True, bilgi["url"]
        if tur == "tt_profile":
            return False, "Profil linki girdiniz! Video veya ses indirmek için TikTok video linki yapıştırın. Profil fotoğrafı için 'Profil Fotoğrafı' seçeneğini seçin."
        if tur == "username":
            return False, "Kullanıcı adı girdiniz! Video veya ses indirmek için TikTok video linki yapıştırın. Profil fotoğrafı için 'Profil Fotoğrafı' seçeneğini seçin."
        return False, "Geçersiz giriş! Video veya ses indirmek için geçerli bir TikTok video linki girin."

    if mod == "photo":
        if tur == "tt_media":
            return True, ("video", bilgi["url"])
        if tur in ("tt_profile", "username"):
            return True, ("profile", bilgi["kullanici"])
        return False, "Geçersiz giriş! Profil fotoğrafı indirmek için TikTok profil linki, video linki veya kullanıcı adı girin."

    return False, "Geçersiz işlem modu."


def ig_toplayici_dogrula(ham_girdi):
    bilgi = girdi_siniflandir(ham_girdi)
    tur = bilgi["tur"]

    if tur == "empty":
        return False, "Lütfen takipçileri çekilecek bir Instagram kullanıcı adı veya profil linki girin!"
    if tur.startswith("yt_"):
        return False, "Bu bir YouTube linki! Takipçi toplamak için Instagram profil linki veya kullanıcı adı girin."
    if tur.startswith("tt_"):
        return False, "Bu bir TikTok linki! Takipçi toplamak için Instagram profil linki veya kullanıcı adı girin."
    if tur == "other_url":
        return False, "Geçersiz link! Yalnızca Instagram profil linki veya kullanıcı adı girebilirsiniz."
    if tur == "ig_media":
        return False, "Gönderi, Reels veya hikaye linki girdiniz! Takipçi çekmek için gönderi linki değil, profil linki (instagram.com/kullanici) veya kullanıcı adı girin."
    if tur in ("ig_home", "ig_system"):
        return False, "Geçersiz Instagram adresi! Lütfen bir kullanıcı profili linki veya kullanıcı adı girin."
    if tur in ("ig_profile", "username") and bilgi["kullanici"]:
        return True, bilgi["kullanici"]

    return False, "Geçersiz kullanıcı adı! Sadece harf, rakam, nokta (.) ve alt çizgi (_) içeren bir Instagram kullanıcı adı girin."


def genel_indirici_dogrula(ham_girdi):
    metin = ham_girdi.strip()
    if not metin:
        return False, "Lütfen bir indirme linki girin!"

    bilgi = girdi_siniflandir(metin)
    tur = bilgi["tur"]

    if tur.startswith("yt_"):
        return False, "Bu bir YouTube sayfası linki! Genel İndirici yalnızca doğrudan dosya linklerini indirir. YouTube için sol menüden '▶️ YouTube' sekmesini kullanın."
    if tur.startswith("ig_"):
        return False, "Bu bir Instagram sayfası linki! Genel İndirici yalnızca doğrudan dosya linklerini indirir. Instagram için sol menüden '📸 Instagram Medya' sekmesini kullanın."
    if tur.startswith("tt_"):
        return False, "Bu bir TikTok sayfası linki! Genel İndirici yalnızca doğrudan dosya linklerini indirir. TikTok için sol menüden '🎵 TikTok' sekmesini kullanın."

    if not re.match(r"^https?://", metin, re.IGNORECASE):
        return False, "Geçersiz link! Doğrudan dosya indirme linki 'http://' veya 'https://' ile başlamalıdır."

    parsed = urlparse(metin)
    if not parsed.netloc or "." not in parsed.netloc:
        return False, "Geçersiz web adresi! Lütfen tam ve doğru bir indirme linki girin."

    return True, metin
