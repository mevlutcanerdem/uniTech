import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "unitech_web.settings")

from django.conf import settings  # noqa: E402
from django.core.exceptions import ImproperlyConfigured  # noqa: E402

# Canlıda gizli anahtarı tanımlanmamış ya da zayıf bir sunucu hiç açılmasın: oturum çerezleri bu anahtarla
# imzalanır; bilinen bir anahtarla herkes kendine oturum uydurabilirdi.
if not settings.DEBUG and (len(settings.SECRET_KEY) < 32 or settings.SECRET_KEY in ("dev-only-degistir", "build")):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY tanımlı değil ya da çok kısa (en az 32 karakter olmalı).")

application = get_wsgi_application()
