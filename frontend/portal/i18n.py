"""Türkçe / İngilizce arayüz metinleri.

Kaynak dil Türkçe. Şablonlarda {% t "Türkçe metin" %} kullanılır; İngilizce seçiliyse
EN sözlüğündeki karşılığı gösterilir. Yeni bir metin eklerken EN'e de ekle
(frontend/check_i18n.py eksikleri listeler).
"""
from django.utils import translation

LANGS = ("tr", "en")
COOKIE = "lang"


def get_lang(request):
    lang = request.COOKIES.get(COOKIE)
    if lang in LANGS:
        return lang
    accept = request.META.get("HTTP_ACCEPT_LANGUAGE", "").lower()
    if accept.startswith("en"):
        return "en"
    return "tr"


def tr(lang, text, **kw):
    s = EN.get(text, text) if lang == "en" else text
    return s.format(**kw) if kw else s


class LanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.LANG = get_lang(request)
        translation.activate(request.LANG)  # tarih ve "timesince" biçimleri için
        response = self.get_response(request)
        response["Content-Language"] = request.LANG
        return response


# ---- API'den gelen hata mesajları (Go tarafı Türkçe döner) ----
API_ERRORS_EN = {
    "geçerli bir e-posta adresi gir": "Enter a valid email address",
    "sadece @agu.edu.tr uzantılı okul e-postasıyla kayıt olunabilir": "You can only sign up with an @agu.edu.tr school email",
    "bu e-posta ile zaten bir hesap var": "An account with this email already exists",
    "ad soyad gerekli (en fazla 80 karakter)": "Full name is required (max 80 characters)",
    "şifre en az 8 karakter olmalı": "Password must be at least 8 characters",
    "e-posta veya şifre hatalı": "Incorrect email or password",
    "çok fazla hatalı deneme, 15 dakika sonra tekrar dene": "Too many failed attempts. Try again in 15 minutes",
    "geçersiz oturum": "Your session is invalid. Please sign in again",
    "oturumun süresi doldu, tekrar giriş yap": "Your session expired. Please sign in again",
    "hesap bulunamadı": "Account not found",
    "bu işlem sadece teknik ekip içindir": "Only the maintenance team can do this",
    "bu işlem sadece yöneticiler içindir": "Only administrators can do this",
    "arıza bulunamadı": "Issue not found",
    "kullanıcı bulunamadı": "User not found",
    "geçersiz durum": "Invalid status",
    "geçersiz atama": "Invalid assignment",
    "geçersiz rol": "Invalid role",
    "not en fazla 500 karakter olabilir": "Notes can be at most 500 characters",
    "durum, not veya atama gerekli": "Choose a status, add a note or change the assignee",
    "kendi yönetici yetkini kaldıramazsın": "You can't remove your own administrator role",
    "istek gövdesi okunamadı": "The request couldn't be read",
    "arıza kaydedilemedi": "The issue couldn't be saved",
    "hesap oluşturulamadı": "The account couldn't be created",
    "güncellenemedi": "The update couldn't be saved",
    "eksik veya hatalı alan": "Missing or invalid fields",
    "beklenmeyen bir hata oluştu": "Something unexpected went wrong",
    "bir arızaya en fazla 3 fotoğraf eklenebilir": "You can add at most 3 photos to an issue",
    "bu adrese çok fazla kod istendi, bir saat sonra tekrar dene": "Too many codes were requested for this address. Try again in an hour",
    "doğrulama kaydedilemedi": "The verification couldn't be saved",
    "fotoğraf bulunamadı": "Photo not found",
    "fotoğraf kaydedilemedi": "The photo couldn't be saved",
    "fotoğraf okunamadı": "The photo couldn't be read",
    "fotoğraf çok büyük (en fazla 8 MB)": "The photo is too large (max 8 MB)",
    "sadece JPEG veya PNG fotoğraf yüklenebilir": "Only JPEG or PNG photos can be uploaded",
    "istatistikler alınamadı": "Statistics couldn't be loaded",
    "kullanıcılar alınamadı": "Users couldn't be loaded",
    "arızalar alınamadı": "Issues couldn't be loaded",
    "rapor hazırlanamadı": "The report couldn't be prepared",
    "kod gönderilemedi, biraz sonra tekrar dene": "The code couldn't be sent. Try again in a moment",
    "kod hatalı veya süresi dolmuş": "The code is wrong or has expired",
    "kısa sürede çok fazla bildirim gönderdin, biraz sonra tekrar dene": "You've sent many reports in a short time. Try again in a moment",
    "oturumun kapandı, tekrar giriş yap": "You were signed out. Please sign in again",
    "yeni kod istemeden önce biraz bekle": "Wait a moment before requesting a new code",
    "çok fazla fotoğraf yükledin, biraz sonra tekrar dene": "You've uploaded many photos. Try again in a moment",
    "çok fazla giriş denemesi, biraz sonra tekrar dene": "Too many sign-in attempts. Try again in a moment",
    "çok fazla hatalı deneme, yeni bir kod iste": "Too many wrong attempts. Request a new code",
    "çok fazla istek, biraz sonra tekrar dene": "Too many requests. Try again in a moment",
    "çok fazla kayıt denemesi, biraz sonra tekrar dene": "Too many sign-up attempts. Try again in a moment",
    "çok fazla kod istedin, bir saat sonra tekrar dene": "You've requested too many codes. Try again in an hour",
    "önce e-posta adresini doğrulaman gerekiyor": "Verify your email address first",
    "şifre işlenemedi": "The password couldn't be processed",
    "şifre kaydedilemedi": "The password couldn't be saved",
    "şifre sıfırlama şu an kullanılamıyor, teknik destekle iletişime geç": "Password reset isn't available right now. Contact support",
}
FIELDS_EN = {
    "arıza türü": "issue type", "aciliyet": "urgency", "bina": "building", "kat / oda": "floor / room",
    "kısa başlık": "short title", "açıklama": "description",
}


