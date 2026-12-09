from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import api
from .constants import (BUILDINGS, CATEGORIES, MAINT_KINDS, MANAGER_ROLES, MATERIAL_UNITS, MAX_MATERIALS, NATURES,
                        PRIORITIES, ROLES, STAFF_ROLES, STATUSES, WORK_TYPES)
from .i18n import COOKIE, LANGS, tr
from .templatetags.portal_tags import duration
MAX_PHOTOS = 3
MAX_PHOTO_BYTES = 8 * 1024 * 1024
PHOTO_TYPES = ("image/jpeg", "image/png")


# ---- yardımcılar ----

def _(request, text, **kw):
    return tr(request.LANG, text, **kw)


def _session_user(u):
    """Çereze sadece gerekli alanları yaz."""
    return {k: u.get(k) for k in ("id", "name", "email", "role", "verified")}


def _login_redirect(request, staff=False):
    target = reverse("staff_login" if staff else "login")
    return redirect(f"{target}?{urlencode({'next': request.get_full_path()})}")


def _requires(roles=None, login_view_staff=False, need_verified=False):
    """Oturum, rol ve e-posta doğrulama kontrolü; rol değişikliklerini yakalamak için kullanıcıyı her istekte tazeler."""

    def deco(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if "token" not in request.session:
                return _login_redirect(request, login_view_staff)
            try:
                request.session["user"] = _session_user(api.call(request, "GET", "/api/me"))
            except api.NeedLogin as e:
                messages.info(request, e.message)
                return _login_redirect(request, login_view_staff)
            except api.ApiError as e:
                return _unavailable(request, e)
            user = request.session["user"]
            # Geçici şifreyle giren kullanıcı yeni şifresini belirlemeden siteyi kullanamaz.
            if request.session.get("must_change") and view.__name__ != "change_password":
                return redirect("change_password")
            if roles and user["role"] not in roles:
                msg = "Bu sayfa sadece yöneticiler içindir." if roles == ("admin",) else "Bu sayfa sadece teknik ekip içindir."
                return HttpResponseForbidden(_(request, msg))
            if (need_verified or roles) and not user.get("verified", True):
                messages.info(request, _(request, "Arıza bildirmeden önce e-posta adresini doğrulaman gerekiyor."))
                return redirect(f"{reverse('verify')}?{urlencode({'next': request.get_full_path()})}")
            return view(request, *args, **kwargs)

        return wrapper

    return deco


login_required = _requires()
verified_required = _requires(need_verified=True)
staff_required = _requires(STAFF_ROLES, login_view_staff=True)
admin_required = _requires(("admin",), login_view_staff=True)


def _is_manager(request):
    return (request.session.get("user") or {}).get("role") in MANAGER_ROLES


def _staff_list(request):
    """Atama menüsü için ekip (uzmanlık ve açık iş sayısıyla). Hata olursa boş liste."""
    try:
        return api.call(request, "GET", "/api/staff")
    except api.ApiError:
        return []


def _assign_options(staff, category, current_id):
    """Atama seçenekleri: önce o arıza türünde uzman olanlar, sonra en az işi olanlar."""
    opts = [dict(s, expert=category in (s.get("skills") or []), current=s["id"] == current_id) for s in staff]
    opts.sort(key=lambda s: (not s["expert"], s.get("open", 0), s["name"].lower()))
    return opts


def _unavailable(request, e):
    """API uykudaysa (ücretsiz sunucu) kullanıcıyı hata yerine kendiliğinden yenilenen bir bekleme sayfasına al."""
    waking = e.code == "unavailable" or e.status in (502, 503, 504)
    return render(request, "portal/_error_page.html", {"message": e.message, "waking": waking}, status=503)


def _safe_next(request, default):
    nxt = request.POST.get("next") or request.GET.get("next")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return nxt
    return default


def _start_session(request, resp):
    request.session.cycle_key()
    request.session["token"] = resp["token"]
    request.session["user"] = _session_user(resp["user"])


def _home_for(user):
    if not user.get("verified", True):
        return "verify"
    return "panel" if user.get("role") in STAFF_ROLES else "report"


def _public_stats(request):
    """Giriş sayfasındaki sayılar. API uykudaysa sayfayı bekletmez, sayıları göstermez."""
    try:
        return api.call(request, "GET", "/api/public/stats", auth=False, timeout=3)
    except api.ApiError:
        return None


# ---- dil ----

def set_language(request, code):
    resp = redirect(_safe_next(request, request.META.get("HTTP_REFERER") or reverse("index")))
    if code in LANGS:
        resp.set_cookie(COOKIE, code, max_age=365 * 24 * 3600, samesite="Lax", secure=not settings.DEBUG)
    return resp


def cookies(request):
    """Bu sitenin kullandığı çerezler ve tutulan veriler (herkese açık bilgi sayfası)."""
    return render(request, "portal/cookies.html")


# ---- giriş / kayıt ----

def index(request):
    user = request.session.get("user")
    return redirect(_home_for(user) if user else "login")


def _login(request, template, staff_only):
    if request.session.get("user"):
        return redirect(_home_for(request.session["user"]))
    ctx = {"email": request.GET.get("email", ""), "next": request.GET.get("next", "")}
    if request.method == "POST":
        ctx["email"] = request.POST.get("email", "")
        try:
            resp = api.call(request, "POST", "/api/auth/login", auth=False,
                            json={"email": ctx["email"], "password": request.POST.get("password", "")})
            if staff_only and resp["user"]["role"] not in STAFF_ROLES:
                ctx["error"] = _(request, "Bu giriş sadece teknik ekip içindir. Öğrenciysen öğrenci girişini kullan.")
            else:
                _start_session(request, resp)
                if resp.get("must_change_password"):
                    # E-postayla gelen geçici şifreyle girdi: önce kendi şifresini belirlesin.
                    request.session["must_change"] = True
                    request.session["change_token"] = resp.get("change_token", "")
                    messages.info(request, _(request, "Geçici şifreyle giriş yaptın. Devam etmek için kendi yeni şifreni belirle."))
                    return redirect("change_password")
                return redirect(_safe_next(request, reverse(_home_for(resp["user"]))))
        except api.ApiError as e:
            ctx["error"] = e.message
    if not staff_only:
        ctx["pub"] = _public_stats(request)
    return render(request, template, ctx)


def login_view(request):
    return _login(request, "auth/login.html", staff_only=False)


def staff_login_view(request):
    return _login(request, "auth/staff_login.html", staff_only=True)


def register_view(request):
    ctx = {"name": "", "email": ""}
    if request.method == "POST":
        ctx.update(name=request.POST.get("name", ""), email=request.POST.get("email", ""),
                   kvkk=request.POST.get("kvkk") == "1")
        if not ctx["kvkk"]:
            ctx["error"] = _(request, "Devam etmek için KVKK Aydınlatma Metni'ni okuduğunu onaylamalısın.")
        elif request.POST.get("password") != request.POST.get("password2"):
            ctx["error"] = _(request, "Şifreler aynı değil.")
        else:
            try:
                resp = api.call(request, "POST", "/api/auth/register", auth=False,
                                json={"name": ctx["name"], "email": ctx["email"], "password": request.POST.get("password", "")})
                _start_session(request, resp)
                if resp.get("verification_required"):
                    if not resp.get("code_sent"):
                        messages.error(request, _(request, "Kod şu an gönderilemedi. Biraz sonra “Yeni kod gönder”e bas."))
                    return redirect("verify")
                messages.success(request, _(request, "Hoş geldin, {name}! Hesabın oluşturuldu.", name=resp["user"]["name"]))
                return redirect(_home_for(resp["user"]))
            except api.ApiError as e:
                ctx["error"] = e.message
    return render(request, "auth/register.html", ctx)


@login_required
def verify(request):
    user = request.session["user"]
    if user.get("verified"):
        return redirect(_safe_next(request, reverse(_home_for(user))))
    ctx = {"next": request.GET.get("next", "")}
    if request.method == "POST":
        try:
            if "resend" in request.POST:
                r = api.call(request, "POST", "/api/auth/verify/resend", json={})
                if r.get("sent"):
                    messages.success(request, _(request, "Yeni kod gönderildi."))
                return redirect(request.get_full_path())
            u = api.call(request, "POST", "/api/auth/verify", json={"code": request.POST.get("code", "").strip()})
            request.session["user"] = _session_user(u)
            messages.success(request, _(request, "E-postan doğrulandı. Artık arıza bildirebilirsin."))
            return redirect(_safe_next(request, reverse(_home_for(u))))
        except api.ApiError as e:
            ctx["error"] = e.message
    return render(request, "auth/verify.html", ctx)


def forgot(request):
    """Şifremi unuttum: kayıtlı adrese tek kullanımlık geçici şifre gönderilir."""
    ctx = {"email": request.GET.get("email", "")}
    if request.method == "POST":
        ctx["email"] = request.POST.get("email", "").strip()
        try:
            api.call(request, "POST", "/api/auth/forgot", json={"email": ctx["email"]}, auth=False)
            messages.success(request, _(request, "Bu adrese kayıtlı bir hesap varsa geçici şifren e-postayla gönderildi. Gelen şifreyle giriş yap; ardından kendi yeni şifreni belirleyeceksin."))
            return redirect(f"{reverse('login')}?{urlencode({'email': ctx['email']})}")
        except api.ApiError as e:
            ctx["error"] = e.message
    return render(request, "auth/forgot.html", ctx)


def reset(request):
    """Eski "kodla sıfırla" bağlantıları şifremi unuttum sayfasına yönlenir."""
    return redirect("forgot")


@login_required
def change_password(request):
    """Şifre değiştir. Geçici şifreyle girişten sonra mevcut şifre sorulmaz."""
    forced = bool(request.session.get("must_change"))
    ctx = {"forced": forced}
    if request.method == "POST":
        new, new2 = request.POST.get("password", ""), request.POST.get("password2", "")
        if new != new2:
            ctx["error"] = _(request, "Şifreler aynı değil.")
        else:
            body = {"new": new}
            if forced:
                body["change_token"] = request.session.get("change_token", "")
            else:
                body["current"] = request.POST.get("current", "")
            try:
                resp = api.call(request, "POST", "/api/auth/password", json=body)
                request.session.pop("must_change", None)
                request.session.pop("change_token", None)
                _start_session(request, resp)
                messages.success(request, _(request, "Şifren değiştirildi. Diğer cihazlardaki oturumların kapatıldı."))
                return redirect(_home_for(resp["user"]))
            except api.ApiError as e:
                ctx["error"] = e.message
                if forced and e.code == "bad_current":
                    # İzin süresi (30 dk) dolmuş: yeniden geçici şifre istemesi gerekir.
                    request.session.flush()
                    messages.info(request, _(request, "Şifre belirleme süren doldu. Yeni bir geçici şifre iste."))
                    return redirect("forgot")
    return render(request, "auth/change_password.html", ctx)


@require_POST
def logout_view(request):
    was_staff = (request.session.get("user") or {}).get("role") in STAFF_ROLES
    request.session.flush()
    messages.info(request, _(request, "Çıkış yaptın."))
    return redirect("staff_login" if was_staff else "login")


# ---- öğrenci ----

def _photo_files(request):
    """Geçerli fotoğraflar ve atlananların sebepleri."""
    files, skipped = [], []
    for f in request.FILES.getlist("photos"):
        if len(files) >= MAX_PHOTOS:
            skipped.append(_(request, "En fazla 3 fotoğraf seçebilirsin."))
            break
        if f.size > MAX_PHOTO_BYTES:
            skipped.append(api.translate_api_error(request.LANG, "fotoğraf çok büyük (en fazla 8 MB)"))
            continue
        if (f.content_type or "").lower() not in PHOTO_TYPES:
            skipped.append(api.translate_api_error(request.LANG, "sadece JPEG veya PNG fotoğraf yüklenebilir"))
            continue
        files.append(f)
    return files, skipped


def _upload_photos(request, ticket_id, files):
    """Fotoğrafları yükler; başarısızların sebeplerini döner."""
    failed = []
    for f in files:
        try:
            api.call(request, "POST", f"/api/tickets/{ticket_id}/photos",
                     files={"photo": (f.name or "photo.jpg", f.read(), f.content_type)})
        except api.ApiError as e:
            failed.append(e.message.rstrip("."))
    return failed


def _report_failures(request, reasons):
    if reasons:
        messages.error(request, _(request, "{n} fotoğraf yüklenemedi: {reason}", n=len(reasons), reason=reasons[0]))


@verified_required
def report(request):
    # Öğrenci için sade form: iş talep niteliğini (arıza/montaj…) teknik ekip tutanakta belirler.
    form = {"category": "", "building": "", "room": "", "title": "", "description": "",
            "priority": "orta", "requester_unit": request.session.get("unit", "")}
    error = None
    if request.method == "POST":
        form = {k: request.POST.get(k, "").strip() for k in form}
        files, skipped = _photo_files(request)
        try:
            t = api.call(request, "POST", "/api/tickets", json=form)
            if form["requester_unit"]:
                request.session["unit"] = form["requester_unit"]  # bir dahaki bildirimde hazır gelsin
            messages.success(request, _(request, "Bildirimin teknik ekibe iletildi. Takip numaran: {code}", code=t["code"]))
            _report_failures(request, skipped + _upload_photos(request, t["id"], files))
            return redirect("ticket", ticket_id=t["id"])
        except api.ApiError as e:
            error = e.message
    return render(request, "portal/report.html", {
        "form": form, "error": error, "categories": CATEGORIES, "priorities": PRIORITIES, "buildings": BUILDINGS,
    })


@login_required
def mine(request):
    tickets = []
    try:
        tickets = api.call(request, "GET", "/api/tickets", params={"scope": "mine"})
    except api.ApiError as e:
        messages.error(request, e.message)
    return render(request, "portal/mine.html", {"tickets": tickets})


@login_required
def ticket(request, ticket_id):
    try:
        t = api.call(request, "GET", f"/api/tickets/{ticket_id}")
    except api.ApiError as e:
        if e.status == 404:
            return render(request, "portal/not_found.html", status=404)
        messages.error(request, e.message)
        return redirect("mine")
    me = request.session["user"]
    can_add_photo = (len(t.get("photos") or []) < MAX_PHOTOS and me.get("verified", True)
                     and (me["role"] in STAFF_ROLES or t.get("reporter_id") == me["id"]))
    ctx = {"t": t, "statuses": STATUSES, "can_add_photo": can_add_photo}
    if _is_manager(request):
        ctx["assign_opts"] = _assign_options(_staff_list(request), t["category"], t.get("assignee_id"))
    return render(request, "portal/ticket.html", ctx)


@verified_required
@require_POST
def ticket_photo(request, ticket_id):
    files, skipped = _photo_files(request)
    failed = skipped + _upload_photos(request, ticket_id, files[:1])
    if failed:
        _report_failures(request, failed)
    elif files:
        messages.success(request, _(request, "Fotoğraf eklendi."))
    return redirect("ticket", ticket_id=ticket_id)


@login_required
def photo(request, photo_id):
    try:
        data, ctype = api.fetch_raw(request, f"/api/photos/{photo_id}")
    except api.ApiError:
        raise Http404
    resp = HttpResponse(data, content_type=ctype)
    resp["Cache-Control"] = "private, max-age=31536000, immutable"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@staff_required
@require_POST
def ticket_update(request, ticket_id):
    body = {
        "status": request.POST.get("status", ""),
        "note": request.POST.get("note", "").strip(),
        "assign": request.POST.get("assign", ""),
    }
    try:
        t = api.call(request, "PATCH", f"/api/tickets/{ticket_id}", json=body)
        if body["assign"] not in ("", "me", "none") and t.get("assignee_name"):
            messages.success(request, _(request, "{code} işi {name} adlı personele atandı.", code=t["code"], name=t["assignee_name"]))
        elif body["status"]:
            messages.success(request, _(request, "{code} güncellendi: {status}.", code=t["code"],
                                        status=_(request, STATUSES.get(t["status"], t["status"]))))
        else:
            messages.success(request, _(request, "{code} güncellendi.", code=t["code"]))
    except api.ApiError as e:
        if e.code == "report_required":
            messages.info(request, _(request, "İşi kapatmak için önce iş yapım tutanağını doldur."))
            return redirect("work_report", ticket_id=ticket_id)
        messages.error(request, e.message)
    return redirect(_safe_next(request, reverse("ticket", args=[ticket_id])))


def _report_form(post):
    """Tutanak formunu API gövdesine çevirir; malzeme satırları name_i / qty_i / unit_i alanlarından gelir."""
    mats = []
    for i in range(MAX_MATERIALS):
        name = post.get(f"m_name_{i}", "").strip()
        q = post.get(f"m_qty_{i}", "").strip().replace(",", ".")
        unit = post.get(f"m_unit_{i}", "").strip()
        if not (name or q or unit):
            continue
        try:
            qv = float(q)
        except ValueError:
            qv = -1  # API "malzeme satırı" hatası verir
        mats.append({"name": name, "qty": qv, "unit": unit, "qty_raw": q})
    return {
        "done_at": post.get("done_at", ""),
        "after_hours": post.get("after_hours") == "1",
        "work_type": post.get("work_type", ""),
        "maint_kind": post.get("maint_kind", "") if post.get("work_type") == "bakim" else "",
        "chronic": post.get("chronic") == "1",
        "chronic_note": post.get("chronic_note", "").strip(),
        "work_done": post.get("work_done", "").strip(),
        "materials": mats,
        "note": post.get("note", "").strip(),
        "nature": post.get("nature", ""),
    }


@staff_required
def work_report(request, ticket_id):
    """İş Yapım Tutanağı: işi yapan personel doldurur, kaydedilince arıza çözüldü olarak kapanır."""
    try:
        t = api.call(request, "GET", f"/api/tickets/{ticket_id}")
    except api.ApiError as e:
        if e.status == 404:
            return render(request, "portal/not_found.html", status=404)
        messages.error(request, e.message)
        return redirect("panel")
    from django.utils import timezone
    rep = t.get("report") or {}
    error = None
    if request.method == "POST":
        body = _report_form(request.POST)
        try:
            payload = dict(body, materials=[{k: m[k] for k in ("name", "qty", "unit")} for m in body["materials"]])
            api.call(request, "PUT", f"/api/tickets/{ticket_id}/report", json=payload)
            messages.success(request, _(request, "İş yapım tutanağı kaydedildi, {code} kapatıldı. Resmî iş talep formu hazır.", code=t["code"]))
            return redirect("ticket", ticket_id=ticket_id)
        except api.ApiError as e:
            error = e.message
        form = body
    else:
        done = rep.get("done_at") or timezone.now()
        form = {
            "done_at": timezone.localtime(done).strftime("%Y-%m-%dT%H:%M"),
            "after_hours": rep.get("after_hours", False),
            "work_type": rep.get("work_type") or ("montaj" if t.get("nature") == "montaj" else "ariza"),
            "maint_kind": rep.get("maint_kind", ""),
            "chronic": rep.get("chronic", bool(t.get("similar"))),
            "chronic_note": rep.get("chronic_note", ""),
            "work_done": rep.get("work_done", ""),
            "materials": rep.get("materials") or [],
            "note": "",
            "nature": t.get("nature") or "ariza",
        }
        if not rep and t.get("similar"):
            codes = ", ".join(x["code"] for x in t["similar"][:3])
            form["chronic_note"] = _(request, "Aynı yerde son 90 günde {n} benzer arıza: {codes}", n=len(t["similar"]), codes=codes)
    if isinstance(form.get("done_at"), str) and "T" not in form["done_at"]:
        form["done_at"] = ""
    rows = list(form["materials"]) + [{}] * max(3, 5 - len(form["materials"]))
    return render(request, "portal/work_report.html", {
        "t": t, "form": form, "error": error, "rows": rows[:MAX_MATERIALS], "work_types": WORK_TYPES,
        "maint_kinds": MAINT_KINDS, "natures": NATURES, "units": MATERIAL_UNITS, "editing": bool(rep), "max_materials": MAX_MATERIALS,
    })


@login_required
def ticket_pdf(request, ticket_id):
    """Resmî İş Talep Formu (AGÜ.502.08.FRM.02) PDF olarak."""
    from .pdf import render_form
    try:
        t = api.call(request, "GET", f"/api/tickets/{ticket_id}", params={"form": "1"})
    except api.ApiError as e:
        if e.status == 404:
            return render(request, "portal/not_found.html", status=404)
        return _unavailable(request, e)
    data = render_form(t)
    resp = HttpResponse(data, content_type="application/pdf")
    disp = "attachment" if request.GET.get("download") else "inline"
    resp["Content-Disposition"] = f'{disp}; filename="Is-Talep-Formu-{t["code"]}.pdf"'
    resp["Cache-Control"] = "private, no-store"
    return resp


# ---- teknik ekip ----

PANEL_PAGE = 40


def _panel_data(request):
    f = {
        "status": request.GET.get("status", "acik"),
        "category": request.GET.get("category", ""),
        "assignee": request.GET.get("assignee", ""),
        "q": request.GET.get("q", "").strip(),
    }
    try:
        shown = max(PANEL_PAGE, min(int(request.GET.get("n", PANEL_PAGE)), 1000))
    except ValueError:
        shown = PANEL_PAGE
    # Bir fazlasını iste: varsa "daha fazla göster" bağlantısı çıkar.
    tickets = api.call(request, "GET", "/api/tickets", params={**f, "limit": shown + 1})
    stats = api.call(request, "GET", "/api/stats")
    more_url = None
    if len(tickets) > shown:
        tickets = tickets[:shown]
        q = request.GET.copy()
        q["n"] = shown + PANEL_PAGE
        more_url = reverse("panel") + "?" + q.urlencode()
    if _is_manager(request):
        staff = _staff_list(request)
        for t in tickets:
            t["assign_opts"] = _assign_options(staff, t["category"], t.get("assignee_id"))
    return {"filters": f, "tickets": tickets, "stats": stats, "categories": CATEGORIES, "statuses": STATUSES,
            "more_url": more_url}


def _tab_url(request, assignee):
    q = request.GET.copy()
    q.pop("assignee", None)
    if assignee:
        q["assignee"] = assignee
    s = q.urlencode()
    return reverse("panel") + (f"?{s}" if s else "")


@staff_required
def panel(request):
    try:
        ctx = _panel_data(request)
    except api.ApiError as e:
        messages.error(request, e.message)
        ctx = {"filters": {}, "tickets": [], "stats": {}, "categories": CATEGORIES, "statuses": STATUSES}
    # Canlı akış için sadece o işe yetkili, kısa ömürlü bilet; asıl oturum anahtarı sayfaya hiç yazılmaz.
    try:
        ctx["stream_ticket"] = api.call(request, "POST", "/api/events/ticket", json={})["ticket"]
    except api.ApiError:
        ctx["stream_ticket"] = ""
    ctx["tabs"] = [
        ("", _(request, "Tümü"), _tab_url(request, "")),
        ("me", _(request, "Bana atananlar"), _tab_url(request, "me")),
        ("none", _(request, "Atanmamış"), _tab_url(request, "none")),
    ]
    return render(request, "portal/panel.html", ctx)


@staff_required
def panel_list(request):
    """Canlı akıştan sonra panelin yalnızca listesini ve sayaçlarını yeniden çizer."""
    try:
        ctx = _panel_data(request)
    except api.ApiError as e:
        return render(request, "portal/_error.html", {"message": e.message}, status=502)
    qs = request.GET.urlencode()
    ctx["return_to"] = reverse("panel") + (f"?{qs}" if qs else "")
    return render(request, "portal/_panel_body.html", ctx)


@staff_required
def reports(request):
    days = 30 if request.GET.get("days") == "30" else 14
    try:
        r = api.call(request, "GET", "/api/reports", params={"days": days})
    except api.ApiError as e:
        messages.error(request, e.message)
        return redirect("panel")
    daily = r.get("daily") or []
    peak = max([max(d["created"], d["resolved"]) for d in daily] + [1])
    step = 2 if days == 14 else 5
    for i, d in enumerate(daily):
        d["h_created"] = round(100 * d["created"] / peak)
        d["h_resolved"] = round(100 * d["resolved"] / peak)
        d["label"] = d["date"][8:10].lstrip("0") if (i % step == 0 or i == len(daily) - 1) else ""
    for s_ in r.get("staff") or []:
        s_["avg"] = duration(s_.get("avg_hours") or 0, request.LANG)
    max_cat = max([c["count"] for c in r.get("by_category") or []] + [1])
    max_work = max([c["count"] for c in r.get("by_work_type") or []] + [1])
    max_bld = max([c["count"] for c in r.get("by_building") or []] + [1])
    totals = r.get("totals") or {}
    return render(request, "portal/reports.html", {
        "r": r, "days": days, "daily": daily, "peak": peak, "max_cat": max_cat, "max_bld": max_bld, "max_work": max_work,
        "open_count": (totals.get("yeni") or 0) + (totals.get("islemde") or 0),
        "avg": duration(r.get("avg_resolve_hours") or 0, request.LANG) or None,
    })


# ---- yönetici ----

@admin_required
def users(request):
    items = []
    try:
        items = api.call(request, "GET", "/api/users")
    except api.ApiError as e:
        messages.error(request, e.message)
    order = {"admin": 0, "supervisor": 1, "staff": 2}
    items.sort(key=lambda u: (order.get(u["role"], 3), u["name"].lower()))
    q = request.GET.get("q", "").strip().lower()
    team = [u for u in items if u["role"] in STAFF_ROLES]
    others = [u for u in items if u["role"] not in STAFF_ROLES and (not q or q in u["name"].lower() or q in u["email"].lower())]
    return render(request, "portal/users.html", {
        "team": team, "others": others[:200], "others_total": len(others), "q": q, "roles": ROLES, "categories": CATEGORIES,
    })


@admin_required
@require_POST
def set_role(request, user_id):
    body = {"role": request.POST.get("role", "")}
    if "profile" in request.POST:  # ekip kartından: unvan ve uzmanlık da kaydedilir
        body["title"] = request.POST.get("title", "").strip()
        body["skills"] = [c for c in request.POST.getlist("skills") if c in CATEGORIES]
    try:
        u = api.call(request, "PATCH", f"/api/users/{user_id}", json=body)
        messages.success(request, _(request, "{name} kaydedildi: {role}.", name=u["name"], role=_(request, ROLES.get(u["role"], u["role"]))))
    except api.ApiError as e:
        messages.error(request, e.message)
    return redirect(_safe_next(request, reverse("users")))
