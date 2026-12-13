from django.conf import settings
from django.db import models

from core.base_models import BaseModel


class AssistantMessage(BaseModel):
    """
    One message of the monthly summary assistant chat (one thread per user and summary month). The assistant's
    answer is filled by a Celery task (status pending -> done / failed); only answered questions count to the limit.
    """

    class Role(models.TextChoices):
        USER = "user", "Kullanıcı"
        ASSISTANT = "assistant", "Asistan"

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        DONE = "done", "Tamam"
        FAILED = "failed", "Hata"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    month = models.CharField(max_length=7)  # "YYYY-MM" of the summary the chat is about
    role = models.CharField(max_length=10, choices=Role.choices)
    text = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DONE)
    suggestions = models.JSONField(default=list, blank=True)  # follow-up questions offered under an answer
    error = models.CharField(max_length=300, blank=True)
    model = models.CharField(max_length=60, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["user", "month", "created_at"]), models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"{self.user} {self.month} {self.role}: {self.text[:40]}"
