"""
Public pages: landing and theme toggle.
"""

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views import View
from django.views.generic import TemplateView


class HomeView(TemplateView):
    """Marketing / landing page."""

    template_name = "core/home.html"


class ToggleThemeView(View):
    """
    Toggle dark/light theme stored in session.
    Expects POST with next redirect (optional).
    """

    def post(self, request, *args, **kwargs):
        current = request.session.get("theme", "light")
        request.session["theme"] = "dark" if current == "light" else "light"
        messages.info(request, _("Theme updated."))
        nxt = request.POST.get("next")
        # Same-origin relative redirect only (open redirect safe).
        if nxt and nxt.startswith("/") and not nxt.startswith("//"):
            return redirect(nxt)
        return redirect(reverse_lazy("core:home"))
