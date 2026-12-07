"""Authorization mixins and decorators enforcing strict workspace isolation."""
from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect


class WorkspaceRequiredMixin(LoginRequiredMixin):
    """
    Require an authenticated user with a completed BusinessProfile workspace.
    Automatically scopes single-object and queryset access to request.workspace.
    """

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        workspace = getattr(request, "workspace", None)
        if workspace is None or not workspace.onboarding_completed:
            messages.info(
                request,
                "Please complete your business profile setup to unlock your workspace.",
            )
            return redirect("workspace:onboarding")

        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.filter(workspace=self.request.workspace)


def workspace_required(view_func):
    """Decorator enforcing login and completed BusinessProfile workspace."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        workspace = getattr(request, "workspace", None)
        if workspace is None or not workspace.onboarding_completed:
            messages.info(
                request,
                "Please complete your business profile setup to unlock your workspace.",
            )
            return redirect("workspace:onboarding")
        return view_func(request, *args, **kwargs)

    return _wrapped
