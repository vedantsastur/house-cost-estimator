"""
Account views: registration, login, logout, profile.
"""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, UpdateView

from .forms import BootstrapAuthenticationForm, ProfileForm, RegisterForm
from .models import Profile


class RegisterView(CreateView):
    """Create user account and log in."""

    model = User
    form_class = RegisterForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("estimator:dashboard")

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        messages.success(self.request, _("Account created. Welcome!"))
        return response


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = BootstrapAuthenticationForm


class AccountLogoutView(LogoutView):
    next_page = reverse_lazy("core:home")


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Edit profile (User + Profile)."""

    model = Profile
    form_class = ProfileForm
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user.profile

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, _("Profile saved."))
        return super().form_valid(form)
