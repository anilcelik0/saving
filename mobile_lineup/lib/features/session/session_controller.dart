import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/models.dart';
import '../../core/providers.dart';
import '../notifications/local_notices.dart';
import '../notifications/push.dart';
import 'google_auth.dart';

/// Where the app stands at start-up. The router redirects on it (see router.dart).
sealed class Session {
  const Session();
}

/// Legal texts must be accepted first: before creating a guest ([newGuest]) or after a new version.
/// [googleToken]: a new Google account waits for the acceptance (it is created instead of a guest).
class SessionNeedsConsent extends Session {
  const SessionNeedsConsent(this.documents, {required this.newGuest, this.googleToken});

  final List<LegalDocument> documents;
  final bool newGuest;
  final String? googleToken;
}

/// A registered account was used here but has no session (logged out, frozen, or the session expired).
class SessionNeedsLogin extends Session {
  const SessionNeedsLogin(this.identifier);

  final String identifier;
}

/// Signed in, but the account is frozen or waiting for deletion: reopen it or log out.
class SessionInactive extends Session {
  const SessionInactive(this.user);

  final AppUser user;
}

class SessionReady extends Session {
  const SessionReady(this.user);

  final AppUser user;
}

final sessionProvider = AsyncNotifierProvider<SessionController, Session>(SessionController.new);

/// Id of the signed-in user; data providers watch it so another account (login, new guest) refetches them.
final currentUserIdProvider = Provider<String?>((ref) => switch (ref.watch(sessionProvider).value) {
      SessionReady(:final user) => user.id,
      _ => null,
    });

/// Start-up flow: stored session → /auth/me/; a registered account without a session → login; otherwise Google
/// (a returning user signs in by itself, a new one is offered "continue as ...") → legal texts → the new Google
/// account, or a guest when Google was dismissed. Loading and errors are the AsyncValue's own states.
class SessionController extends AsyncNotifier<Session> {
  @override
  Future<Session> build() async {
    final auth = ref.read(authServiceProvider);
    if (await auth.hasSession()) {
      try {
        return _fromUser(await auth.me());
      } on SessionLostException {
        // the stored session can't be opened any more: ask a registered account to log in, else a new guest
      }
    }
    final account = auth.account;
    if (account != null) return SessionNeedsLogin(account);
    final googleToken = await ref.read(googleAuthProvider).quietToken();
    if (googleToken != null) {
      try {
        return _fromUser((await auth.google(googleToken)).$1);
      } on ApiException catch (e) {
        if (e.code != 'consent_required') return _newGuest();  // Google refused: play as a guest
        return _consentFor(googleToken);
      }
    }
    return _newGuest();
  }

  Future<Session> _newGuest() async {
    final required = await _requiredDocuments();
    if (required.isEmpty) return SessionReady(await ref.read(authServiceProvider).createGuest(const []));
    return SessionNeedsConsent(required, newGuest: true);
  }

  /// A new Google account: created once the legal texts are accepted.
  Future<Session> _consentFor(String googleToken) async {
    final required = await _requiredDocuments();
    if (required.isEmpty) {
      final (user, _) = await ref.read(authServiceProvider).google(googleToken, accepted: const []);
      return _fromUser(user);
    }
    return SessionNeedsConsent(required, newGuest: true, googleToken: googleToken);
  }

  Future<List<LegalDocument>> _requiredDocuments() async =>
      (await ref.read(authServiceProvider).legalDocuments()).where((doc) => doc.requiresAcceptance).toList();

  Session _fromUser(AppUser user) {
    if (!user.isActive) return SessionInactive(user);
    return user.pendingLegal.isEmpty ? SessionReady(user) : SessionNeedsConsent(user.pendingLegal, newGuest: false);
  }

  /// User accepted every listed document.
  Future<void> accept() async {
    final current = state.value;
    if (current is! SessionNeedsConsent) return;
    final auth = ref.read(authServiceProvider);
    final ids = [for (final doc in current.documents) doc.id];
    state = const AsyncLoading();
    state = await AsyncValue.guard(() async {
      if (!current.newGuest) return _fromUser(await auth.acceptConsents(ids));
      final token = current.googleToken;
      if (token != null) {
        try {
          return _fromUser((await auth.google(token, accepted: ids)).$1);
        } on ApiException catch (e) {
          if (e.code == 'network') rethrow;  // expired token or refused: continue as a guest
        }
      }
      return _fromUser(await auth.createGuest(ids));
    });
  }

  /// A Google button (consent, login, profile, before buying): account picker → sign in, or add Google to the
  /// signed-in account (a guest becomes a regular account). [accepted]: legal texts accepted on the consent screen.
  /// Returns the server's outcome (login / linked / claimed / created), null when cancelled; errors are thrown.
  /// A Google account of another user switches to that user (outcome login).
  Future<String?> signInWithGoogle({List<String>? accepted}) async {
    final token = await ref.read(googleAuthProvider).pickToken();
    if (token == null) return null;
    final auth = ref.read(authServiceProvider);
    try {
      final (user, outcome) = await auth.google(token, accepted: accepted);
      state = AsyncData(_fromUser(user));
      return outcome;
    } on ApiException catch (e) {
      if (e.code != 'consent_required') rethrow;
      state = AsyncData(await _consentFor(token));  // new account from the login screen: legal texts first
      return 'consent';
    }
  }

  /// Errors (wrong password, offline) are thrown to the login screen; the state changes only on success.
  Future<void> login(String identifier, String password) async {
    final user = await ref.read(authServiceProvider).login(identifier, password);
    state = AsyncData(_fromUser(user));
  }

  /// After the guest was claimed / the user changed: show the fresh user.
  void updateUser(AppUser user) => state = AsyncData(_fromUser(user));

  Future<void> reactivate() async {
    final user = await ref.read(authServiceProvider).reactivate();
    state = AsyncData(_fromUser(user));
  }

  /// Registered accounts only (a guest has no way back in).
  Future<void> logout() async {
    await ref.read(pushProvider).stop();
    await ref.read(localNoticesProvider).cancelAll();
    await ref.read(googleAuthProvider).signOut();
    final auth = ref.read(authServiceProvider);
    await auth.logout();
    state = AsyncData(SessionNeedsLogin(auth.account ?? ''));
  }

  /// Freeze: signed out everywhere; logging in again offers to reopen. [confirm]: password or Google id_token.
  Future<void> deactivate(Map<String, String> confirm) async {
    await ref.read(pushProvider).stop();  // needs the session: before it ends
    await ref.read(localNoticesProvider).cancelAll();
    final auth = ref.read(authServiceProvider);
    await auth.deactivate(confirm);
    await ref.read(googleAuthProvider).signOut();
    state = AsyncData(SessionNeedsLogin(auth.account ?? ''));
  }

  /// Deletion requested: this device starts over with a new guest.
  Future<void> requestDeletion(Map<String, String> confirm) async {
    await ref.read(pushProvider).stop();
    await ref.read(localNoticesProvider).cancelAll();
    await ref.read(authServiceProvider).requestDeletion(confirm);
    await ref.read(googleAuthProvider).signOut();
    ref.invalidateSelf();
  }

  /// From the login screen: forget the account on this device and start as a new guest.
  Future<void> startAsGuest() async {
    await ref.read(googleAuthProvider).signOut();
    await ref.read(authServiceProvider).forgetDevice();
    ref.invalidateSelf();
  }

  void retry() => ref.invalidateSelf();
}