def translate_api_error(lang, msg):
    if lang != "en":
        return msg
    if ":" in msg:
        head, rest = msg.split(":", 1)
        if head.strip() in API_ERRORS_EN:
            fields = ", ".join(FIELDS_EN.get(f.strip(), f.strip()) for f in rest.split(","))
            return f"{API_ERRORS_EN[head.strip()]}: {fields}"
    return API_ERRORS_EN.get(msg, msg)


# ---- Arayüz metinleri ----
EN = {
    # genel
    "AGÜ Teknik Destek": "AGÜ Facilities Support",
    "Ekip": "Team",
    "Ana menü": "Main menu",
    "Arıza bildir": "Report an issue",
    "Bildirimlerim": "My reports",
    "Teknik ekip paneli": "Team dashboard",
    "Panel": "Dashboard",
    "Bana atananlar": "Assigned to me",
    "Raporlar": "Reports",
    "Kullanıcılar": "Users",
    "Çıkış yap": "Sign out",
    "Dil": "Language",
    "Abdullah Gül Üniversitesi": "Abdullah Gül University",
    "Acil durumlarda kampüs güvenliğini arayın.": "In an emergency, call campus security.",
    "Sunucuya ulaşılamıyor. Biraz sonra tekrar dene.": "Can't reach the server. Try again in a moment.",
    "Devam etmek için giriş yap.": "Sign in to continue.",
    "Oturumun kapandı, tekrar giriş yap.": "You were signed out. Please sign in again.",
    "Bir hata oluştu.": "Something went wrong.",
    "Listeye dön": "Back to list",
    "{x} önce": "{x} ago",
    "Sen": "You",
    "Kaydet": "Save",

    # roller, durumlar, aciliyet
    "Öğrenci": "Student",
    "Teknik ekip": "Maintenance team",
    "Yönetici": "Administrator",
    "Yeni": "New",
    "İşlemde": "In progress",
    "Çözüldü": "Resolved",
    "Düşük": "Low",
    "Orta": "Medium",
    "Acil": "Urgent",

    # giriş / kayıt
    "Giriş": "Sign in",
    "Kayıt ol": "Sign up",
    "Kampüsteki arızalar, tek tıkla teknik ekipte.": "Campus issues, straight to the maintenance team.",
    "Bozuk projeksiyon, kopan Wi‑Fi, damlayan musluk. Gördüğün sorunu bildir, çözülene kadar adım adım takip et.":
        "A broken projector, dropping Wi‑Fi, a leaking tap. Report what you see and follow it until it's fixed.",
    "Saniyeler içinde bildir": "Report in seconds",
    "Arıza türünü, yerini ve aciliyetini seç, gönder.": "Pick the type, place and urgency, then send.",
    "Ekip anında görür": "The team sees it instantly",
    "Bildirimin teknik ekibin paneline canlı olarak düşer.": "Your report appears live on the team's dashboard.",
    "Durumu takip et": "Track the status",
    "Yeni, işlemde, çözüldü. Ekibin notlarını da gör.": "New, in progress, resolved. See the team's notes too.",
    "Tekrar hoş geldin": "Welcome back",
    "Okul e-postanla giriş yap.": "Sign in with your school email.",
    "Okul e-postası": "School email",
    "Şifre": "Password",
    "Giriş yap": "Sign in",
    "Hesabın yok mu?": "Don't have an account?",
    "Okul e-postanla kayıt ol": "Sign up with your school email",
    "Teknik ekipten misin?": "On the maintenance team?",
    "Ekip girişi": "Team sign-in",
    "Hesap oluştur": "Create an account",
    "Sadece @agu.edu.tr uzantılı okul e-postasıyla kayıt olunabilir.": "Only @agu.edu.tr school emails can sign up.",
    "Ad soyad": "Full name",
    "En az 8 karakter": "At least 8 characters",
    "Şifre tekrar": "Repeat password",
    "Zaten hesabın var mı?": "Already have an account?",
    "Şifreler aynı değil.": "The passwords don't match.",
    "Hoş geldin, {name}! Hesabın oluşturuldu.": "Welcome, {name}! Your account is ready.",
    "Çıkış yaptın.": "You signed out.",

    # ekip girişi
    "Teknik Ekip Girişi": "Maintenance Team Sign-in",
    "Teknik ekip": "Maintenance team",
    "Arızaları tek panelden yönet.": "Manage every issue from one dashboard.",
    "Öğrencilerin bildirdiği arızalar anında burada. Üzerine al, durumunu güncelle, raporları izle.":
        "Student reports land here instantly. Take them on, update their status, follow the reports.",
    "Canlı panel": "Live dashboard",
    "Yeni arızalar sayfa yenilenmeden gelir, acil olanlar en üstte.": "New issues arrive without refreshing, urgent ones on top.",
    "Üzerine al": "Take it",
    "Arızayı üstlen, kimde olduğu herkese görünsün.": "Claim an issue so everyone can see who has it.",
    "Bina ve türe göre dağılım, ortalama çözüm süresi.": "Breakdown by building and type, average time to resolve.",
    "Ekip hesabınla giriş yap.": "Sign in with your team account.",
    "Öğrenci misin?": "Are you a student?",
    "Öğrenci girişi": "Student sign-in",
    "Bu giriş sadece teknik ekip içindir. Öğrenciysen öğrenci girişini kullan.":
        "This sign-in is for the maintenance team only. Students should use the student sign-in.",

    # arıza bildir
    "Kampüste bir arıza mı gördün?": "Spotted an issue on campus?",
    "Formu doldur, bildirimin teknik ekibin paneline anında düşsün.": "Fill in the form and it goes straight to the maintenance team.",
    "Türü ve yeri seç": "Pick type and place",
    "Kısaca anlat": "Describe it briefly",
    "Durumunu takip et": "Track its status",
    "Arıza türü": "Issue type",
    "Bina": "Building",
    "Bina seç": "Choose a building",
    "Kat / oda": "Floor / room",
    "İsteğe bağlı": "Optional",
    "Örn. 2. kat, B-204": "e.g. 2nd floor, B-204",
    "Kısa başlık": "Short title",
    "Örn. Projeksiyon görüntü vermiyor": "e.g. Projector shows no image",
    "Açıklama": "Description",
    "Ne oldu, ne zamandır böyle?": "What happened, and since when?",
    "Cihaz açılıyor ama görüntü gelmiyor. Kabloyu değiştirdik, sonuç aynı.":
        "The device turns on but there's no picture. We swapped the cable; no change.",
    "Aciliyet": "Urgency",
    "Bekleyebilir": "Can wait",
    "Bugün": "Today",
    "Güvenlik riski": "Safety risk",
    "Teknik ekibe gönder": "Send to the team",
    "Yangın, su baskını veya elektrik kaçağında bildirimin yanında kampüs güvenliğini de ara.":
        "For fire, flooding or electrical hazards, also call campus security.",
    "Bildirimin teknik ekibe iletildi. Takip numaran: {code}": "Your report was sent to the team. Tracking number: {code}",

    # bildirimlerim
    "Gönderdiğin arızalar ve teknik ekibin güncel durumu.": "Issues you reported and their current status.",
    "Yeni bildirim": "New report",
    "Henüz bir bildirimin yok": "You haven't reported anything yet",
    "Bir arıza gördüğünde": "When you spot an issue,",
    "buradan bildir": "report it here",
    "; durumu bu sayfada görünür.": "; its status will show on this page.",

    # arıza detayı
    "Durumu güncelle": "Update status",
    "Öğrenci yaptığın değişikliği ve notunu kendi sayfasında görür.": "The student sees your change and note on their page.",
    "Öğrenciye not": "Note to student",
    "Örn. Teknisyen yolda, 30 dakika içinde orada.": "e.g. A technician is on the way, there in 30 minutes.",
    "Geçmiş": "History",
    "Konum": "Location",
    "Bildirilme": "Reported",
    "Son güncelleme": "Last update",
    "Bildiren": "Reported by",
    "Sorumlu": "Assignee",
    "Atanmadı": "Unassigned",
    "Arıza bildirildi": "Issue reported",
    "Arızayı üzerine aldı": "Took the issue",
    "Arızayı bıraktı": "Released the issue",
    "Bu arıza bulunamadı": "Issue not found",
    "Silinmiş olabilir ya da görüntüleme yetkin yok.": "It may have been removed, or you don't have access.",
    "Bildirimlerime dön": "Back to my reports",
    "{code} güncellendi: {status}.": "{code} updated: {status}.",
    "{code} güncellendi.": "{code} updated.",

    # panel
    "Gelen arızalar": "Incoming issues",
    "Acil olanlar en üstte. Yeni bildirimler sayfa yenilenmeden buraya düşer.": "Urgent issues on top. New reports appear here without refreshing.",
    "Bağlanıyor…": "Connecting…",
    "Canlı": "Live",
    "Yeniden bağlanıyor…": "Reconnecting…",
    "Canlı güncelleme desteklenmiyor": "Live updates not supported",
    "Yeni arıza": "New issue",
    "ACİL": "URGENT",
    "Tümü": "All",
    "Atanmamış": "Unassigned",
    "Açık olanlar": "Open",
    "Hepsi": "All statuses",
    "Tüm türler": "All types",
    "Duruma göre": "By status",
    "Türe göre": "By type",
    "Ara": "Search",
    "Bina, oda veya takip no ara": "Search building, room or tracking no.",
    "Açık acil": "Open urgent",
    "Bu filtrede bildirim yok": "No issues match this filter",
    "Yeni bir arıza bildirildiğinde burada anında görünür.": "New reports will appear here instantly.",
    "Öğrenciye not yaz": "Write a note to the student",
    "Not": "Note",
    "Not ekle": "Add note",
    "Sende": "Yours",
    "{name} üzerinde": "With {name}",
    "Bırak": "Release",
    "Devral": "Take over",

    # raporlar
    "Son {n} gün": "Last {n} days",
    "Toplam arıza": "Total issues",
    "Açık arıza": "Open issues",
    "Ortalama çözüm süresi": "Average time to resolve",
    "48 saatten uzun açık": "Open longer than 48h",
    "Henüz çözülen yok": "Nothing resolved yet",
    "{n} sa": "{n} h",
    "{n} gün": "{n} days",
    "1 saatten az": "Under 1 hour",
    "Günlük arızalar": "Daily issues",
    "Bildirilen": "Reported",
    "Çözülen": "Resolved",
    "Türe göre dağılım": "By type",
    "Binaya göre dağılım": "By building",
    "Ekip performansı": "Team performance",
    "Kişi": "Person",
    "Açık": "Open",
    "Henüz veri yok": "No data yet",
    "Arızalar bildirildikçe burada grafikler oluşacak.": "Charts will appear here as issues are reported.",
    "Bina ve türe göre dağılım, çözüm süreleri ve ekibin iş yükü.": "Breakdown by building and type, resolution times and team workload.",

    # kullanıcılar
    "Kullanıcılar ve roller": "Users and roles",
    "Teknik ekip üyelerine “Teknik ekip” rolünü ver; panele erişip arıza durumlarını güncelleyebilirler.":
        "Give maintenance staff the “Maintenance team” role so they can use the dashboard and update issues.",
    "E-posta": "Email",
    "Kayıt": "Joined",
    "Rol": "Role",
    "Değiştir": "Change",
    "{name} artık {role}.": "{name} is now {role}.",
    "Bu sayfa sadece teknik ekip içindir.": "This page is for the maintenance team only.",
    "Bu sayfa sadece yöneticiler içindir.": "This page is for administrators only.",
}

