from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from core.serializers import OwnedPrimaryKeyRelatedField
from saving_budget.models import Account

from .models import Asset, AssetPrice, Deposit, Fund, FundEntry, ManualEntry, ManualInvestment, Trade
from .services import (
    change_pct, default_maturity_amount, deposit_value, find_overdraw, fund_state, held_in_fund, holding_quantity,
    manual_state, qty_text, sync_deposit_open, sync_fund_entry, sync_manual_entry, sync_trade_entry,
)


def _not_future(value):
    if value > timezone.localdate():
        raise serializers.ValidationError("İleri tarih girilemez.")
    return value


def _positive(value):
    if value is not None and value <= 0:
        raise serializers.ValidationError("Değer sıfırdan büyük olmalı.")
    return value


def _account_field():
    return OwnedPrimaryKeyRelatedField(queryset=Account.objects.filter(is_archived=False), required=False,
                                       allow_null=True)


class AssetPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetPrice
        fields = ["date", "buy", "sell", "source_time"]


class AssetSerializer(serializers.ModelSerializer):
    """Catalog row + latest price; `prices` context = {asset_id: (latest, previous)} from services.latest_prices."""

    price = serializers.SerializerMethodField()
    change_pct = serializers.SerializerMethodField()

    class Meta:
        model = Asset
        fields = ["id", "code", "name", "asset_type", "unit", "quantity_decimals", "price", "change_pct"]

    def _prices(self, obj):
        return self.context.get("prices", {}).get(obj.pk, (None, None))

    def get_price(self, obj):
        latest = self._prices(obj)[0]
        return AssetPriceSerializer(latest).data if latest else None

    def get_change_pct(self, obj):
        value = change_pct(*self._prices(obj))
        return str(value) if value is not None else None


class AssetBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = ["code", "name", "asset_type", "unit", "quantity_decimals"]


class TradeSerializer(serializers.ModelSerializer):
    """
    `asset` = asset code (e.g. "GOLD_GRAM").
    buy: quantity + unit_price; with `account` the total is written to the budget as an expense of that account.
    reduce: quantity only; optional `proceeds` (TRY) + `account` -> income to that account. Never below zero held.
    """

    asset = serializers.SlugRelatedField(slug_field="code", queryset=Asset.objects.filter(is_active=True))
    asset_info = AssetBriefSerializer(source="asset", read_only=True)
    account = _account_field()
    total = serializers.SerializerMethodField()

    class Meta:
        model = Trade
        fields = ["id", "asset", "asset_info", "side", "quantity", "unit_price", "proceeds", "total", "date", "note",
                  "account", "budget_entry", "created_at"]
        read_only_fields = ["budget_entry", "created_at"]
        extra_kwargs = {"unit_price": {"required": False}, "proceeds": {"required": False}}

    def get_total(self, obj):
        if obj.side == Trade.Side.BUY:
            return str((obj.quantity * obj.unit_price).quantize(Decimal("0.01")))
        return str(obj.proceeds) if obj.proceeds is not None else None

    validate_quantity = staticmethod(_positive)
    validate_unit_price = staticmethod(_positive)
    validate_proceeds = staticmethod(_positive)
    validate_date = staticmethod(_not_future)

    def validate(self, attrs):
        instance = self.instance
        value = lambda name: attrs.get(name, getattr(instance, name, None))  # noqa: E731
        asset, side, quantity, trade_date = value("asset"), value("side"), value("quantity"), value("date")

        if side == Trade.Side.BUY:
            if not value("unit_price"):
                raise serializers.ValidationError({"unit_price": "Alış için birim fiyat girin."})
            attrs["proceeds"] = None
        else:
            attrs["unit_price"] = None
            if value("proceeds") and not value("account"):
                raise serializers.ValidationError({"account": "TL tutarın ekleneceği hesabı seçin."})
            if value("account") and not value("proceeds"):
                raise serializers.ValidationError({"proceeds": "Hesaba eklenecek TL tutarını girin."})

        if -quantity.normalize().as_tuple().exponent > asset.quantity_decimals:
            raise serializers.ValidationError(
                {"quantity": f"{asset.name} için en fazla {asset.quantity_decimals} ondalık basamak girilebilir."})

        user = self.context["request"].user
        same_asset = instance is not None and instance.asset_id == asset.pk
        if instance is not None and not same_asset and find_overdraw(user, instance.asset, exclude=instance):
            raise serializers.ValidationError({"asset": "Bu işlem çıkarılırsa eski varlıkta eldeki miktar eksiye düşer."})
        if overdrawn_on := find_overdraw(user, asset, exclude=instance if same_asset else None,
                                         new=(trade_date, side, quantity)):
            held = holding_quantity(user, asset)
            raise serializers.ValidationError({"quantity": (
                f"{overdrawn_on:%d.%m.%Y} tarihinde eldeki miktar eksiye düşüyor "
                f"(şu an elinizde {qty_text(held)} {asset.unit} var).")})
        return attrs

    def create(self, validated_data):
        trade = super().create(validated_data)
        sync_trade_entry(trade)
        return trade

    def update(self, instance, validated_data):
        trade = super().update(instance, validated_data)
        sync_trade_entry(trade)
        return trade


