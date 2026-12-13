from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from core.base_models import BaseModel

MONEY = {"max_digits": 14, "decimal_places": 2}
POSITIVE = MinValueValidator(Decimal("0.01"))


class Kind(models.TextChoices):
    INCOME = "income", "Gelir"
    EXPENSE = "expense", "Gider"


class OwnedModel(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")

    class Meta:
        abstract = True


class Category(OwnedModel):
    name = models.CharField(max_length=50)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    icon = models.CharField(max_length=30, blank=True)
    color = models.CharField(max_length=7, blank=True)  # "#RRGGBB"
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"), "user", "kind", name="uniq_category_name_per_user_kind"
            ),
        ]

    def __str__(self):
        return self.name


class Account(OwnedModel):
    """
    Balance = opening_balance + paid income - paid expense (computed, never stored).
    No credit card type: card spending is an expense on the related bank account.
    """

    class AccountType(models.TextChoices):
        BANK = "bank", "Banka"
        CASH = "cash", "Nakit"

    name = models.CharField(max_length=50)
    account_type = models.CharField(max_length=20, choices=AccountType.choices, default=AccountType.BANK)
    opening_balance = models.DecimalField(**MONEY, default=Decimal("0"))
    # Credit card statement cut-off day (1-31) of the card linked to this account. Card transactions are
    # counted in monthly summaries by statement cycle: day=15 -> Jan 16..Feb 15 belongs to February.
    statement_day = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(31)]
    )
    card_name = models.CharField(max_length=60, blank=True)  # e.g. "Enpara Kredi Kartı" (bank name only, editable)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Series(OwnedModel):
    """
    Internal repeat rule that groups and generates Transactions (never shown as a separate screen).
    Installment: all occurrences generated at creation.
    Recurring: generated ~12 months ahead; a daily task extends open-ended series.
    Template fields (kind..note) are used for occurrences generated later.
    """

    class SeriesType(models.TextChoices):
        RECURRING = "recurring", "Düzenli"
        INSTALLMENT = "installment", "Taksitli"

    class Frequency(models.TextChoices):
        WEEKLY = "weekly", "Haftalık"
        MONTHLY = "monthly", "Aylık"
        YEARLY = "yearly", "Yıllık"

    series_type = models.CharField(max_length=12, choices=SeriesType.choices)
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.MONTHLY)
    interval = models.PositiveSmallIntegerField(default=1)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    installment_count = models.PositiveSmallIntegerField(null=True, blank=True)
    total_amount = models.DecimalField(**MONEY, null=True, blank=True)
    is_active = models.BooleanField(default=True)  # False = stopped, no more generation
    generated_count = models.PositiveSmallIntegerField(default=0)
    generated_until = models.DateField(null=True, blank=True)  # date of the last generated occurrence

    # template for future occurrences
    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField(**MONEY)
    description = models.CharField(max_length=255)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    auto_pay = models.BooleanField(default=False)
    is_card = models.BooleanField(default=False)
    note = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "series"
        indexes = [models.Index(fields=["series_type", "is_active", "generated_until"])]

    def __str__(self):
        return self.description


