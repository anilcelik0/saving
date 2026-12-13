import 'package:flet/flet.dart';
import 'package:google_sign_in/google_sign_in.dart';

/// Google ID tokens for the server's `POST auth/google/` (Credential Manager on Android). The server verifies them
/// against the app's Web client id, passed in as `server_client_id`.
class GoogleAuthService extends FletService {
  GoogleAuthService({required super.control});

  String? _clientId;

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  Future<void> _init(String clientId) async {
    if (_clientId == clientId) return;
    await GoogleSignIn.instance.initialize(serverClientId: clientId);
    _clientId = clientId;
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    final clientId = args?["server_client_id"] as String?;
    switch (name) {
      case "quiet":
        // returning user: signed in without a tap; null when nothing to offer or dismissed
        try {
          await _init(clientId!);
          final account = await GoogleSignIn.instance.attemptLightweightAuthentication();
          return account?.authentication.idToken;
        } on GoogleSignInException {
          return null;
        }
      case "pick":
        // the account picker: {"token": ...} | {"cancelled": true} | {"error": code}
        try {
          await _init(clientId!);
          final account = await GoogleSignIn.instance.authenticate();
          final token = account.authentication.idToken;
          return token == null ? {"error": "no_token"} : {"token": token};
        } on GoogleSignInException catch (e) {
          if (e.code == GoogleSignInExceptionCode.canceled) return {"cancelled": true};
          return {"error": e.code.name, "message": e.description};
        }
      case "sign_out":
        try {
          if (clientId != null) await _init(clientId);
          await GoogleSignIn.instance.signOut();
        } on Exception {
          // nothing signed in on this device
        }
        return null;
      default:
        throw Exception("Unknown GoogleAuth method: $name");
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invokeMethod);
    super.dispose();
  }
}
