# Go API'deki (backend/store.go) değerlerle aynı tutulmalı.
CATEGORIES = {
    "elektrik": "Elektrik",
    "bilgisayar": "Bilgisayar / Projeksiyon",
    "internet": "İnternet / Wi-Fi",
    "tesisat": "Su / Tesisat",
    "iklim": "Isıtma / Klima",
    "kapi": "Kapı / Mobilya",
    "temizlik": "Temizlik",
    "diger": "Diğer",
}
PRIORITIES = {"dusuk": "Düşük", "orta": "Orta", "acil": "Acil"}
STATUSES = {"yeni": "Yeni", "islemde": "İşlemde", "cozuldu": "Çözüldü"}
ROLES = {"student": "Öğrenci", "staff": "Teknik ekip", "supervisor": "Birim amiri", "admin": "Yönetici"}
STAFF_ROLES = ("staff", "supervisor", "admin")
MANAGER_ROLES = ("supervisor", "admin")  # işi başkasına atayabilir, resmî formda açık isim görür

# İş Talep Formu (AGÜ.502.08.FRM.02) seçenekleri — Go API'deki (backend/model.go) değerlerle aynı.
NATURES = {"ariza": "Arıza", "imalat": "İmalat", "montaj": "Montaj", "onleyici": "Önleyici bakım"}
WORK_TYPES = {"ariza": "Arıza", "montaj": "Montaj", "bakim": "Bakım-onarım", "olcme": "Ölçme-raporlama", "tasarim": "Tasarım"}
MAINT_KINDS = {"periyodik": "Periyodik bakım", "duzeltici": "Düzeltici faaliyet", "iyilestirici": "İyileştirici faaliyet"}
# Malzeme birimi önerileri (serbest metin de yazılabilir).
MATERIAL_UNITS = ["adet", "metre", "kg", "litre", "paket", "takım", "rulo", "kutu"]
MAX_MATERIALS = 30

FORM_CODE = "AGÜ.502.08.FRM.02"
FORM_META = {"Yayın Tarihi": "1.01.2020", "Revizyon Tarihi": "7.01.2025", "Revizyon No": "1", "Sayfa No": "1"}

# Kampüs binaları — okulun güncel listesine göre düzenle.
BUILDINGS = [
    "Ambar",
    "Çelik Bina",
    "Fabrika Binası",
    "Kütüphane",
    "Yemekhane",
    "Yurtlar",
    "Spor Salonu",
    "Açık alan / Kampüs",
    "Diğer",
]