class Transaction(OwnedModel):
    """
    The single money-movement model. `date` = when it happens (due date for future ones).
    Only PAID transactions affect balances; PENDING ones are planned/upcoming (overdue if date < today).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        PAID = "paid", "Ödendi"
        CANCELLED = "cancelled", "İptal edildi"  # refunded / skipped: kept for history, ignored in totals

    class Source(models.TextChoices):
        MANUAL = "manual", "Manuel"
        STATEMENT = "statement", "Ekstre"
        INVESTMENT = "investment", "Yatırım"  # mirrors an investment movement (saving_invest)

    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField(**MONEY, validators=[POSITIVE])
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PAID)
    paid_on = models.DateField(null=True, blank=True)
    auto_pay = models.BooleanField(default=False)
    # Paid by the account's credit card: monthly summaries use the card statement cycle instead of the calendar month.
    is_card = models.BooleanField(default=False)
    # False for history-only imports (old statements uploaded for reports): counted in summaries, not in balances.
    in_balance = models.BooleanField(default=True)
    # Card transactions imported from a statement: that statement's cut-off date. Cycle grouping uses it, so a
    # purchase the bank billed in a later statement (e.g. made on the cut-off day) is counted where the bank put it.
    cycle_end = models.DateField(null=True, blank=True)
    description = models.CharField(max_length=255, blank=True)
    note = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL)
    series = models.ForeignKey(Series, on_delete=models.SET_NULL, null=True, blank=True, related_name="transactions")
    sequence = models.PositiveSmallIntegerField(null=True, blank=True)  # n-th occurrence in series
    external_key = models.CharField(max_length=80, blank=True, db_index=True)  # statement dedupe key

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [
            models.Index(fields=["user", "-date"]),
            models.Index(fields=["user", "status", "date"]),
            models.Index(fields=["status", "auto_pay", "date"]),
            models.Index(fields=["account", "status", "kind"]),
        ]

    def __str__(self):
        return f"{self.date} {self.kind} {self.amount} ({self.status})"


def statement_upload_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"statements/{instance.user_id}/{instance.id}.{ext}"


def private_storage():
    from django.core.files.storage import storages

    return storages["private"]


class StatementReadLog(BaseModel):
    """
    One statement read by the engine, kept for reading quality per bank / layout / engine version
    (admin "Ekstre okuma kalitesi"). No user, no file name, no text: it outlives the statement record
    (deleted after import by default) and account deletion, so it must never hold personal data.
    """

    bank = models.CharField(max_length=30, blank=True)
    statement_type = models.CharField(max_length=10, blank=True)
    file_type = models.CharField(max_length=5)  # pdf | xlsx
    engine_version = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=10)  # ready | failed
    error = models.CharField(max_length=255, blank=True)
    is_generic = models.BooleanField(default=False)
    check_status = models.CharField(max_length=10, blank=True)
    checks = models.JSONField(default=list, blank=True)  # ["balance:ok", "charges:fail", ...]
    line_count = models.PositiveIntegerField(default=0)
    flagged_count = models.PositiveIntegerField(default=0)  # lines with a warning flag
    # filled when the user confirms: what the user changed in the preview (the reader's mistakes, roughly)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    action_changes = models.PositiveIntegerField(default=0)  # included/excluded differently than suggested
    category_changes = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.bank or '?'} {self.statement_type} {self.file_type} {self.check_status or self.status}"


class StatementImport(OwnedModel):
    """
    An uploaded bank statement. Parsed asynchronously into StatementLines (preview),
    reviewed by the user, then confirmed into Transactions. The file is deleted after parsing.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Sırada"
        PARSING = "parsing", "Okunuyor"
        READY = "ready", "Önizleme hazır"
        FAILED = "failed", "Hata"
        IMPORTED = "imported", "Aktarıldı"

    class StatementType(models.TextChoices):
        ACCOUNT = "account", "Hesap ekstresi"
        CARD = "card", "Kredi kartı ekstresi"

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="statements")
    file = models.FileField(upload_to=statement_upload_path, storage=private_storage, blank=True)
    original_name = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=255, blank=True)
    bank = models.CharField(max_length=30, blank=True)  # bank slug, e.g. "vakifbank"
    is_generic = models.BooleanField(default=False)  # read by the fallback parser -> user should double-check
    # History-only upload (e.g. old statements for reports): transactions don't affect account balances.
    exclude_from_balance = models.BooleanField(default=False)
    statement_type = models.CharField(max_length=10, choices=StatementType.choices, blank=True)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    closing_balance = models.DecimalField(**MONEY, null=True, blank=True)  # account statements
    imported_count = models.PositiveIntegerField(default=0)
    matched_count = models.PositiveIntegerField(default=0)
    cancelled_count = models.PositiveIntegerField(default=0)  # purchases cancelled by refunds
    # reader's self-check against the statement's own totals: "ok" | "mismatch" | "unknown" (+ message for the user)
    check_status = models.CharField(max_length=10, blank=True)
    check_message = models.CharField(max_length=255, blank=True)
    # every check made: [{"code", "label", "expected", "actual", "ok"}] (amounts as strings)
    check_details = models.JSONField(default=list, blank=True)
    read_log = models.OneToOneField(StatementReadLog, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="statement")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.original_name


class StatementLine(BaseModel):
    class Action(models.TextChoices):
        IMPORT = "import", "Yeni kayıt olarak aktar"
        MATCH = "match", "Bekleyen kayıtla eşleştir"
        REFUND = "refund", "İlgili harcamayı iptal et (iade)"
        SKIP = "skip", "Aktarma"

    class SkipReason(models.TextChoices):
        NONE = "", "-"
        DUPLICATE = "duplicate", "Daha önce aktarılmış"
        CARD_PAYMENT = "card_payment", "Kredi kartı borç ödemesi"
        TRANSFER = "transfer", "Kendi hesabına virman"
        INVESTMENT = "investment", "Yatırım / mevduat hareketi"
        USER = "user", "Kullanıcı seçimi"

    statement = models.ForeignKey(StatementImport, on_delete=models.CASCADE, related_name="lines")
    line_no = models.PositiveIntegerField()
    date = models.DateField()
    description = models.CharField(max_length=255)
    raw_text = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    amount = models.DecimalField(**MONEY, validators=[POSITIVE])
    installment = models.CharField(max_length=30, blank=True)  # e.g. "1/3", "kalan 2"
    external_key = models.CharField(max_length=80)
    action = models.CharField(max_length=10, choices=Action.choices, default=Action.IMPORT)
    skip_reason = models.CharField(max_length=15, choices=SkipReason.choices, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    # reader's notes for the user: [{"code", "level": "info"|"warn", "text"}] (statements/base.py ParsedLine.flags)
    flags = models.JSONField(default=list, blank=True)
    # what the reader suggested; differences after the review are counted in StatementReadLog
    suggested_action = models.CharField(max_length=10, blank=True)
    suggested_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True,
                                           related_name="+")
    matched_transaction = models.ForeignKey(
        Transaction, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )  # action=match: pending candidate; action=refund: existing paid purchase to cancel
    refund_target_line = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )  # action=refund: purchase line in the same statement to cancel
    result_transaction = models.ForeignKey(
        Transaction, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )  # created/updated/cancelled on confirm

    class Meta:
        ordering = ["line_no"]


