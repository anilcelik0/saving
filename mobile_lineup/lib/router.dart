import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'features/offline/offline_screen.dart';
import 'features/billing/deck_shop.dart';
import 'features/billing/store_screen.dart';
import 'features/daily/archive_screen.dart';
import 'features/daily/daily_screen.dart';
import 'features/dev/dev_tools_screen.dart';
import 'features/home/home_screen.dart';
import 'features/own_decks/deck_detail_screen.dart';
import 'features/own_decks/deck_editor_screen.dart';
import 'features/own_decks/deck_invites_screen.dart';
import 'features/own_decks/own_decks_screen.dart';
import 'features/profile/claim_screen.dart';
import 'features/profile/profile_screen.dart';
import 'features/home/intro_screen.dart';
import 'features/session/consent_screen.dart';
import 'features/session/inactive_screen.dart';
import 'features/session/login_screen.dart';
import 'features/session/session_controller.dart';
import 'features/session/start_screen.dart';
import 'features/social/challenge_screens.dart';
import 'features/streak/streak_screen.dart';
import 'features/timeline/timeline_screen.dart';

/// Routes follow the session: loading/error → `/`, legal texts → `/consent` (a new device may open `/login` from
/// there), registered account without a session → `/login`, frozen account → `/inactive`, signed in → `/home`.
/// An invite link (App Link `https://<server>/lineup/c/<code>`) opens the challenge, after sign-in if needed.
final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier(0);
  ref.listen(sessionProvider, (_, _) => refresh.value++);
  ref.onDispose(refresh.dispose);
  String? pendingLink; // a deep link that arrived before the session was ready

  return GoRouter(
    initialLocation: '/',
    refreshListenable: refresh,
    redirect: (context, state) {
      final location = state.matchedLocation;
      if (location.startsWith('/lineup/c/')) {
        pendingLink = '/home/challenges/${state.pathParameters['code'] ?? location.split('/').last}';
      }
      final session = ref.read(sessionProvider);
      final value = session.isLoading || session.hasError ? null : session.value;
      final target = switch (value) {
        null => '/',
        SessionNeedsConsent() => '/consent',
        SessionNeedsLogin() => '/login',
        SessionInactive() => '/inactive',
        SessionReady() => '/home',
      };
      if (target == '/home' && pendingLink != null) {
        final link = pendingLink;
        pendingLink = null;
        return link;
      }
      if (target == '/home' && state.matchedLocation.startsWith('/home')) return null;
      if (location.startsWith('/offline')) return null; // offline play needs no session
      if (value is SessionNeedsConsent && value.newGuest && state.matchedLocation == '/login') return null;
      return state.matchedLocation == target ? null : target;
    },
    routes: [
      GoRoute(path: '/', builder: (context, state) => const StartScreen()),
      GoRoute(path: '/lineup/c/:code', builder: (context, state) => const StartScreen()), // redirected above
      GoRoute(path: '/consent', builder: (context, state) => const ConsentScreen()),
      GoRoute(path: '/login', builder: (context, state) => const LoginScreen()),
      GoRoute(path: '/inactive', builder: (context, state) => const InactiveScreen()),
      GoRoute(
        path: '/offline',
        builder: (context, state) => const OfflineScreen(),
        routes: [
          GoRoute(
            path: 'timeline',
            builder: (context, state) => TimelineScreen(runId: state.uri.queryParameters['run']),
          ),
          GoRoute(
            path: 'streak',
            builder: (context, state) => StreakScreen(runId: state.uri.queryParameters['run']),
          ),
        ],
      ),
      GoRoute(
        path: '/home',
        builder: (context, state) => const HomeScreen(),
        routes: [
          GoRoute(path: 'dev', builder: (context, state) => const DevToolsScreen()),
          GoRoute(path: 'intro', builder: (context, state) => const IntroScreen()),
          // ?run=<id>&challenge=<code>: a challenge run
          GoRoute(
            path: 'timeline',
            builder: (context, state) => TimelineScreen(
              runId: state.uri.queryParameters['run'],
              challengeCode: state.uri.queryParameters['challenge'],
            ),
          ),
          GoRoute(
            path: 'streak',
            builder: (context, state) => StreakScreen(
              runId: state.uri.queryParameters['run'],
              challengeCode: state.uri.queryParameters['challenge'],
            ),
          ),
          GoRoute(
            path: 'challenges',
            builder: (context, state) => const ChallengesScreen(),
            routes: [
              GoRoute(
                path: ':code',
                builder: (context, state) => ChallengeScreen(code: state.pathParameters['code']!),
              ),
            ],
          ),
          GoRoute(path: 'daily', builder: (context, state) => const DailyScreen()),
          GoRoute(
            path: 'archive',
            builder: (context, state) => const ArchiveScreen(),
            routes: [
              GoRoute(
                path: ':number',
                builder: (context, state) => DailyScreen(number: int.parse(state.pathParameters['number']!)),
              ),
            ],
          ),
          GoRoute(
            path: 'decks',
            builder: (context, state) => const OwnDecksScreen(),
            routes: [
              GoRoute(path: 'new', builder: (context, state) => const DeckEditorScreen()),
              GoRoute(
                path: ':id',
                builder: (context, state) => DeckDetailScreen(id: state.pathParameters['id']!),
                routes: [
                  GoRoute(
                    path: 'edit',
                    builder: (context, state) => DeckEditorScreen(id: state.pathParameters['id']),
                  ),
                ],
              ),
            ],
          ),
          GoRoute(path: 'deck-invites', builder: (context, state) => const DeckInvitesScreen()),
          GoRoute(
            path: 'store',
            builder: (context, state) => const StoreScreen(),
            routes: [GoRoute(path: 'decks', builder: (context, state) => const DeckShopScreen())],
          ),
          GoRoute(path: 'login', builder: (context, state) => const LoginScreen(fromGuest: true)),
          GoRoute(
            path: 'profile',
            builder: (context, state) => const ProfileScreen(),
            routes: [GoRoute(path: 'claim', builder: (context, state) => const ClaimScreen())],
          ),
        ],
      ),
    ],
  );
});
