"""Resmî İş Talep Formu (AGÜ.502.08.FRM.02) PDF çıktısı.

Kâğıt formun düzeni birebir çizilir: üst bilgi, talep bölümü, iş yapım tutanağı, malzeme tablosu ve imza
alanları. Sitede verilen elektronik onaylar imza kutularına yazılır; birim amiri kutusu ıslak imza için boş kalır.
"""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.lib.colors import HexColor, black
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from .constants import FORM_CODE, FORM_META

FONT_DIR = Path(__file__).parent / "fonts"
LOGO = Path(settings.BASE_DIR) / "static" / "img" / "agu-amblem.png"
_fonts_ready = False


def _fonts():
    global _fonts_ready
    if _fonts_ready:
        return
    for name, file in (("F", "DejaVuSansCondensed.ttf"), ("FB", "DejaVuSansCondensed-Bold.ttf"),
                       ("FI", "DejaVuSansCondensed-Oblique.ttf"), ("FBI", "DejaVuSansCondensed-BoldOblique.ttf"),
                       ("Serif", "DejaVuSerif.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
    pdfmetrics.registerFontFamily("F", normal="F", bold="FB", italic="FI", boldItalic="FBI")
    _fonts_ready = True


PAGE_W, PAGE_H = A4
LEFT = 15 * mm
WIDTH = PAGE_W - 30 * mm
TOP = 12 * mm
LABEL_W = 40 * mm  # sol sütun (etiketler)
LINE = 0.6
GREY = HexColor("#555555")
FILL = HexColor("#1d4ed8")  # elektronik olarak doldurulan bilgiler mavi yazılır


def _local(dt):
    if not dt or isinstance(dt, str):
        return None
    return timezone.localtime(dt) if timezone.is_aware(dt) else dt


def _date(dt):
    d = _local(dt)
    return d.strftime("%d.%m.%Y") if d else ""


def _time(dt):
    d = _local(dt)
    return d.strftime("%H:%M") if d else ""


def _qty(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v or "")
    return f"{f:.3f}".rstrip("0").rstrip(".").replace(".", ",")


class Form:
    def __init__(self, c):
        self.c = c
        self.y = PAGE_H - TOP  # şu anki satırın üst kenarı (pt)

    # ---- çizim yardımcıları ----
    def box(self, x, w, h, top=None):
        top = self.y if top is None else top
        self.c.setLineWidth(LINE)
        self.c.rect(x, top - h, w, h)

    def text(self, x, top, h, s, font="F", size=7.2, color=black, align="left", w=None, pad=1.6 * mm):
        c = self.c
        c.setFont(font, size)
        c.setFillColor(color)
        base = top - h / 2 - size * 0.35
        if align == "center":
            c.drawCentredString(x + w / 2, base, s)
        elif align == "right":
            c.drawRightString(x + w - pad, base, s)
        else:
            c.drawString(x + pad, base, s)
        c.setFillColor(black)

    def para(self, x, top, w, h, html, size=7.6, color=FILL, font="F", align=TA_LEFT, leading=None, pad=1.6 * mm):
        """Kutuya sığana kadar yazıyı küçültür; yine sığmazsa kırpar."""
        for s in (size, size - 0.6, size - 1.2, size - 1.8, size - 2.4):
            st = ParagraphStyle("p", fontName=font, fontSize=s, leading=leading or s * 1.25, textColor=color, alignment=align)
            p = Paragraph(html, st)
            pw, ph = p.wrap(w - 2 * pad, h - 2 * pad)
            if ph <= h - 2 * pad:
                break
        self.c.saveState()
        path = self.c.beginPath()
        path.rect(x, top - h, w, h)
        self.c.clipPath(path, stroke=0, fill=0)
        p.drawOn(self.c, x + pad, top - pad - ph)
        self.c.restoreState()

    def checkbox(self, x, top, h, label, checked, size=6.8, gap=1.4 * mm):
        c = self.c
        s = 2.5 * mm
        bx, by = x + 1.6 * mm, top - h / 2 - s / 2
        c.setLineWidth(0.5)
        c.rect(bx, by, s, s)
        if checked:
            c.setStrokeColor(FILL)
            c.setLineWidth(1.1)
            c.line(bx + 0.5, by + 0.5, bx + s - 0.5, by + s - 0.5)
            c.line(bx + 0.5, by + s - 0.5, bx + s - 0.5, by + 0.5)
            c.setStrokeColor(black)
        if label:
            c.setFont("F", size)
            c.drawString(bx + s + gap, top - h / 2 - size * 0.35, label)

    def label_row(self, label, h=6 * mm, bold=False):
        self.box(LEFT, LABEL_W, h)
        self.text(LEFT, self.y, h, label, font="FB" if bold else "F", size=6.8)
        self.box(LEFT + LABEL_W, WIDTH - LABEL_W, h)

    def band(self, s, h=5.5 * mm, font="FB", size=7.2, align="left"):
        self.box(LEFT, WIDTH, h)
        self.text(LEFT, self.y, h, s, font=font, size=size, align=align, w=WIDTH)
        self.y -= h

    def band_html(self, html, h=4.6 * mm, size=6.3):
        self.box(LEFT, WIDTH, h)
        self.para(LEFT, self.y, WIDTH, h, html, size=size, color=black, align=TA_CENTER, pad=0.9 * mm)
        self.y -= h


def render_form(t):
    _fonts()
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setTitle(f"İş Talep Formu {t.get('code', '')}")
    c.setAuthor("Abdullah Gül Üniversitesi · uniTech")
    c.setSubject(FORM_CODE)
    f = Form(c)
    rep = t.get("report") or {}
    mats = rep.get("materials") or []
    extra = len(mats) > 8
    _draw(f, t, rep, mats[:7] if extra else mats, extra=extra)
    if len(mats) > 8:
        c.showPage()
        _materials_page(Form(c), t, mats)
    c.save()
    return buf.getvalue()


def _draw(f, t, rep, mats, extra):
    c = f.c
    # ---- üst bilgi ----
    h = 26 * mm
    logo_w, meta_w = 40 * mm, 66 * mm
    f.box(LEFT, logo_w, h)
    f.box(LEFT + logo_w, WIDTH - logo_w - meta_w, h)
    if LOGO.exists():
        c.drawImage(str(LOGO), LEFT + logo_w / 2 - 4.5 * mm, f.y - 13 * mm, width=9 * mm, height=9.4 * mm, mask="auto")
    c.setFont("Serif", 8.6)
    c.drawCentredString(LEFT + logo_w / 2, f.y - 17.2 * mm, "ABDULLAH GÜL")
    c.setFont("Serif", 6)
    c.drawCentredString(LEFT + logo_w / 2, f.y - 20.4 * mm, "Ü N İ V E R S İ T E S İ")
    f.text(LEFT + logo_w, f.y, h, "İŞ TALEP FORMU", font="FB", size=11, align="center", w=WIDTH - logo_w - meta_w)
    mx = LEFT + WIDTH - meta_w
    rows = [("Doküman Kodu", FORM_CODE)] + list(FORM_META.items())
    rh = h / len(rows)
    for i, (k, v) in enumerate(rows):
        top = f.y - i * rh
        f.box(mx, 24 * mm, rh, top)
        f.box(mx + 24 * mm, meta_w - 24 * mm, rh, top)
        f.text(mx, top, rh, k, size=6)
        f.text(mx + 24 * mm, top, rh, v, size=6)
    f.y -= h

    # ---- talep ----
    f.label_row("İŞ TALEP NO:", bold=True)
    f.text(LEFT + LABEL_W, f.y, 6 * mm, t.get("code", ""), font="FB", size=8, color=FILL)
    f.y -= 6 * mm
    f.band_html("<i>Bu bölüm <b>iş talep eden kişi/birim tarafından</b> doldurulacaktır.</i>")
    f.band("İŞ TALEBİ İLE İLGİLİ BİLGİLER")

    h = 6 * mm
    f.label_row("İŞ TALEP NİTELİĞİ")
    nature = t.get("nature") or "ariza"
    x = LEFT + LABEL_W
    for key, label, w in (("imalat", "İMALAT", 22), ("ariza", "ARIZA", 22), ("montaj", "MONTAJ", 22), ("onleyici", "ÖNLEYİCİ BAKIM", 34)):
        f.box(x, w * mm, h)
        f.checkbox(x, f.y, h, label, nature == key)
        x += w * mm
    f.y -= h

    created = t.get("created_at")
    saat_x = LEFT + WIDTH - 40 * mm
    f.label_row("İŞ TALEP TARİHİ")
    f.box(saat_x, 12 * mm, h)
    f.text(saat_x, f.y, h, "SAAT", size=6.6)
    f.text(LEFT + LABEL_W, f.y, h, _date(created), color=FILL, size=7.6)
    f.text(saat_x + 12 * mm, f.y, h, _time(created), color=FILL, size=7.6)
    f.y -= h

    f.label_row("İŞİN YAPILACAĞI YER/MAHAL")
    place = t.get("building", "")
    if t.get("room"):
        place += " · " + t["room"]
    f.text(LEFT + LABEL_W, f.y, h, place[:110], color=FILL, size=7.6)
    f.y -= h

    f.box(LEFT, WIDTH, 5.5 * mm)
    f.para(LEFT, f.y, WIDTH, 5.5 * mm, "<b>İŞ TALEBİNİN TANIMI</b> <i>(Anlaşılır ve somut tanımlanmalı)</i>", size=7, color=black, pad=1.4 * mm)
    f.y -= 5.5 * mm
    h = 22 * mm
    f.box(LEFT, WIDTH, h)
    desc = f"<b>{escape(t.get('title', ''))}</b><br/>{escape(t.get('description', '')).replace(chr(10), '<br/>')}"
    f.para(LEFT, f.y, WIDTH, h, desc)
    f.y -= h

    h = 16 * mm
    split = LEFT + WIDTH * 0.56
    f.box(LEFT, LABEL_W, h)
    f.text(LEFT, f.y, h, "İŞ TALEP EDEN KİŞİ/BİRİM", font="FB", size=6.8)
    f.box(LEFT + LABEL_W, split - LEFT - LABEL_W, h)
    f.box(split, LEFT + WIDTH - split, h)
    who = f"<b>{escape(t.get('reporter_name', ''))}</b>"
    if t.get("requester_unit"):
        who += f"<br/>{escape(t['requester_unit'])}"
    if t.get("reporter_email"):
        who += f"<br/><font size='6.4'>{escape(t['reporter_email'])}</font>"
    f.para(LEFT + LABEL_W, f.y, split - LEFT - LABEL_W, h, who)
    f.text(split, f.y - 0.5 * mm, 4 * mm, "(İsim, unvan, imza)", font="FBI", size=6.3, align="center", w=LEFT + WIDTH - split)
    f.para(split, f.y - 4.2 * mm, LEFT + WIDTH - split, h - 4.2 * mm,
           f"Elektronik olarak gönderildi<br/>{_date(created)} {_time(created)} · uniTech", size=6.6, align=TA_CENTER)
    f.y -= h
    f.band_html("<i>**İş talep eden kişi/birim bu alanı doldurup imzaladıktan sonra <b>Yapı İşleri ve Teknik Daire Başkanlığına</b> göndermelidir.</i>")

    # ---- iş yapım tutanağı ----
    f.band("İŞ YAPIM TUTANAĞI")
    h = 6 * mm
    done = rep.get("done_at")
    f.label_row("İŞ YAPIM TARİHİ")
    sx = LEFT + LABEL_W + 40 * mm
    f.box(sx, 16 * mm, h)
    f.text(sx, f.y, h, "SAAT", size=6.6)
    mx = LEFT + WIDTH - 52 * mm
    f.box(mx, 52 * mm, h)
    f.checkbox(mx, f.y, h, "MESAİ DIŞI", bool(rep.get("after_hours")))
    f.text(LEFT + LABEL_W, f.y, h, _date(done), color=FILL, size=7.6)
    f.text(sx + 16 * mm, f.y, h, _time(done), color=FILL, size=7.6)
    f.y -= h

    f.label_row("İŞ TALEBİNİ ALAN KİŞİ")
    taker = t.get("assignee_name") or ""
    if rep.get("by_name") and rep.get("by_name") != taker:
        taker = taker or rep["by_name"]
    f.text(LEFT + LABEL_W, f.y, h, taker, color=FILL, size=7.6)
    f.y -= h

    # yapılan işin niteliği (iki satır)
    h1, h2 = 6 * mm, 8 * mm
    f.box(LEFT, LABEL_W, h1 + h2)
    f.text(LEFT, f.y, h1 + h2, "YAPILAN İŞİN NİTELİĞİ", size=6.8)
    wt, mk = rep.get("work_type"), rep.get("maint_kind")
    x = LEFT + LABEL_W
    bakim_w = 60
    cols = [("ariza", "ARIZA", 17), ("montaj", "MONTAJ", 18), ("bakim", "BAKIM-ONARIM", bakim_w), ("olcme", "ÖLÇME-RAPORLAMA", 0), ("tasarim", "TASARIM", 16)]
    rest = WIDTH - LABEL_W - sum(w for *_, w in cols) * mm
    for key, label, w in cols:
        ww = w * mm if w else rest
        f.box(x, ww, h1)
        f.checkbox(x, f.y, h1, label, wt == key, size=6.3)
        if key == "bakim":
            bx = x
        x += ww
    # bakım alt türleri
    top2 = f.y - h1
    f.box(LEFT + LABEL_W, bx - LEFT - LABEL_W, h2, top2)
    sub_w = bakim_w * mm / 3
    for i, (key, label) in enumerate((("periyodik", "PERİYODİK BAKIM"), ("duzeltici", "DÜZELTİCİ FAALİYET"), ("iyilestirici", "İYİLEŞTİRİCİ FAALİYET"))):
        sx = bx + i * sub_w
        f.box(sx, sub_w, h2, top2)
        f.para(sx, top2 + 0.4 * mm, sub_w, 4 * mm, label, size=5.1, color=black, align=TA_CENTER, pad=0.6 * mm)
        f.checkbox(sx + sub_w / 2 - 2.9 * mm, top2 - 3.4 * mm, 4.4 * mm, "", wt == "bakim" and mk == key)
    f.box(bx + bakim_w * mm, LEFT + WIDTH - bx - bakim_w * mm, h2, top2)
    f.y -= h1 + h2

    # kronik
    h = 5.5 * mm
    f.box(LEFT, LABEL_W, 2 * h)
    f.para(LEFT, f.y, LABEL_W, 2 * h, "KRONİK VEYA TEKRARLAYAN İŞ Mİ?", size=6.6, color=black)
    chronic = rep.get("chronic") if rep else None
    f.box(LEFT + LABEL_W, 26 * mm, h)
    f.checkbox(LEFT + LABEL_W, f.y, h, "EVET", chronic is True)
    f.box(LEFT + LABEL_W, 26 * mm, h, f.y - h)
    f.checkbox(LEFT + LABEL_W, f.y - h, h, "HAYIR", chronic is False)
    ex = LEFT + LABEL_W + 26 * mm
    f.box(ex, LEFT + WIDTH - ex, 2 * h)
    note = escape(rep.get("chronic_note") or "") if chronic else ""
    f.para(ex, f.y, LEFT + WIDTH - ex, 2 * h, f"<font name='FB' color='black'>EVET İSE AÇIKLAMA:</font> {note}", size=6.8)
    f.y -= 2 * h

    f.box(LEFT, WIDTH, 5.5 * mm)
    f.para(LEFT, f.y, WIDTH, 5.5 * mm, "<b>YAPILAN İŞ</b> <i>(Anlaşılır ve somut tanımlanmalı)</i>", size=7, color=black, pad=1.4 * mm)
    f.y -= 5.5 * mm
    h = 24 * mm
    f.box(LEFT, WIDTH, h)
    f.para(LEFT, f.y, WIDTH, h, escape(rep.get("work_done") or "").replace("\n", "<br/>"))
    f.y -= h

    # ---- malzeme ----
    f.band_html("<b>KULLANILAN MALZEME</b><i>(Malzeme kullanılmış ise bu bölüme yazılacak)</i>", h=5.5 * mm, size=6.8)
    _material_table(f, mats, rows=8, start=1, more=extra)

    # ---- imzalar ----
    h = 18 * mm
    lw = 52 * mm
    f.box(LEFT, lw, h)
    f.box(LEFT + lw, WIDTH - lw, h)
    f.para(LEFT, f.y, lw, 7 * mm, "<b><i>İŞİ TALEP EDEN BİRİM/KİŞİ</i></b><br/><i>(İsim, unvan, imza)</i>", size=6.2, color=black, align=TA_CENTER)
    f.para(LEFT + lw, f.y, WIDTH - lw, 7 * mm, "<b><i>İŞİ YAPAN PERSONEL/KİŞİ</i></b><br/><i>(İsim, unvan, imza)</i>", size=6.2, color=black, align=TA_CENTER)
    confirm = ""
    if t.get("status") == "cozuldu" and t.get("resolved_at"):
        confirm = f"İş tamamlandı bildirimi: {_date(t['resolved_at'])} {_time(t['resolved_at'])}"
    f.para(LEFT, f.y - 7 * mm, lw, h - 7 * mm,
           f"{escape(t.get('reporter_name', ''))}<br/>{escape(t.get('requester_unit') or '')}<br/><font size='5.8'>{confirm}</font>",
           size=6.8, align=TA_CENTER)
    if rep:
        f.para(LEFT + lw, f.y - 7 * mm, WIDTH - lw, h - 7 * mm,
               f"<b>{escape(rep.get('by_name', ''))}</b>{(' · ' + escape(rep['by_title'])) if rep.get('by_title') else ''}<br/>"
               f"Elektronik olarak onaylandı: {_date(rep.get('filled_at'))} {_time(rep.get('filled_at'))}",
               size=6.8, align=TA_CENTER)
    f.y -= h
    h = 14 * mm
    f.box(LEFT, WIDTH, h)
    f.para(LEFT, f.y, WIDTH, 7 * mm, "<b><i>İŞİ YAPAN BİRİM AMİRİ</i></b><br/><i>(İsim, unvan, imza)</i>", size=6.2, color=black, align=TA_CENTER)
    f.y -= h

    c = f.c
    c.setFont("F", 5.6)
    c.setFillColor(GREY)
    c.drawString(LEFT, f.y - 4 * mm, f"Bu form uniTech (AGÜ Teknik Destek) üzerinden {timezone.localtime().strftime('%d.%m.%Y %H:%M')} tarihinde oluşturulmuştur. "
                 "Mavi yazılar sistemde kayıtlı bilgilerdir.")
    c.drawRightString(LEFT + WIDTH, f.y - 4 * mm, t.get("code", ""))
    c.setFillColor(black)


def _material_table(f, mats, rows, start, more=False):
    h = 5 * mm
    no_w, qty_w, unit_w = 9 * mm, 30 * mm, 30 * mm
    name_w = WIDTH - no_w - qty_w - unit_w
    xs = [LEFT, LEFT + no_w, LEFT + no_w + name_w, LEFT + no_w + name_w + qty_w]
    ws = [no_w, name_w, qty_w, unit_w]
    for x, w, s in zip(xs, ws, ("Sıra\nNo", "Malzeme Adı", "Miktarı", "Birimi")):
        f.box(x, w, h)
        if "\n" in s:
            f.para(x, f.y, w, h, s.replace("\n", "<br/>"), size=5.2, color=black, font="FB", align=TA_CENTER, pad=0.5 * mm, leading=5.6)
        else:
            f.text(x, f.y, h, s, font="FB", size=6.4, align="center", w=w)
    f.y -= h
    for i in range(rows):
        m = mats[i] if i < len(mats) else None
        for x, w in zip(xs, ws):
            f.box(x, w, h)
        if m:
            f.text(xs[0], f.y, h, str(start + i), size=6.6, align="center", w=no_w)
            f.text(xs[1], f.y, h, (m.get("name") or "")[:95], color=FILL, size=7)
            f.text(xs[2], f.y, h, _qty(m.get("qty")), color=FILL, size=7, align="center", w=qty_w)
            f.text(xs[3], f.y, h, m.get("unit") or "", color=FILL, size=7, align="center", w=unit_w)
        elif more and i == len(mats):
            f.text(xs[1], f.y, h, "Devamı ek sayfadadır.", font="FI", size=6.6)
        f.y -= h


def _materials_page(f, t, mats):
    f.c.setFont("FB", 10)
    f.c.drawString(LEFT, f.y - 6 * mm, f"İŞ TALEP FORMU — KULLANILAN MALZEME (EK)  ·  {t.get('code', '')}")
    f.y -= 10 * mm
    _material_table(f, mats, rows=len(mats), start=1)

