from urllib.parse import quote

from django.shortcuts import redirect
from django.urls import reverse

from .beveiliging import is_ingelogd

# Pagina's die zonder wachtwoord bereikbaar zijn.
OPEN_PADEN = ("/inloggen/", "/health/", "/static/", "/robots.txt", "/favicon.ico")


class ToegangMiddleware:
    """Het hele CRM is pas bereikbaar na het ingeven van het gedeelde wachtwoord."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.crm_ingelogd = is_ingelogd(request)
        if not request.crm_ingelogd and not request.path.startswith(OPEN_PADEN):
            doel = reverse("inloggen")
            if request.method == "GET" and request.path != "/":
                doel += "?next=" + quote(request.get_full_path())
            return redirect(doel)
        return self.get_response(request)