class DepositSerializer(serializers.ModelSerializer):
    """
    Time deposit. `maturity_amount` may be omitted: gross simple interest from the rate is used (user can edit).
    With `account`, the principal is written to the budget as an expense of that account on the start date.
    """

    account = _account_field()
    is_matured = serializers.SerializerMethodField()
    term_days = serializers.SerializerMethodField()
    days_left = serializers.SerializerMethodField()
    interest = serializers.SerializerMethodField()
    current_value = serializers.SerializerMethodField()

    class Meta:
        model = Deposit
        fields = ["id", "name", "principal", "annual_rate", "start_date", "maturity_date", "maturity_amount",
                  "interest", "term_days", "days_left", "is_matured", "current_value", "status", "note", "account",
                  "previous", "closed_on", "close_amount", "close_account", "created_at"]
        read_only_fields = ["status", "previous", "closed_on", "close_amount", "close_account", "created_at"]
        extra_kwargs = {"maturity_amount": {"required": False}}

    def get_is_matured(self, obj):
        return obj.status == Deposit.Status.ACTIVE and obj.maturity_date <= timezone.localdate()

    def get_term_days(self, obj):
        return (obj.maturity_date - obj.start_date).days

    def get_days_left(self, obj):
        return max((obj.maturity_date - timezone.localdate()).days, 0)

    def get_interest(self, obj):
        return str(obj.maturity_amount - obj.principal)

    def get_current_value(self, obj):
        return str(deposit_value(obj)) if obj.status == Deposit.Status.ACTIVE else None

    validate_principal = staticmethod(_positive)
    validate_annual_rate = staticmethod(_positive)
    validate_start_date = staticmethod(_not_future)

    def validate(self, attrs):
        instance = self.instance
        if instance is not None and instance.status != Deposit.Status.ACTIVE:
            raise serializers.ValidationError({"detail": "Yalnızca aktif mevduat düzenlenebilir."})
        value = lambda name: attrs.get(name, getattr(instance, name, None))  # noqa: E731
        principal, start, end = value("principal"), value("start_date"), value("maturity_date")
        if end <= start:
            raise serializers.ValidationError({"maturity_date": "Vade sonu başlangıç tarihinden sonra olmalı."})
        rate_changed = any(k in attrs for k in ("principal", "annual_rate", "start_date", "maturity_date"))
        if not attrs.get("maturity_amount") and (instance is None or rate_changed):
            attrs["maturity_amount"] = default_maturity_amount(principal, value("annual_rate"), start, end)
        if value("maturity_amount") < principal:
            raise serializers.ValidationError({"maturity_amount": "Vade sonu tutarı anaparadan küçük olamaz."})
        return attrs

    def create(self, validated_data):
        deposit = super().create(validated_data)
        sync_deposit_open(deposit)
        return deposit

    def update(self, instance, validated_data):
        deposit = super().update(instance, validated_data)
        sync_deposit_open(deposit)
        return deposit


