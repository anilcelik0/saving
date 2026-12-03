import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_mobile_ads/google_mobile_ads.dart';
import 'package:material_ui/material_ui.dart';

import 'core/theme.dart';
import 'features/notifications/push.dart';
import 'router.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Firebase config comes from android/app/google-services.json (Gradle plugin), no Dart options needed.
  await Firebase.initializeApp();
  unawaited(MobileAds.instance.initialize());
  // ProviderScope holds every Riverpod provider (session, API client, ...).
  runApp(const ProviderScope(child: LineUpApp()));
}

class LineUpApp extends ConsumerWidget {
  const LineUpApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(pushSessionProvider); // registers this device for push once a user is signed in
    return MaterialApp.router(
      title: 'Line Up',
      scaffoldMessengerKey: messengerKey,
      debugShowCheckedModeBanner: false,
      theme: buildTheme(),
      // The game screens fit without scrolling: the phone's largest font sizes would break them.
      builder: (context, child) =>
          MediaQuery.withClampedTextScaling(maxScaleFactor: 1.3, child: child ?? const SizedBox.shrink()),
      routerConfig: ref.watch(routerProvider),
    );
  }
}
