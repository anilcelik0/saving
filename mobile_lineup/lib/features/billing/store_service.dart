import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:purchases_flutter/purchases_flutter.dart';

import '../../config.dart';
import '../../core/api_client.dart';
import 'coins_data.dart';

final storeServiceProvider = Provider<StoreService>((ref) => StoreService());

/// Prices the store shows for this device (localized): packs by product id, and Plus.
class StorePrices {
  const StorePrices(this._prices, this._plus);

  final Map<String, StoreProduct> _prices;
  final Package? _plus;

  String? of(String productId) => _prices[productId]?.priceString;
  String? get plus => _plus?.storeProduct.priceString;
}

/// Google Play purchases through RevenueCat. The app user id is the server user id, so RevenueCat's webhook
/// credits the right account (jeton packs: `CoinProduct`; Plus: entitlement `plus`). The client never grants
/// anything itself: after a purchase it waits for the server. Plus is the current offering's Monthly package
/// (auto-renewing subscription; cancelled in Google Play).
class StoreService {
  String? _userId;

  bool get available => revenueCatApiKey.isNotEmpty;

  Future<void> _ensure(String userId) async {
    if (!available) throw ApiException('Satın alma bu sürümde kapalı.', code: 'store_unavailable');
    if (_userId == null) {
      await Purchases.configure(PurchasesConfiguration(revenueCatApiKey)..appUserID = userId);
    } else if (_userId != userId) {
      await Purchases.logIn(userId);
    }
    _userId = userId;
  }

  Future<StorePrices> prices(String userId, List<CoinPack> packs) async {
    await _ensure(userId);
    try {
      final products = await Purchases.getProducts([
        for (final p in packs) p.productId,
      ], productCategory: ProductCategory.nonSubscription);
      final offerings = await Purchases.getOfferings();
      return StorePrices({for (final p in products) p.identifier: p}, offerings.current?.monthly);
    } on PlatformException catch (e) {
      throw _error(e);
    }
  }

  /// False = cancelled by the user.
  Future<bool> buyPack(String userId, String productId) async {
    await _ensure(userId);
    try {
      final products = await Purchases.getProducts([productId], productCategory: ProductCategory.nonSubscription);
      if (products.isEmpty) throw ApiException('Bu paket mağazada bulunamadı.', code: 'product_missing');
      await Purchases.purchase(PurchaseParams.storeProduct(products.first));
      return true;
    } on PlatformException catch (e) {
      if (PurchasesErrorHelper.getErrorCode(e) == PurchasesErrorCode.purchaseCancelledError) return false;
      throw _error(e);
    }
  }

  /// False = cancelled by the user.
  Future<bool> buyPlus(String userId) async {
    await _ensure(userId);
    try {
      final package = (await Purchases.getOfferings()).current?.monthly;
      if (package == null) throw ApiException('Plus mağazada bulunamadı.', code: 'product_missing');
      await Purchases.purchase(PurchaseParams.package(package));
      return true;
    } on PlatformException catch (e) {
      if (PurchasesErrorHelper.getErrorCode(e) == PurchasesErrorCode.purchaseCancelledError) return false;
      throw _error(e);
    }
  }

  /// Asks the store for this Google account's subscription again (RevenueCat then tells the server). True = a Plus
  /// subscription was found.
  Future<bool> restore(String userId) async {
    await _ensure(userId);
    try {
      return (await Purchases.restorePurchases()).entitlements.active.containsKey('plus');
    } on PlatformException catch (e) {
      throw _error(e);
    }
  }

  ApiException _error(PlatformException e) => switch (PurchasesErrorHelper.getErrorCode(e)) {
    PurchasesErrorCode.networkError => ApiException('Mağazaya ulaşılamadı. Bağlantını kontrol et.', code: 'network'),
    PurchasesErrorCode.productAlreadyPurchasedError => ApiException(
      'Bu ürün zaten satın alınmış.',
      code: 'already_purchased',
    ),
    PurchasesErrorCode.paymentPendingError => ApiException(
      'Ödeme onay bekliyor; onaylanınca hesabına yazılır.',
      code: 'payment_pending',
    ),
    _ => ApiException('Satın alma tamamlanamadı (${e.message ?? e.code}).', code: 'store_error'),
  };
}