class DepositCloseSerializer(serializers.Serializer):
    account = _account_field()
    amount = serializers.DecimalField(max_digits=20, decimal_places=2, required=False, validators=[_positive])
    date = serializers.DateField(required=False, validators=[_not_future])


class DepositRenewSerializer(serializers.Serializer):
    annual_rate = serializers.DecimalField(max_digits=7, decimal_places=4, validators=[_positive])
    maturity_date = serializers.DateField()
    maturity_amount = serializers.DecimalField(max_digits=20, decimal_places=2, required=False)
    name = serializers.CharField(max_length=60, required=False)

    def validate(self, attrs):
        deposit = self.context["deposit"]
        if attrs["maturity_date"] <= deposit.maturity_date:
            raise serializers.ValidationError({"maturity_date": "Yeni vade sonu eski vade sonundan sonra olmalı."})
        if attrs.get("maturity_amount") is not None and attrs["maturity_amount"] < deposit.maturity_amount:
            raise serializers.ValidationError({"maturity_amount": "Vade sonu tutarı anaparadan küçük olamaz."})
        return attrs


class ManualInvestmentSerializer(serializers.ModelSerializer):
    """
    The user's own TRY investment. Create may carry the first deposit: initial_amount (+ initial_date, account ->
    the amount leaves that account in the budget). Values are always the user's estimate, never converted.
    """

    initial_amount = serializers.DecimalField(max_digits=20, decimal_places=2, write_only=True, required=False,
                                              validators=[_positive])
    initial_date = serializers.DateField(write_only=True, required=False, validators=[_not_future])
    account = _account_field()
    invested = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()
    value_date = serializers.SerializerMethodField()
    gain = serializers.SerializerMethodField()
    gain_pct = serializers.SerializerMethodField()

    class Meta:
        model = ManualInvestment
        fields = ["id", "name", "note", "is_closed", "invested", "value", "value_date", "gain", "gain_pct",
                  "initial_amount", "initial_date", "account", "created_at"]
        read_only_fields = ["created_at"]

    def _state(self, obj):
        cache = self.context.setdefault("_manual_state", {})
        if obj.pk not in cache:
            cache[obj.pk] = manual_state(obj.entries.all())
        return cache[obj.pk]

    def get_invested(self, obj):
        return str(self._state(obj)["invested"])

    def get_value(self, obj):
        return str(self._state(obj)["value"])

    def get_value_date(self, obj):
        return self._state(obj)["value_date"]

    def get_gain(self, obj):
        return str(self._state(obj)["gain"])

    def get_gain_pct(self, obj):
        value = self._state(obj)["gain_pct"]
        return str(value) if value is not None else None

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Ad gerekli.")
        others = ManualInvestment.objects.filter(user=self.context["request"].user, name__iexact=value)
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("Bu adla bir yatırımınız zaten var.")
        return value

    def create(self, validated_data):
        amount = validated_data.pop("initial_amount", None)
        on = validated_data.pop("initial_date", None) or timezone.localdate()
        account = validated_data.pop("account", None)
        investment = super().create(validated_data)
        if amount:
            entry = ManualEntry.objects.create(user=investment.user, investment=investment, amount=amount, date=on,
                                               kind=ManualEntry.Kind.DEPOSIT, account=account)
            sync_manual_entry(entry)
        return investment

    def update(self, instance, validated_data):
        for key in ("initial_amount", "initial_date", "account"):
            validated_data.pop(key, None)
        return super().update(instance, validated_data)


