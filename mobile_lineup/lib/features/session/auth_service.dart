import '../../config.dart';
import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/token_store.dart';

/// Account endpoints of the shared `accounts` app (`/api/v1/auth/...`, `/api/v1/legal/<app>/...`).
class AuthService {
  AuthService(this._api, this._tokens);

  final ApiClient _api;
  final TokenStore _tokens;

  /// A stored refresh token or guest credentials exist on this device.
  Future<bool> hasSession() async {
    await _tokens.load();
    return _tokens.hasSession;
  }

  /// Login name of the registered account last used on this device (null = guest only / never).
  String? get account => _tokens.account;

  /// Stored guest password: confirms account actions for a guest (who never typed a password).
  String? get guestPassword => _tokens.guestPassword;

  Future<AppUser> me() async => AppUser.fromJson(await _api.get('auth/me/'));

  Future<List<LegalDocument>> legalDocuments() async {
    final data = await _api.get('legal/$appSlug/', auth: false) as List;
    return [for (final doc in data) LegalDocument.fromJson(doc as Map<String, dynamic>)];
  }

  /// Markdown text of the current version of a document.
  Future<String> legalBody(String kind) async {
    final data = await _api.get('legal/$appSlug/$kind/', auth: false);
    return data['body'] as String;
  }

  /// First launch: the server creates a guest and returns its generated password once; both are stored.
  Future<AppUser> createGuest(List<String> acceptedDocumentIds) async {
    final data = await _api.post(
      'auth/guest/',
      data: {'app': appSlug, 'accepted_documents': acceptedDocumentIds},
      auth: false,
    );
    final credentials = data['credentials'];
    await _tokens.saveGuest(username: credentials['username'], password: credentials['password']);
    await _tokens.saveTokens(access: data['access'], refresh: data['refresh']);
    return AppUser.fromJson(data['user']);
  }

  /// Accept new versions of legal texts for an existing user.
  Future<AppUser> acceptConsents(List<String> documentIds) async {
    await _api.post('auth/consents/', data: {'documents': documentIds});
    return me();
  }

  /// Email or username + password. Replaces the session on this device (a guest on it is left behind).
  Future<AppUser> login(String identifier, String password) async {
    final data = await _api.post(
      'auth/login/',
      data: {'app': appSlug, 'identifier': identifier, 'password': password},
      auth: false,
    );
    await _tokens.saveTokens(access: data['access'], refresh: data['refresh']);
    await _tokens.saveAccount(identifier.trim().toLowerCase());
    return AppUser.fromJson(data['user']);
  }

  /// The guest becomes a regular account (same data); afterwards it logs in with email + password.
  Future<AppUser> claim({required String email, required String password, String username = ''}) async {
    final data = await _api.post('auth/guest/claim/', data: {'email': email, 'password': password, 'username': username});
    await _tokens.saveTokens(access: data['access'], refresh: data['refresh']);
    final user = AppUser.fromJson(data['user']);
    await _tokens.saveAccount(user.email);
    return user;
  }

  /// Sign in with a Google ID token. Signed in (a guest too), the Google account is added to this account (a guest
  /// becomes a regular account, same data); otherwise log in / link by email / create (409 `consent_required`
  /// until [accepted] is sent). Returns the user and the server's outcome (login / linked / claimed / created).
  Future<(AppUser, String)> google(String idToken, {List<String>? accepted}) async {
    final data = await _api.post(
      'auth/google/',
      data: {'app': appSlug, 'id_token': idToken, 'accepted_documents': ?accepted},
      auth: _tokens.access != null,
    );
    await _tokens.saveTokens(access: data['access'], refresh: data['refresh']);
    final user = AppUser.fromJson(data['user']);
    await _tokens.saveAccount(user.email);
    return (user, data['outcome'] as String);
  }

  /// Signs this device out (the refresh token is blacklisted); the login name is kept for the form.
  Future<void> logout() async {
    final refresh = _tokens.refresh;
    if (refresh != null) {
      try {
        await _api.post('auth/logout/', data: {'refresh': refresh}, auth: false);
      } on ApiException {
        // offline or already invalid: forget it locally anyway
      }
    }
    await _tokens.clearTokens();
  }

  /// Registered accounts only; the name is public (challenges, invites).
  Future<AppUser> changeUsername(String username) async =>
      AppUser.fromJson(await _api.post('auth/me/username/', data: {'username': username}));

  Future<AppUser> reactivate() async => AppUser.fromJson(await _api.post('auth/account/reactivate/'));

  /// Freeze (data kept, log in again to reopen). Every device is signed out.
  /// [confirm]: `{'password': ...}`, or `{'id_token': ...}` for an account without a password.
  Future<void> deactivate(Map<String, String> confirm) async {
    await _api.post('auth/account/deactivate/', data: confirm);
    await _tokens.clearTokens();
  }

  /// Deletion after the grace period. Everything on this device is forgotten (a new guest starts).
  Future<void> requestDeletion(Map<String, String> confirm) async {
    await _api.post('auth/account/delete/', data: confirm);
    await _tokens.clearAll();
  }

  /// Forget every stored credential (the next start creates a new guest).
  Future<void> forgetDevice() => _tokens.clearAll();
}