EN.update({
    # e-posta doğrulama
    "E-postanı doğrula": "Verify your email",
    "{email} adresine 6 haneli bir kod gönderdik. Kodu aşağıya yaz.": "We sent a 6-digit code to {email}. Enter it below.",
    "Doğrulama kodu": "Verification code",
    "Doğrula": "Verify",
    "Kod gelmedi mi?": "Didn't get the code?",
    "Yeni kod gönder": "Send a new code",
    "Gereksiz (spam) klasörünü de kontrol et. Kod 15 dakika geçerli.": "Check your spam folder too. The code is valid for 15 minutes.",
    "E-postan doğrulandı. Artık arıza bildirebilirsin.": "Your email is verified. You can now report issues.",
    "Yeni kod gönderildi.": "A new code was sent.",
    "Kod şu an gönderilemedi. Biraz sonra “Yeni kod gönder”e bas.": "We couldn't send the code right now. Tap “Send a new code” in a moment.",
    "Arıza bildirmeden önce e-posta adresini doğrulaman gerekiyor.": "Verify your email address before reporting an issue.",
    "Farklı bir hesapla giriş yap": "Sign in with a different account",

    # şifre sıfırlama
    "Şifremi unuttum": "Forgot password",
    "Şifreni sıfırla": "Reset your password",
    "Okul e-postanı yaz, sana bir sıfırlama kodu gönderelim.": "Enter your school email and we'll send you a reset code.",
    "Kod gönder": "Send code",
    "Bu adrese kayıtlı bir hesap varsa sıfırlama kodu gönderildi.": "If an account exists for this address, a reset code has been sent.",
    "Yeni şifre belirle": "Set a new password",
    "E-postana gelen kodu ve yeni şifreni yaz.": "Enter the code from your email and your new password.",
    "Sıfırlama kodu": "Reset code",
    "Yeni şifre": "New password",
    "Şifreyi değiştir": "Change password",
    "Şifren değiştirildi. Diğer cihazlardaki oturumların kapatıldı.": "Your password was changed. You were signed out on other devices.",
    "Girişe dön": "Back to sign in",

    # fotoğraf
    "Fotoğraf": "Photos",
    "En fazla 3 fotoğraf, JPEG veya PNG": "Up to 3 photos, JPEG or PNG",
    "Fotoğraf ekle": "Add photos",
    "Fotoğraflar": "Photos",
    "Fotoğraf yükle": "Upload photo",
    "Bu arızaya fotoğraf eklenmemiş.": "No photos were added to this issue.",
    "Daha fazla göster": "Show more",
    "Sistem uyanıyor": "Waking up the system",
    "Sistem uyanıyor. 30-60 saniye bekleyip tekrar dene.": "The system is waking up. Wait 30-60 seconds and try again.",
    "Sunucu bir süre kullanılmadığı için uykuya geçmişti. Sayfa birkaç saniye içinde kendiliğinden yenilenecek.":
        "The server went to sleep after a period of inactivity. This page will refresh by itself in a few seconds.",
    "{n} fotoğraf yüklenemedi: {reason}": "{n} photo(s) couldn't be uploaded: {reason}",
    "Fotoğraf eklendi.": "Photo added.",
    "Fotoğraf seç": "Choose a photo",
    "Arızanın fotoğrafı": "Photo of the issue",
    "En fazla 3 fotoğraf seçebilirsin.": "You can choose up to 3 photos.",
    "Fotoğraf çok büyük (en fazla 8 MB).": "The photo is too large (max 8 MB).",
    "Sadece JPEG veya PNG fotoğraf yüklenebilir.": "Only JPEG or PNG photos can be uploaded.",

    # genel istatistik
    "Bugüne kadar": "So far",
    "arıza çözüldü": "issues resolved",
    "ortalama çözüm": "average resolution",
    "şu an açık": "open right now",
})

