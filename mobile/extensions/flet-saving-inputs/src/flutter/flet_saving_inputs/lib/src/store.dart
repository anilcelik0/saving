import 'package:flet/flet.dart';
import 'package:flutter/services.dart';
import 'package:purchases_flutter/purchases_flutter.dart';

/// Google Play subscriptions through RevenueCat. The RevenueCat app user id is the server user id, so the webhook
/// gives Plus to the right account; the app never grants anything itself (after a purchase it asks the server).
/// Plans = the current offering's Monthly and Annual packages.
class StoreService extends FletService {
  StoreService({required super.control});

  String? _userId;

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  Future<void> _ensure(String apiKey, String userId) async {
    if (_userId == null) {
      await Purchases.configure(PurchasesConfiguration(apiKey)..appUserID = userId);
    } else if (_userId != userId) {
      await Purchases.logIn(userId);
    }
    _userId = userId;
  }

  Map<String, dynamic> _error(PlatformException e) {
    final code = PurchasesErrorHelper.getErrorCode(e);
    if (code == PurchasesErrorCode.purchaseCancelledError) return {"cancelled": true};
    return {"error": code.name, "message": e.message};
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    final apiKey = args?["api_key"] as String? ?? "";
    final userId = args?["user_id"] as String? ?? "";
    try {
      switch (name) {
        case "plans":
          // {"monthly": {"price": "49,99 TL"}, "annual": {...}} (missing = not set up in RevenueCat)
          await _ensure(apiKey, userId);
          final current = (await Purchases.getOfferings()).current;
          final out = <String, dynamic>{};
          if (current?.monthly != null) out["monthly"] = {"price": current!.monthly!.storeProduct.priceString};
          if (current?.annual != null) out["annual"] = {"price": current!.annual!.storeProduct.priceString};
          return out;
        case "buy":
          // {"ok": true} | {"cancelled": true} | {"error": code, "message": ...}
          await _ensure(apiKey, userId);
          final current = (await Purchases.getOfferings()).current;
          final package = args?["plan"] == "annual" ? current?.annual : current?.monthly;
          if (package == null) return {"error": "product_missing"};
          await Purchases.purchase(PurchaseParams.package(package));
          return {"ok": true};
        case "restore":
          // {"plus": bool}: RevenueCat then tells the server
          await _ensure(apiKey, userId);
          final info = await Purchases.restorePurchases();
          return {"plus": info.entitlements.active.containsKey("plus")};
        default:
          throw Exception("Unknown Store method: $name");
      }
    } on PlatformException catch (e) {
      return _error(e);
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invokeMethod);
    super.dispose();
  }
}
