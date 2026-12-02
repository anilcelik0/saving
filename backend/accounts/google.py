"""
Sign in with Google (shared): the client gets a Google ID token (Android Credential Manager, audience = the app's
Web client id in GOOGLE_OAUTH_CLIENT_IDS) and posts it; the server verifies it with Google's public keys (no secret)
and logs in, links or creates the app-scoped account. Apps without a configured client id are refused (Saving keeps
its behavior until it adopts this).
"""

import re
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import update_last_login
from django.db import transaction
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from rest_framework import status
from rest_framework.exceptions import APIException, AuthenticationFailed

from . import legal, lifecycle
from .models import ClientApp, ExternalIdentity

User = get_user_model()
ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Bu Google hesabı bağlanamadı."
    default_code = "google_conflict"


def client_id(app: ClientApp) -> str | None:
    return settings.GOOGLE_OAUTH_CLIENT_IDS.get(app.slug)


def verify(app: ClientApp, token: str) -> dict:
    """The token's claims after Google's signature, audience, issuer, expiry and verified-email checks."""
    audience = client_id(app)
    if not audience:
        raise GoogleConflict("Bu uygulamada Google ile giriş yok.", code="google_not_configured")
    try:
        claims = id_token.verify_oauth2_token(token, google_requests.Request(), audience)
    except ValueError:
        raise AuthenticationFailed("Google oturumu doğrulanamadı.", code="google_invalid") from None
    if claims.get("iss") not in ISSUERS or not claims.get("sub"):
        raise AuthenticationFailed("Google oturumu doğrulanamadı.", code="google_invalid")
    if not claims.get("email") or not claims.get("email_verified"):
        raise AuthenticationFailed("Google hesabının e-postası doğrulanmamış.", code="google_email_unverified")
    return claims


def _username(app: ClientApp, email: str) -> str:
    """From the email's local part (a-z0-9_.-, 3-30); a short random suffix when taken."""
    base = re.sub(r"[^a-z0-9_.-]", "", email.split("@", 1)[0].lower())[:22] or "oyuncu"
    base = base if len(base) >= 3 else f"{base}-{secrets.token_hex(2)}"
    if base.startswith("guest-"):
        base = base.removeprefix("guest-") or "oyuncu"
    name = base
    while User.objects.filter(app=app, username=name).exists():
        name = f"{base}-{secrets.token_hex(3)}"
    return name


def _link(user, app: ClientApp, claims: dict) -> ExternalIdentity:
    if ExternalIdentity.objects.filter(user=user, provider=ExternalIdentity.Provider.GOOGLE).exclude(
            subject=claims["sub"]).exists():
        raise GoogleConflict("Bu hesaba başka bir Google hesabı bağlı.", code="google_other_linked")
    identity, _ = ExternalIdentity.objects.get_or_create(
        app=app, provider=ExternalIdentity.Provider.GOOGLE, subject=claims["sub"],
        defaults={"user": user, "email": claims["email"].lower()})
    return identity


@transaction.atomic
def sign_in(app: ClientApp, claims: dict, current_user=None, accepted_documents=None, request=None):
    """
    Returns (user, outcome): "login" (known Google account), "linked" (added to the signed-in account or to the
    account with this email), "claimed" (the signed-in guest became this Google account: same row, same data) or
    "created" (new account; needs the required legal documents in accepted_documents, else 400 by the caller).
    """
    email = claims["email"].lower()
    current = current_user if current_user is not None and current_user.app_id == app.pk else None
    identity = (ExternalIdentity.objects.select_related("user")
                .filter(app=app, provider=ExternalIdentity.Provider.GOOGLE, subject=claims["sub"]).first())
    if identity is not None:
        user, outcome = identity.user, "login"
    elif current is not None and current.is_guest:
        owner = User.objects.filter(app=app, email=email).exclude(pk=current.pk).first()
        if owner is not None:  # this email already has an account: sign in to it (the guest stays behind)
            _link(owner, app, claims)
            user, outcome = owner, "linked"
        else:
            current.email, current.is_guest = email, False
            current.username = _username(app, email)
            current.set_unusable_password()  # the device's guest password no longer logs in
            current.save(update_fields=["email", "is_guest", "username", "password"])
            _link(current, app, claims)
            lifecycle.revoke_sessions(current)
            user, outcome = current, "claimed"
    elif current is not None:
        _link(current, app, claims)
        user, outcome = current, "linked"
    else:
        owner = User.objects.filter(app=app, email=email).first()
        if owner is not None:
            _link(owner, app, claims)
            user, outcome = owner, "linked"
        else:
            if accepted_documents is None:
                raise GoogleConflict("Hesap açmak için metinleri onayla.", code="consent_required")
            user = User.objects.create_user(_username(app, email), email, None, app=app,
                                            first_name=(claims.get("given_name") or "")[:150],
                                            last_name=(claims.get("family_name") or "")[:150])
            legal.record_acceptances(user, accepted_documents, request)
            _link(user, app, claims)
            outcome = "created"
    if not user.is_active:
        raise AuthenticationFailed("Bu hesap kullanılamıyor.", code="user_inactive")
    update_last_login(None, user)
    return user, outcome


def confirms(user, token: str) -> bool:
    """A fresh Google ID token of the user's linked Google account (confirms freeze / delete without a password)."""
    if not user.app_id or not token:
        return False
    try:
        claims = verify(user.app, token)
    except (AuthenticationFailed, GoogleConflict):
        return False
    return ExternalIdentity.objects.filter(user=user, provider=ExternalIdentity.Provider.GOOGLE,
                                           subject=claims["sub"]).exists()
