from __future__ import annotations

import hashlib

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeDoneView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from accounts.forms import (
    AccountProfileForm,
    SignUpForm,
    StyledAuthenticationForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
from core.utils import record_audit_log


def _client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _login_throttle_key(request, username: str) -> str:
    raw = f"{_client_ip(request)}:{username.strip().lower()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"auth_login_attempts:{digest}"


def signup_view(request):
    """Register a new user account and guide them into onboarding."""
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(
                request,
                "Your account is ready. Complete your business profile to get started.",
            )
            return redirect("workspace:onboarding")
    else:
        form = SignUpForm()

    return render(request, "accounts/signup.html", {"form": form})


class ThrottledLoginView(LoginView):
    """Login view with basic per-IP+username throttling against brute-force attempts."""

    template_name = "accounts/login.html"
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "")
        key = _login_throttle_key(request, username)
        max_attempts = getattr(settings, "LOGIN_RATE_LIMIT_ATTEMPTS", 5)
        window = getattr(settings, "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300)

        attempts = cache.get(key, 0)
        if attempts >= max_attempts:
            form = self.get_form()
            form.add_error(
                None,
                "Too many sign-in attempts. Please wait a few minutes before trying again.",
            )
            return self.render_to_response(
                self.get_context_data(form=form),
                status=429,
            )

        response = super().post(request, *args, **kwargs)
        if request.user.is_authenticated:
            cache.delete(key)
        else:
            cache.set(key, attempts + 1, timeout=window)
        return response


class SafeLogoutView(LogoutView):
    """POST-only logout view."""

    http_method_names = ["post", "options"]
    next_page = reverse_lazy("core:home")


class AccountPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class AccountPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class AccountPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class AccountPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


class AccountPasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change_form.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:password_change_done")


class AccountPasswordChangeDoneView(PasswordChangeDoneView):
    template_name = "accounts/password_change_done.html"


@login_required
def account_settings_view(request):
    """Allow users to review and update their personal account details."""
    if request.method == "POST":
        form = AccountProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            record_audit_log(
                getattr(request, "workspace", None),
                request.user,
                "account.updated",
                "Updated user account details.",
                target_type="User",
                target_id=request.user.pk,
            )
            messages.success(request, "Account details updated.")
            return redirect("accounts:settings")
    else:
        form = AccountProfileForm(instance=request.user)

    return render(
        request,
        "accounts/account_settings.html",
        {"form": form},
    )