class MerchantCategoryRule(OwnedModel):
    """Learned from the user's category choices: merchant key -> category (applied before built-in rules)."""

    kind = models.CharField(max_length=10, choices=Kind.choices)
    merchant_key = models.CharField(max_length=60)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="merchant_rules")
    hits = models.PositiveIntegerField(default=0)  # times applied to statement lines

    class Meta:
        ordering = ["merchant_key"]
        constraints = [
            models.UniqueConstraint(fields=["user", "kind", "merchant_key"], name="uniq_merchant_rule_per_user_kind"),
        ]

    def __str__(self):
        return f"{self.merchant_key} -> {self.category}"


class StatementAIRead(BaseModel):
    """
    A statement the engine could not verify, read again by Claude on the statement worker (worker/, the user's
    PC) and kept as learning data for the engine: masked input, what the engine read, what Claude read, both
    checked against the statement's own totals, and Claude's analysis of where the engine went wrong.
    No user and no file name; `statement` is cleared when the statement record goes. `unmask` (pseudonym ->
    original name) is only needed until the read is applied and is emptied then.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Sırada"
        WORKING = "working", "İşçide"
        DONE = "done", "Bitti"
        FAILED = "failed", "Hata"
        EXPIRED = "expired", "Süresi doldu"

    class Outcome(models.TextChoices):
        NONE = "", "-"
        ADOPTED = "adopted", "Claude okuması kullanıldı"
        ENGINE_KEPT = "engine_kept", "Motorun okuması kaldı"
        NOT_READ = "not_read", "Okunamadı"

    statement = models.OneToOneField(StatementImport, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="ai_read")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    reason = models.CharField(max_length=10)  # engine check_status (mismatch | unknown) or "failed"
    bank = models.CharField(max_length=30, blank=True)
    statement_type = models.CharField(max_length=10, blank=True)
    file_type = models.CharField(max_length=5)
    engine_version = models.CharField(max_length=20, blank=True)
    masked_input = models.JSONField()  # engine input with personal data masked: {"type", "data"} (sample fixture)
    unmask = models.JSONField(default=dict, blank=True)
    engine_result = models.JSONField(default=dict, blank=True)  # samples.summarize() or {"error": ...}
    claude_output = models.JSONField(null=True, blank=True)  # raw structured answer
    claude_result = models.JSONField(default=dict, blank=True)  # samples.summarize() of the checked read
    claude_check_status = models.CharField(max_length=10, blank=True)
    outcome = models.CharField(max_length=12, choices=Outcome.choices, blank=True)
    error = models.CharField(max_length=255, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    lease_until = models.DateTimeField(null=True, blank=True)
    worker = models.CharField(max_length=40, blank=True)
    model = models.CharField(max_length=40, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    # second job on the worker: why the engine read differently (report for improving the engine)
    analysis_status = models.CharField(max_length=10, choices=Status.choices, blank=True)
    analysis = models.JSONField(null=True, blank=True)
    analysis_lease_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"]), models.Index(fields=["analysis_status"])]

    def __str__(self):
        return f"{self.bank or '?'} {self.statement_type} {self.reason} -> {self.outcome or self.status}"


def capture_upload_path(instance, filename):
    return f"captures/{instance.user_id}/{instance.pk}.jpg"


class CaptureRequest(OwnedModel):
    """
    Quick entry: a photo (receipt, invoice, a bank app screen) or a spoken / typed sentence that Claude turns into
    proposed transactions. The user reviews them on the phone and saves the ones they keep through the normal
    transaction API. The photo is deleted as soon as it has been read.
    """

    class Source(models.TextChoices):
        PHOTO = "photo", "Fotoğraf"
        VOICE = "voice", "Ses"
        TEXT = "text", "Yazı"

    class Status(models.TextChoices):
        PENDING = "pending", "Bekliyor"
        DONE = "done", "Tamam"
        FAILED = "failed", "Hata"

    source = models.CharField(max_length=10, choices=Source.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    text = models.TextField(blank=True)  # voice / text input
    image = models.FileField(upload_to=capture_upload_path, storage=private_storage, blank=True)
    result = models.JSONField(default=dict, blank=True)  # {"rows": [...], "note": ""}
    error = models.CharField(max_length=255, blank=True)
    model = models.CharField(max_length=40, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "status", "created_at"])]

    def __str__(self):
        return f"{self.get_source_display()} {self.status}"


class StatementAIUsage(OwnedModel):
    """Claude statement reads per user and month (the plan's quota). Kept apart from StatementAIRead, which has
    no user by design, so deleting a statement does not give the read back."""

    month = models.CharField(max_length=7)  # "YYYY-MM"
    reads = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "month"], name="uniq_statement_ai_usage_month")]

    def __str__(self):
        return f"{self.month}: {self.reads}"