class ManualEntrySerializer(serializers.ModelSerializer):
    """deposit / withdraw (optional account -> budget expense / income), value = the user's value on that date."""

    investment = OwnedPrimaryKeyRelatedField(queryset=ManualInvestment.objects.all())
    account = _account_field()

    class Meta:
        model = ManualEntry
        fields = ["id", "investment", "kind", "amount", "date", "note", "account", "budget_entry", "created_at"]
        read_only_fields = ["budget_entry", "created_at"]

    validate_amount = staticmethod(_positive)
    validate_date = staticmethod(_not_future)

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        if kind == ManualEntry.Kind.VALUE:
            attrs["account"] = None
        investment = attrs.get("investment")
        if self.instance is not None and investment is not None and investment != self.instance.investment:
            raise serializers.ValidationError({"investment": "Kayıt başka bir yatırıma taşınamaz."})
        return attrs

    def create(self, validated_data):
        entry = super().create(validated_data)
        sync_manual_entry(entry)
        return entry

    def update(self, instance, validated_data):
        entry = super().update(instance, validated_data)
        sync_manual_entry(entry)
        return entry


class FundHoldingSerializer(serializers.Serializer):
    asset = AssetBriefSerializer()
    quantity = serializers.DecimalField(max_digits=20, decimal_places=6)
    price = serializers.DecimalField(max_digits=20, decimal_places=4, allow_null=True)
    price_date = serializers.DateField(allow_null=True)
    value = serializers.DecimalField(max_digits=20, decimal_places=2, allow_null=True)


class FundSerializer(serializers.ModelSerializer):
    """A savings pot with a goal: value (estimate), holdings, progress, TRY per month needed to reach the target."""

    cash = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()
    holdings = serializers.SerializerMethodField()
    progress_pct = serializers.SerializerMethodField()
    remaining = serializers.SerializerMethodField()
    monthly_needed = serializers.SerializerMethodField()

    class Meta:
        model = Fund
        fields = ["id", "name", "target_amount", "target_date", "note", "is_default", "cash", "value", "holdings",
                  "progress_pct", "remaining", "monthly_needed", "created_at"]
        read_only_fields = ["is_default", "created_at"]

    def _state(self, obj):
        cache = self.context.setdefault("_fund_state", {})
        if obj.pk not in cache:
            cache[obj.pk] = fund_state(obj, list(obj.entries.all()))
        return cache[obj.pk]

    def get_cash(self, obj):
        return str(self._state(obj)["cash"])

    def get_value(self, obj):
        return str(self._state(obj)["value"])

    def get_holdings(self, obj):
        return FundHoldingSerializer(self._state(obj)["holdings"], many=True).data

    def get_progress_pct(self, obj):
        value = self._state(obj)["progress_pct"]
        return str(value) if value is not None else None

    def get_remaining(self, obj):
        value = self._state(obj)["remaining"]
        return str(value) if value is not None else None

    def get_monthly_needed(self, obj):
        value = self._state(obj)["monthly_needed"]
        return str(value) if value is not None else None

    validate_target_amount = staticmethod(_positive)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Ad gerekli.")
        others = Fund.objects.filter(user=self.context["request"].user, name__iexact=value)
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("Bu adla bir fonunuz zaten var.")
        return value

    def validate_target_date(self, value):
        if value is not None and value <= timezone.localdate():
            raise serializers.ValidationError("Hedef tarih ileri bir tarih olmalı.")
        return value