CATEGORIES_EN = {
    "elektrik": "Electrical", "bilgisayar": "Computer / Projector", "internet": "Internet / Wi‑Fi",
    "tesisat": "Plumbing", "iklim": "Heating / AC", "kapi": "Doors / Furniture", "temizlik": "Cleaning", "diger": "Other",
}
BUILDINGS_EN = {"Açık alan / Kampüs": "Outdoors / Campus", "Diğer": "Other", "Yemekhane": "Dining Hall",
                "Kütüphane": "Library", "Yurtlar": "Dormitories", "Spor Salonu": "Sports Hall"}

# ---- İş Talep Formu, tutanak, atama, ekip ----
EN.update({
    "Ad veya e-posta ara": "Search by name or email",
    "Anlaşılır ve somut tanımla": "Be clear and specific",
    "Ata": "Assign",
    "Atamayı kaldır": "Remove assignment",
    "Aynı yerde son 90 günde {n} benzer arıza: {codes}": "{n} similar issues at this location in the last 90 days: {codes}",
    "Aynı yerde ve aynı türde son 90 günde açılan diğer arızalar:": "Other issues of the same type at this location in the last 90 days:",
    "Bakım-onarım türü": "Maintenance type",
    "Birim": "Unit",
    "Birimin / unvanın": "Your department / title",
    "Birimini veya unvanını yaz (örn. Bilgisayar Müh. öğrencisi).": "Enter your department or title (e.g. Computer Engineering student).",
    "Bu dönemde doldurulmuş tutanak yok.": "No work records were filed in this period.",
    "Bu dönemde malzeme kullanılmamış.": "No materials were used in this period.",
    "Bu dönemdeki tutanaklar": "Work records in this period",
    "Bu yerde son 90 günde {n} benzer arıza var.": "There were {n} similar issues here in the last 90 days.",
    "Bu yerde tekrarlayan arıza olabilir": "This may be a recurring issue",
    "Diğer kullanıcılar": "Other users",
    "Düzenle": "Edit",
    "Ekibe eklemek istediğin kişiyi bul ve rolünü “Teknik ekip” veya “Birim amiri” yap.": "Find the person you want to add to the team and set their role to “Maintenance team” or “Unit supervisor”.",
    "Ekip ve kullanıcılar": "Team and users",
    "En çok kullanılan malzeme": "Most used materials",
    "Evet": "Yes",
    "Evet ise açıklama": "If yes, explain",
    "Hayır": "No",
    "Henüz kimseye atanmadı": "Not assigned to anyone yet",
    "Kronik / tekrarlayan": "Chronic / recurring",
    "Kronik / tekrarlayan iş": "Chronic / recurring",
    "Kronik veya tekrarlayan iş mi?": "Is this a chronic or recurring job?",
    "Kullanıcı bulunamadı.": "No users found.",
    "Kullanılan malzeme": "Materials used",
    "Malzeme adı": "Material",
    "Malzeme kullanılmadıysa boş bırak": "Leave empty if no materials were used",
    "Mesai dışı": "After hours",
    "Mesai dışı yapıldı": "Done after hours",
    "Miktar": "Quantity",
    "Ort. çözüm": "Avg. resolution",
    "Personel bazında iş yükü": "Workload by staff member",
    "Personel seç": "Choose a staff member",
    "Personele ata": "Assign to staff",
    "Personele ata…": "Assign to…",
    "Personele not": "Note for the staff member",
    "Resmî iş talep formunda “talep eden kişi/birim” olarak yazılır": "Shown as “requesting person/unit” on the official work request form",
    "Sana yeni iş atandı": "A new job was assigned to you",
    "Satır ekle": "Add row",
    "Sorumlu personel": "Assigned staff",
    "Talep eden kişi / birim": "Requested by / unit",
    "Talep tarihi": "Request date",
    "Teknik personele unvan ve uzmanlık alanı ver: atama yaparken uzman olanlar önce çıkar. Birim amiri işleri personele atayabilir ve resmî formda talep edenin açık adını görür.":
        "Give maintenance staff a title and areas of expertise: experts are listed first when assigning. Unit supervisors can assign jobs to staff and see the requester's full name on the official form.",
    "Toplam": "Total",
    "Tutanak": "Records",
    "Tutanakla": "With record",
    "Tutanaklı": "Record filed",
    "Tutanağı doldur ve kapat": "File record and close",
    "Tutanağı düzenle": "Edit work record",
    "Tutanağı güncelle": "Update record",
    "Tutanağı kaydet ve işi kapat": "Save record and close the job",
    "Unvan": "Title",
    "Uzmanlık alanları": "Areas of expertise",
    "Yapılan iş": "Work done",
    "Yapılan işi ve kullanılan malzemeyi yaz. Kaydedince arıza “Çözüldü” olarak kapanır ve resmî forma işlenir.":
        "Describe the work done and the materials used. When you save, the issue is closed as “Resolved” and added to the official form.",
    "Yapılan işin niteliği": "Type of work done",
    "adet": "pcs",
    "{code} işi {name} adlı personele atandı.": "{code} was assigned to {name}.",
    "{name} adlı personele atadı": "Assigned to {name}",
    "{name} kaydedildi: {role}.": "{name} saved: {role}.",
    "{name} tarafından dolduruldu": "Filed by {name}",
    "{n} açık iş": "{n} open",
    "Örn. Arızalı 16A sigorta ve priz değiştirildi, hat test edildi, enerji verildi.": "E.g. Replaced the faulty 16A fuse and socket, tested the line, power restored.",
    "Örn. Aynı prizde bu ay üçüncü arıza; hat yenilenmeli.": "E.g. Third failure on this socket this month; the line should be replaced.",
    "Örn. Bilgisayar Mühendisliği öğrencisi": "E.g. Computer Engineering student",
    "Örn. Elektrik teknisyeni": "E.g. Electrical technician",
    "Örn. NYM kablo 3x2,5": "E.g. NYM cable 3x2.5",
    "Örn. Sorun giderildi, tekrar olursa yeni bildirim aç.": "E.g. Fixed. If it happens again, please open a new report.",
    "Örn. Yedek parça depoda, öğleden önce bak.": "E.g. Spare part is in the store room, please check before noon.",
    "Üzerindeki açık iş": "Open jobs",
    "İlk {n} kişi gösteriliyor; aramayı daralt.": "Showing the first {n} people; narrow your search.",
    "İş Talep Formu": "Work Request Form",
    "İş Talep Formu (PDF)": "Work Request Form (PDF)",
    "İş bitti mi?": "Is the job done?",
    "İş sayısı": "Jobs",
    "İş talebinin tanımı": "Description of the request",
    "İş talep niteliği": "Type of request",
    "İş talep no": "Request no.",
    "İş yapım tarihi": "Work date",
    "İş yapım tarihi ve saati": "Work date and time",
    "İş yapım tutanağı": "Work completion record",
    "İş yapım tutanağı dolduruldu": "Work completion record filed",
    "İş yapım tutanağı kaydedildi, {code} kapatıldı.": "Work record saved, {code} closed.",
    "İş yapım tutanağını doldur: yapılan işi ve kullanılan malzemeyi yaz. Kaydedince arıza çözüldü olarak kapanır.":
        "File the work completion record: describe the work and the materials used. Saving closes the issue as resolved.",
    "İşi ekipten birine ata. Uzman olanlar ve en az işi olanlar üstte.": "Assign the job to a team member. Experts and those with the fewest jobs are listed first.",
    "İşi kapatmak için önce iş yapım tutanağını doldur.": "File the work completion record to close this job.",
    "İşi yapan personel": "Performed by",
    "İşi üzerine alabilir veya bırakabilirsin.": "You can take this job or release it.",
    "İşin yapılacağı yer": "Location",
    "şu an sorumlu": "currently assigned",
    "★ bu arıza türünde uzman. Atanan kişiye panelinde anında bildirim gider.": "★ expert in this issue type. The assignee is notified on their panel right away.",
    # seçenek adları
    "Birim amiri": "Unit supervisor",
    "Arıza": "Fault", "İmalat": "Fabrication", "Montaj": "Installation", "Önleyici bakım": "Preventive maintenance",
    "Bakım-onarım": "Maintenance & repair", "Ölçme-raporlama": "Measurement & reporting", "Tasarım": "Design",
    "Periyodik bakım": "Periodic maintenance", "Düzeltici faaliyet": "Corrective action", "İyileştirici faaliyet": "Improvement",
})

