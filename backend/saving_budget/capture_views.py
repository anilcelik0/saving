"""Quick entry by photo / voice: POST capture/ (photo or text) -> poll GET capture/<id>/ -> proposals."""

from django.conf import settings
from django.db import transaction as db_transaction
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from . import capture, plan
from .models import CaptureRequest
from .permissions import IsSavingUser
from .tasks import process_capture

MAX_TEXT = 1000


def _status(user) -> dict:
    return {"enabled": capture.enabled(), "allowed": capture.allowed(user),
            "limit": capture.limit(user), "remaining": capture.remaining(user), "plus": plan.is_plus(user)}


def _payload(req: CaptureRequest) -> dict:
    return {"id": str(req.pk), "source": req.source, "status": req.status, "error": req.error,
            "rows": req.result.get("rows", []), "note": req.result.get("note", ""), "text": req.text}


class CaptureView(APIView):
    """
    GET: is quick entry on for this user, monthly limit / remaining.
    POST multipart {image} or JSON {text, source: voice|text}: starts a read (202 + pending request).
    """

    permission_classes = [IsSavingUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response(_status(request.user))

    def post(self, request):
        user = request.user
        if not capture.enabled():
            raise ValidationError({"detail": "Fotoğraf ve sesle ekleme şu an kapalı.", "code": "capture_disabled"})
        if not capture.allowed(user):
            raise ValidationError({"detail": "Bu özellik Plus üyelere açık.", "code": "capture_not_allowed"})
        image = request.FILES.get("image")
        text = (request.data.get("text") or "").strip()
        if image is None and not text:
            raise ValidationError({"detail": "Bir fotoğraf ya da metin gönderin.", "code": "capture_empty"})
        if image is not None:
            if image.size > settings.CAPTURE_MAX_IMAGE_MB * 1024 * 1024:
                raise ValidationError({"detail": f"Fotoğraf en fazla {settings.CAPTURE_MAX_IMAGE_MB} MB olabilir.",
                                       "code": "capture_too_large"})
            head = image.read(16)
            image.seek(0)
            if not capture.image_ok(head):
                raise ValidationError({"detail": "Fotoğraf JPEG, PNG veya WEBP olmalı.", "code": "capture_bad_image"})
        elif len(text) > MAX_TEXT:
            raise ValidationError({"detail": f"Metin en fazla {MAX_TEXT} karakter olabilir.", "code": "capture_long"})
        with db_transaction.atomic():
            type(user).objects.select_for_update().filter(pk=user.pk).first()  # one request at a time per user
            capture.expire_stale(user)
            if capture.busy(user):
                raise ValidationError({"detail": "Önceki okuma sürüyor, birkaç saniye bekleyin.", "code": "capture_busy"})
            if capture.remaining(user) <= 0:
                detail = ("Bu ayki hakkınız doldu." if plan.is_plus(user)
                          else "Bu ayki ücretsiz hakkınız doldu. Plus ile ayda daha fazla ekleyebilirsiniz.")
                raise ValidationError({"detail": detail, "code": "capture_limit"})
            if image is not None:
                req = CaptureRequest(user=user, source=CaptureRequest.Source.PHOTO)
                req.image.save("photo.jpg", image, save=False)
            else:
                source = request.data.get("source")
                source = source if source in (CaptureRequest.Source.VOICE, CaptureRequest.Source.TEXT) else "text"
                req = CaptureRequest(user=user, source=source, text=text)
            req.save()
            db_transaction.on_commit(lambda: process_capture.delay(str(req.pk)))
        return Response({**_payload(req), **_status(user)}, status=202)


class CaptureDetailView(APIView):
    """GET capture/<id>/: pending | done (rows + note) | failed (error)."""

    permission_classes = [IsSavingUser]

    def get(self, request, pk):
        req = CaptureRequest.objects.filter(user=request.user, pk=pk).first()
        if req is None:
            raise NotFound()
        if req.status == CaptureRequest.Status.PENDING and req.created_at < capture.timezone.now() - capture.PENDING_TIMEOUT:
            capture.expire_stale(request.user)
            req.refresh_from_db()
        return Response({**_payload(req), "remaining": capture.remaining(request.user)})
