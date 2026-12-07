"""Middleware for workspace timezone activation and HTTP security headers."""
from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone


class WorkspaceContextMiddleware:
    """Attach the authenticated user's BusinessProfile and activate its timezone."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.workspace = None
        activated_tz = False

        if getattr(request, "user", None) and request.user.is_authenticated:
            from workspace.models import BusinessProfile

            workspace = (
                BusinessProfile.objects.filter(owner=request.user).first()
            )
            request.workspace = workspace
            if workspace and workspace.timezone:
                try:
                    timezone.activate(ZoneInfo(workspace.timezone))
                    activated_tz = True
                except ZoneInfoNotFoundError:
                    timezone.deactivate()

        try:
            response = self.get_response(request)
        finally:
            if activated_tz:
                timezone.deactivate()

        return response


class SecurityHeadersMiddleware:
    """Apply conservative Content-Security-Policy and Permissions-Policy headers."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if "Content-Security-Policy" not in response:
            response["Content-Security-Policy"] = (
                "default-src 'self'; "
                "img-src 'self' data: blob:; "
                "style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; "
                "font-src 'self'; "
                "form-action 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self';"
            )
        if "Permissions-Policy" not in response:
            response["Permissions-Policy"] = (
                "camera=(), microphone=(), geolocation=()"
            )
        return response
