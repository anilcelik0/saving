import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../../config.dart';
import '../../core/api_client.dart';

final googleAuthProvider = Provider<GoogleAuth>((ref) => GoogleAuth());

/// Google ID tokens for `POST auth/google/` (Credential Manager on Android). The server verifies them against the
/// Web client id given as [googleServerClientId]; builds without it hide every Google button.
class GoogleAuth {
  bool _ready = false;

  bool get configured => googleServerClientId.isNotEmpty;

  Future<bool> _init() async {
    if (!configured) return false;
    if (!_ready) {
      await GoogleSignIn.instance.initialize(serverClientId: googleServerClientId);
      _ready = true;
    }
    return true;
  }

  /// Launch: a returning user is signed in without a tap, a new one may see "continue as ...". Null when there is
  /// nothing to offer or the sheet was dismissed (Google then holds back the sheet for a while).
  Future<String?> quietToken() async {
    try {
      if (!await _init()) return null;
      final account = await GoogleSignIn.instance.attemptLightweightAuthentication();
      return account?.authentication.idToken;
    } on GoogleSignInException {
      return null;
    }
  }

  /// A Google button: the account picker. Null = cancelled.
  Future<String?> pickToken() async {
    if (!await _init()) {
      throw ApiException('Google ile giriş bu sürümde kapalı.', code: 'google_not_configured');
    }
    try {
      final account = await GoogleSignIn.instance.authenticate();
      final token = account.authentication.idToken;
      if (token == null) throw ApiException('Google hesabı doğrulanamadı.', code: 'google_failed');
      return token;
    } on GoogleSignInException catch (e) {
      if (e.code == GoogleSignInExceptionCode.canceled) return null;
      throw ApiException('Google ile giriş yapılamadı. Tekrar dene.', code: 'google_failed');
    }
  }

  /// Logout / deletion: the next launch doesn't sign this Google account in by itself.
  Future<void> signOut() async {
    try {
      if (await _init()) await GoogleSignIn.instance.signOut();
    } on Exception {
      // nothing signed in on this device
    }
  }
}
