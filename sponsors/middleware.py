from django.shortcuts import redirect
from django.urls import reverse

OPEN_PREFIXES = ("/inloggen/", "/static/", "/beheer/login/")


class LoginVerplichtMiddleware:
    """Alles in het CRM vereist een login (behalve het inlogscherm)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and not request.path.startswith(OPEN_PREFIXES):
            return redirect(f"{reverse('login')}?next={request.get_full_path()}")
        return self.get_response(request)