API_ERRORS_EN.update({
    "arızayı kapatmadan önce iş yapım tutanağını doldur": "File the work completion record before closing the issue",
    "işi başkasına sadece birim amiri veya yönetici atayabilir": "Only a unit supervisor or administrator can assign jobs to others",
    "iş sadece teknik ekipten birine atanabilir": "Jobs can only be assigned to a maintenance team member",
    "ekip listesi alınamadı": "Could not load the team list",
    "unvan en fazla 80 karakter olabilir": "Title can be at most 80 characters",
    "geçersiz uzmanlık alanı": "Invalid area of expertise",
    "kaydedilemedi": "Could not save",
})
FIELDS_EN.update({
    "iş talep niteliği": "type of request", "birim / unvan": "department / title", "iş yapım tarihi": "work date",
    "yapılan işin niteliği": "type of work", "bakım türü": "maintenance type", "kronik iş açıklaması": "recurring job explanation",
    "yapılan iş": "work done", "malzeme listesi (en fazla 30 satır)": "materials (max 30 rows)", "malzeme satırı": "material row",
})

EN.update({
    "Bölümün / birimin": "Your department / unit",
    "Örn. Bilgisayar Mühendisliği": "E.g. Computer Engineering",
    "Formun talep bölümüne yazılır": "Written to the request section of the form",
    "İş yapım tutanağı kaydedildi, {code} kapatıldı. Resmî iş talep formu hazır.": "Work record saved, {code} closed. The official work request form is ready.",
    "Resmî iş talep formu hazır": "Official work request form is ready",
    "AGÜ.502.08.FRM.02 formu talep, iş yapım tutanağı ve malzeme bilgileriyle doldu. Yazdırıp birim amirine imzalatabilir veya Yapı İşleri'ne gönderebilirsin.":
        "Form AGÜ.502.08.FRM.02 is filled in with the request, work record and materials. Print it for the unit supervisor's signature or send it to Construction & Technical Works.",
    "PDF indir": "Download PDF",
    "Görüntüle": "View",
    "Form (PDF)": "Form (PDF)",
})

