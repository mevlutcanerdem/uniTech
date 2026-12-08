"""Django'nun kendi başına eklemediği güvenlik başlıkları."""

PERMISSIONS_POLICY = (
    "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), bluetooth=(), "
    "magnetometer=(), gyroscope=(), accelerometer=(), interest-cohort=()"
)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Site kamera, mikrofon, konum gibi tarayıcı özelliklerini kullanmaz; hepsi kapalı.
        # (Fotoğraf yükleme dosya seçiciyle olduğu için kamera izni gerekmez.)
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        # Oturum açık sayfalar tarayıcı önbelleğinde kalmasın (ortak bilgisayarda "geri" ile görünmesin).
        if request.session.get("token") and "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "private, no-store"
        return response
