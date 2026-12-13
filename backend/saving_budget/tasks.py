import logging

from celery import shared_task

from .services import extend_series, settle_auto_pay

logger = logging.getLogger(__name__)


@shared_task
def parse_statement_task(statement_id):
    """Parse an uploaded statement into preview lines."""
    from .statement_services import parse_statement

    parse_statement(statement_id)


@shared_task
def daily_budget_maintenance():
    """Daily: mark due auto-pay transactions as paid, then top up open-ended recurring series (12 months ahead)."""
    from .statement_services import cleanup_stale_statement_files

    paid = settle_auto_pay()
    generated = extend_series()
    stale = cleanup_stale_statement_files()
    logger.info("Budget maintenance: %s auto-paid, %s generated, %s stale statement file(s) removed.", paid, generated, stale)
    return {"auto_paid": paid, "generated": generated, "stale_files_removed": stale}


@shared_task
def expire_ai_read(job_id):
    """No worker answer in time: the engine's read stays (statement leaves "parsing")."""
    from .ai_reads import expire

    expire(job_id)


@shared_task
def read_statement_api(job_id, kind="read"):
    """API mode: Claude API reads (or analyses) a queued statement job instead of the PC worker."""
    from .ai_reads import run_api_job

    return run_api_job(job_id, kind)


@shared_task
def process_capture(request_id):
    """Quick entry: Claude turns a photo / sentence into proposed transactions."""
    from .capture import process
    from .models import CaptureRequest

    req = CaptureRequest.objects.select_related("user").filter(pk=request_id).first()
    if req:
        process(req)


@shared_task
def purge_ai_reads():
    """Nightly: Claude read learning data older than STATEMENT_AI_RETENTION_DAYS."""
    from .ai_reads import purge_old

    return purge_old()