# ---- Geçici şifre / şifre değiştir ----
EN.update({
    "Geçici şifreyle giriş yaptın. Devam etmek için kendi yeni şifreni belirle.": "You signed in with a temporary password. Choose your own new password to continue.",
    "Bu adrese kayıtlı bir hesap varsa geçici şifren e-postayla gönderildi. Gelen şifreyle giriş yap; ardından kendi yeni şifreni belirleyeceksin.":
        "If an account exists for this address, a temporary password has been emailed. Sign in with it, then choose your own new password.",
    "Şifre belirleme süren doldu. Yeni bir geçici şifre iste.": "Your time to set a new password ran out. Request a new temporary password.",
    "Okul e-postanı yaz, sana tek kullanımlık geçici bir şifre gönderelim. O şifreyle girip kendi yeni şifreni belirleyeceksin.":
        "Enter your school email and we'll send you a one-time temporary password. Sign in with it and choose your own new password.",
    "Geçici şifre gönder": "Send temporary password",
    "Şifre değiştir": "Change password",
    "Yeni şifreni belirle": "Choose your new password",
    "Geçici şifre tek kullanımlıktı. Hesabını kullanmaya devam etmek için kendi şifreni belirle.": "The temporary password was single-use. Choose your own password to keep using your account.",
    "Mevcut şifreni ve yeni şifreni yaz. Diğer cihazlardaki oturumların kapatılır.": "Enter your current and new password. You'll be signed out on other devices.",
    "Mevcut şifre": "Current password",
    "Yeni şifre (tekrar)": "New password (again)",
    "Şifreyi kaydet": "Save password",
    "Vazgeç": "Cancel",
})
API_ERRORS_EN.update({
    "mevcut şifre hatalı": "Current password is incorrect",
    "bu adrese çok fazla istek yapıldı, bir saat sonra tekrar dene": "Too many requests for this address, try again in an hour",
})