class FundEntrySerializer(serializers.ModelSerializer):
    """
    Cash: amount (TRY). Asset: asset code + quantity, amount = optional TRY paid / received. account -> the amount
    is mirrored in the budget. A removal never takes out more than the fund holds.
    """

    fund = OwnedPrimaryKeyRelatedField(queryset=Fund.objects.all())
    asset = serializers.SlugRelatedField(slug_field="code", queryset=Asset.objects.filter(is_active=True),
                                         required=False, allow_null=True)
    asset_info = AssetBriefSerializer(source="asset", read_only=True)
    account = _account_field()

    class Meta:
        model = FundEntry
        fields = ["id", "fund", "direction", "asset", "asset_info", "quantity", "amount", "date", "note", "account",
                  "budget_entry", "created_at"]
        read_only_fields = ["budget_entry", "created_at"]

    validate_quantity = staticmethod(_positive)
    validate_amount = staticmethod(_positive)
    validate_date = staticmethod(_not_future)

    def validate(self, attrs):
        instance = self.instance
        value = lambda name: attrs.get(name, getattr(instance, name, None))  # noqa: E731
        fund, asset, quantity, amount = value("fund"), value("asset"), value("quantity"), value("amount")
        if instance is not None and fund != instance.fund:
            raise serializers.ValidationError({"fund": "Kayıt başka bir fona taşınamaz."})
        if asset is None:
            attrs["quantity"] = None
            if not amount:
                raise serializers.ValidationError({"amount": "Tutar girin."})
        else:
            if not quantity:
                raise serializers.ValidationError({"quantity": "Miktar girin."})
            if -quantity.normalize().as_tuple().exponent > asset.quantity_decimals:
                raise serializers.ValidationError(
                    {"quantity": f"{asset.name} için en fazla {asset.quantity_decimals} ondalık basamak girilebilir."})
        if value("account") and not amount:
            raise serializers.ValidationError({"amount": "Hesaba yansıyacak TL tutarını girin."})
        if value("direction") == FundEntry.Direction.REMOVE:
            held = held_in_fund(fund, asset, exclude=instance)
            needed = amount if asset is None else quantity
            if needed > held:
                unit = "TL" if asset is None else asset.unit
                raise serializers.ValidationError(
                    {"amount" if asset is None else "quantity": f"Fonda {qty_text(held)} {unit} var."})
        return attrs

    def create(self, validated_data):
        entry = super().create(validated_data)
        sync_fund_entry(entry)
        return entry

    def update(self, instance, validated_data):
        entry = super().update(instance, validated_data)
        sync_fund_entry(entry)
        return entry


class ManualPositionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    invested = serializers.DecimalField(max_digits=20, decimal_places=2)
    value = serializers.DecimalField(max_digits=20, decimal_places=2)
    value_date = serializers.DateField(allow_null=True)
    gain = serializers.DecimalField(max_digits=20, decimal_places=2)
    gain_pct = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)


class PositionSerializer(serializers.Serializer):
    asset = AssetBriefSerializer()
    quantity = serializers.DecimalField(max_digits=20, decimal_places=6)
    average_cost = serializers.DecimalField(max_digits=20, decimal_places=4)
    cost = serializers.DecimalField(max_digits=20, decimal_places=2)
    price = serializers.DecimalField(max_digits=20, decimal_places=4, allow_null=True)
    price_date = serializers.DateField(allow_null=True)
    change_pct = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    value = serializers.DecimalField(max_digits=20, decimal_places=2, allow_null=True)
    gain = serializers.DecimalField(max_digits=20, decimal_places=2, allow_null=True)
    gain_pct = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)


class PortfolioTotalsSerializer(serializers.Serializer):
    assets_cost = serializers.DecimalField(max_digits=20, decimal_places=2)
    assets_value = serializers.DecimalField(max_digits=20, decimal_places=2)
    assets_gain = serializers.DecimalField(max_digits=20, decimal_places=2)
    assets_gain_pct = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    deposits_principal = serializers.DecimalField(max_digits=20, decimal_places=2)
    deposits_value = serializers.DecimalField(max_digits=20, decimal_places=2)
    deposits_at_maturity = serializers.DecimalField(max_digits=20, decimal_places=2)
    manual_invested = serializers.DecimalField(max_digits=20, decimal_places=2)
    manual_value = serializers.DecimalField(max_digits=20, decimal_places=2)
    manual_gain = serializers.DecimalField(max_digits=20, decimal_places=2)
    total_value = serializers.DecimalField(max_digits=20, decimal_places=2)


class PortfolioSerializer(serializers.Serializer):
    items = PositionSerializer(many=True)
    manual = ManualPositionSerializer(many=True)
    totals = PortfolioTotalsSerializer()
