from celery import shared_task

from .models import AssistantMessage


@shared_task
def answer_assistant(message_id):
    from .assistant import answer

    message = AssistantMessage.objects.filter(pk=message_id, status=AssistantMessage.Status.PENDING).first()
    if message is not None:
        answer(message)
