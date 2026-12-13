from decimal import Decimal

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from saving_budget import plan
from saving_budget.models import Kind
from saving_budget.permissions import IsSavingUser
from saving_budget.serializers import TransactionSerializer
from saving_budget.views import _query_month

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.http import HttpResponse
from django.urls import reverse
from rest_framework.permissions import AllowAny
from django.db import transaction as db_transaction
from django.utils import timezone

from . import assistant
from .models import AssistantMessage
PLUS_ONLY = "Bu özellik Plus üyelere açık."


def _require_plus(user):
    if not plan.is_plus(user):
        raise ValidationError({"detail": PLUS_ONLY, "code": "plus_required"})


from .services import category_breakdown, category_transactions, monthly_trend, wealth_history
from .tasks import answer_assistant

PERIOD_MONTHS = (1, 3, 6, 12)


def _plain(value):
    """Decimals as strings (API convention for money), recursively."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _months(request, allowed=None, default=1, maximum=24):
    try:
        months = int(request.query_params.get("months", default))
    except ValueError:
        months = 0
    if (allowed and months not in allowed) or not 1 <= months <= maximum:
        options = ", ".join(map(str, allowed)) if allowed else f"1-{maximum}"
        raise ValidationError({"months": f"Ay sayısı şunlardan biri olmalı: {options}."})
    return months


def _kind(request):
    kind = request.query_params.get("kind", Kind.EXPENSE)
    if kind not in Kind.values:
        raise ValidationError({"kind": "Tür 'expense' veya 'income' olmalı."})
    return kind


class CategoryBreakdownView(APIView):
    """GET ?kind=expense|income&month=YYYY-MM (period end, default current)&months=1|3|6|12."""

    permission_classes = [IsSavingUser]

    def get(self, request):
        year, month = _query_month(request)
        data = category_breakdown(request.user, _kind(request), year, month, _months(request, PERIOD_MONTHS))
        return Response(_plain(data))


class CategoryTransactionsView(APIView):
    """GET ?category=<id>|none&kind=&month=&months= -> transactions behind one breakdown row."""

    permission_classes = [IsSavingUser]

    def get(self, request):
        year, month = _query_month(request)
        raw = request.query_params.get("category")
        if not raw:
            raise ValidationError({"category": "Kategori gerekli ('none' = kategorisiz)."})
        qs = category_transactions(request.user, _kind(request), None if raw == "none" else raw, year, month,
                                   _months(request, PERIOD_MONTHS))
        return Response(TransactionSerializer(qs, many=True, context={"request": request}).data)


class TrendView(APIView):
    """GET ?month=YYYY-MM (last month, default current)&months=3..24 (default 12)."""

    permission_classes = [IsSavingUser]

    def get(self, request):
        year, month = _query_month(request)
        return Response(_plain(monthly_trend(request.user, year, month, _months(request, default=12))))


class WealthView(APIView):
    """GET ?month=&months= (default 12) -> month-end net worth: cash + holdings + deposits, investment gain."""

    permission_classes = [IsSavingUser]

    def get(self, request):
        year, month = _query_month(request)
        return Response(_plain(wealth_history(request.user, year, month, _months(request, default=12))))


# ---------------------------------------------------------------- monthly summary assistant
STALE_PENDING = timedelta(minutes=3)


def _message(m: AssistantMessage) -> dict:
    return {"id": m.id, "role": m.role, "text": m.text, "status": m.status, "suggestions": m.suggestions,
            "created_at": m.created_at}


class AssistantView(APIView):
    """
    GET ?month=YYYY-MM -> the month's chat (messages, follow-up suggestions, monthly limit, months with chats).
    POST {month, text} -> the question + a pending answer (filled by a task; poll GET until it is not pending).
    """

    permission_classes = [IsSavingUser]

    def _state(self, request, month_key):
        user = request.user
        AssistantMessage.objects.filter(user=user, status=AssistantMessage.Status.PENDING,
                                        created_at__lt=timezone.now() - STALE_PENDING).update(
            status=AssistantMessage.Status.FAILED, error="timeout",
            text="Şu an cevap veremedim. Biraz sonra tekrar deneyin; bu soru hakkınızdan düşmedi.")
        messages = list(AssistantMessage.objects.filter(user=user, month=month_key))
        answered = [m for m in messages if m.role == AssistantMessage.Role.ASSISTANT and m.status == "done"]
        suggestions = (answered[-1].suggestions if answered and answered[-1].suggestions else assistant.STARTERS)
        used = assistant.used_this_month(user)
        limit = settings.SUMMARY_AI_MONTHLY_LIMIT
        return {"enabled": assistant.enabled(), "allowed": plan.is_plus(user), "month": month_key, "limit": limit, "used": used,
                "remaining": max(limit - used, 0), "messages": [_message(m) for m in messages],
                "suggestions": suggestions, "threads": assistant.threads(user)}

    def get(self, request):
        year, month = _query_month(request)
        return Response(_plain(self._state(request, f"{year:04d}-{month:02d}")))

    def post(self, request):
        raw = str(request.data.get("month") or "")
        try:
            year, month = (int(p) for p in raw.split("-"))
            if not 1 <= month <= 12:
                raise ValueError
        except ValueError:
            raise ValidationError({"month": "Ay YYYY-AA formatında olmalı."})
        text = str(request.data.get("text") or "").strip()
        if not text:
            raise ValidationError({"text": "Bir soru yazın."})
        if len(text) > 500:
            raise ValidationError({"text": "Soru en fazla 500 karakter olabilir."})
        if not assistant.enabled():
            raise ValidationError({"detail": "Asistan şu an kullanılamıyor."}, code="assistant_disabled")
        _require_plus(request.user)
        user, key = request.user, f"{year:04d}-{month:02d}"
        with db_transaction.atomic():
            type(user).objects.select_for_update().filter(pk=user.pk).exists()
            if AssistantMessage.objects.filter(user=user, status=AssistantMessage.Status.PENDING,
                                               created_at__gte=timezone.now() - STALE_PENDING).exists():
                raise ValidationError({"detail": "Önceki sorunun cevabı bekleniyor."}, code="assistant_busy")
            if assistant.used_this_month(user) >= settings.SUMMARY_AI_MONTHLY_LIMIT:
                raise ValidationError({"detail": "Bu ayki asistan hakkınız doldu. Gelecek ay yenilenir."},
                                      code="assistant_limit")
            AssistantMessage.objects.create(user=user, month=key, role=AssistantMessage.Role.USER, text=text)
            pending = AssistantMessage.objects.create(user=user, month=key, role=AssistantMessage.Role.ASSISTANT,
                                                      status=AssistantMessage.Status.PENDING)
            db_transaction.on_commit(lambda: answer_assistant.delay(str(pending.pk)))
        return Response(_plain(self._state(request, key)), status=201)


# ---------------------------------------------------------------- monthly summary PDF
PDF_SALT = "saving-summary-pdf"
PDF_LINK_SECONDS = 600


class SummaryPdfLinkView(APIView):
    """GET ?month=YYYY-MM -> {"url"}: a signed link (10 minutes) the phone opens in the browser to download the PDF."""

    permission_classes = [IsSavingUser]

    def get(self, request):
        _require_plus(request.user)
        year, month = _query_month(request)
        token = signing.TimestampSigner(salt=PDF_SALT).sign(f"{request.user.pk}:{year:04d}-{month:02d}")
        url = request.build_absolute_uri(reverse("report-summary-pdf")) + "?token=" + token
        return Response({"url": url, "expires_in": PDF_LINK_SECONDS})


class SummaryPdfView(APIView):
    """GET ?token=... (from SummaryPdfLinkView) -> application/pdf. The token is the only credential."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from .pdf import render_summary_pdf  # reportlab only loads when a PDF is asked for

        try:
            payload = signing.TimestampSigner(salt=PDF_SALT).unsign(request.query_params.get("token", ""),
                                                                    max_age=PDF_LINK_SECONDS)
            user_pk, key = payload.split(":")
            year, month = (int(part) for part in key.split("-"))
            user = get_user_model().objects.get(pk=user_pk, is_active=True, app__slug="saving")
        except (signing.BadSignature, ValueError, get_user_model().DoesNotExist):
            return HttpResponse("Bağlantının süresi dolmuş. Uygulamadan yeniden açın.", status=403,
                                content_type="text/plain; charset=utf-8")
        response = HttpResponse(render_summary_pdf(user, year, month), content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="butce-defteri-{key}.pdf"'
        response["Cache-Control"] = "no-store"
        return response