# ---- Güvenlik ----
EN.update({
    "En az 8 karakter, harf ve rakam": "At least 8 characters, letters and numbers",
})
API_ERRORS_EN.update({
    "şifre en az bir harf ve bir rakam içermeli": "Password must contain at least one letter and one number",
    "bu şifre çok yaygın ve kolay tahmin edilir, başka bir şifre seç": "This password is too common and easy to guess, choose another one",
    "şifre adını veya e-posta adresini içermemeli": "Password must not contain your name or email address",
    "oturumun süresi doldu, sayfayı yenile": "Your session expired, refresh the page",
})

# Kurumsal künye, KVKK, çerezler, erişilebilirlik
EN.update({
    "Kişisel verilerimin işlenmesine ilişkin": "I have read the",
    "'ni okudum.": " on the processing of my personal data.",
    "AGÜ KVKK Aydınlatma Metni": "AGÜ Personal Data Privacy Notice (KVKK)",
    "AGÜ KVKK Politikası ve Aydınlatma Metni": "AGÜ Personal Data Protection Policy and Privacy Notice",
    "KVKK Politikası ve Aydınlatma Metni": "Personal Data Protection (KVKK) Policy and Notice",
    "Devam etmek için KVKK Aydınlatma Metni'ni okuduğunu onaylamalısın.": "To continue, confirm that you have read the KVKK privacy notice.",
    "Ad soyad, e-posta ve bildirdiğin arızalar yalnızca arızaların çözülmesi ve takibi için kullanılır.": "Your name, email and the issues you report are used only to resolve and track those issues.",
    "1 yıl": "1 year",
    "7 gün veya çıkış yapana kadar": "7 days or until you sign out",
    "AGÜ ana sayfa": "AGÜ home page",
    "Abdullah Gül Üniversitesi kampüs arıza bildirimi ve iş talep sistemi.": "Abdullah Gül University campus fault reporting and work request system.",
    "Kampüs arıza bildirimi ve iş talep sistemi": "Campus fault reporting and work request system",
    "Amaç": "Purpose",
    "Ana sayfa": "Home",
    "Anladım": "Got it",
    "Arıza bildirimi": "Fault reporting",
    "Ayrıntılar": "Details",
    "Bağlantılar": "Links",
    "Bildirimler: arıza türü, yer, açıklama, eklenen fotoğraflar ve işin geçmişi (kim, ne zaman, hangi durumu verdi).": "Reports: issue type, location, description, attached photos and the job history (who set which status, and when).",
    "Bu bilgiler yalnızca kampüsteki arızaların çözülmesi, takibi ve hizmetin iyileştirilmesi için kullanılır; üçüncü kişilerle paylaşılmaz. Diğer öğrenciler senin adını göremez.": "This information is used only to resolve and track campus issues and to improve the service; it is not shared with third parties. Other students cannot see your name.",
    "Bu site yalnızca oturum, güvenlik ve dil tercihi için zorunlu çerezler kullanır; reklam veya izleme çerezi yoktur.": "This site uses only essential cookies for sign-in, security and language preference; there are no advertising or tracking cookies.",
    "Bu site yalnızca çalışması için zorunlu olan çerezleri kullanır. Reklam, pazarlama veya üçüncü taraf izleme çerezi kullanılmaz; bu yüzden ayrıca onay istenmez.": "This site uses only cookies that are essential for it to work. No advertising, marketing or third-party tracking cookies are used, so no separate consent is requested.",
    "Bu sitede çerezler ve veriler": "Cookies and data on this site",
    "Çerezler ve veriler": "Cookies and data",
    "Formların başka sitelerden gönderilmesini engeller.": "Prevents forms from being submitted by other websites.",
    "Giriş yaptığını hatırlar. İmzalıdır, tarayıcıdaki betikler okuyamaz.": "Remembers that you are signed in. It is signed and cannot be read by scripts in the browser.",
    "Gizlilik Politikası": "Privacy Policy",
    "Güvenlik: kötüye kullanımı önlemek için giriş denemeleri ve IP adresi kısa süreli olarak kayda alınır.": "Security: sign-in attempts and IP addresses are logged for a short time to prevent abuse.",
    "Hesap: ad soyad, okul e-postası ve şifrenin geri çevrilemez özeti (şifrenin kendisi saklanmaz).": "Account: name, school email and an irreversible hash of your password (the password itself is never stored).",
    "Kişisel verilerin işlenmesine ilişkin ayrıntılar ve hakların için:": "For details on how personal data is processed and your rights:",
    "Kullanılan çerezler": "Cookies used",
    "Kurum bilgisi": "Institution information",
    "Saklanan bilgiler": "Information stored",
    "Santral": "Switchboard",
    "Seçtiğin dili (TR/EN) hatırlar.": "Remembers your language choice (TR/EN).",
    "Sümer Kampüsü, 38080 Kocasinan / Kayseri": "Sümer Campus, 38080 Kocasinan / Kayseri, Türkiye",
    "Süre": "Duration",
    "Yapı İşleri ve Teknik Daire Başkanlığı": "Department of Construction and Technical Works",
    "Yasal": "Legal",
    "uniTech'in hangi çerezleri kullandığını ve hangi bilgileri sakladığını burada bulabilirsin.": "Here you can see which cookies uniTech uses and what information it keeps.",
    "yeni sekmede açılır": "opens in a new tab",
    "Çerez": "Cookie",
    "Çerez Politikası": "Cookie Policy",
    "Çerez bilgilendirme çubuğunu kapattığını hatırlamak için tarayıcının yerel depolamasına küçük bir işaret yazılır; sunucuya gönderilmez.": "To remember that you closed the cookie notice, a small flag is saved in your browser's local storage; it is never sent to the server.",
    "Çerez bilgilendirmesi": "Cookie notice",
    "İletişim": "Contact",
    "İçeriğe geç": "Skip to content",
})
