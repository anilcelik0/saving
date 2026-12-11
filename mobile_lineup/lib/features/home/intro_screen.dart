import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/theme.dart';

/// Device flag: the intro was shown once (home opens it on the first launch; profile "Nasıl oynanır" any time).
const introSeenPref = 'intro_seen';

Future<bool> introSeen() async => (await SharedPreferences.getInstance()).getBool(introSeenPref) ?? false;

/// One page of the intro.
typedef _Page = ({String emoji, String title, String text});

const List<_Page> _pages = [
  (
    emoji: '👋',
    title: "Line Up'a hoş geldin",
    text: 'Kartları sıraya dizdiğin bir bilgi oyunu: doğum tarihleri, uzunluklar, nüfuslar, yıllar… '
        'Her kartın gizli bir değeri var; sen yerini tahmin edersin.',
  ),
  (
    emoji: '📏',
    title: 'Zaman Çizgisi',
    text: 'Alttaki turuncu kartı yukarı sürükle, kartlar aralanınca doğru yere bırak. 8 kartı doğru yerleştir, '
        '9 kartlık çizgiyi tamamla. Yanılırsan tur durur; jetonla en çok 3 kez devam edebilirsin.',
  ),
  (
    emoji: '↕️',
    title: 'Seri',
    text: 'Sıradaki kart açık karttan yukarıda mı, aşağıda mı? Kartı yukarı ya da aşağı kaydır. '
        'Yanılana kadar serin büyür; rekorunu kır.',
  ),
  (
    emoji: '🧩',
    title: 'Günlük bulmaca',
    text: "Her sabah 07:30'da yeni bulmaca: kartları sıraya diz, 5 denemede çöz. Her denemeden sonra doğru yerdeki "
        'kartlar yeşil, bir yer kayanlar sarı olur. Çözünce jeton kazanırsın; sonucunu paylaş.',
  ),
  (
    emoji: '💡',
    title: 'Jokerler ve desteler',
    text: '💡 kartın yerini (Seri\'de cevabı) gösterir, 🔄 kartı başkasıyla değiştirir. Desteleri jetonla alırsın, '
        'hep senin kalır; aldığın destelerle internetsiz de oynarsın. Bir karta dokununca tamamını görürsün.',
  ),
];

/// First-launch walkthrough: swipe or "İleri"; "Geç" / "Başla" close it and remember it on the device.
class IntroScreen extends StatefulWidget {
  const IntroScreen({super.key});

  @override
  State<IntroScreen> createState() => _IntroScreenState();
}

class _IntroScreenState extends State<IntroScreen> {
  final _controller = PageController();
  var _page = 0;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _close() async {
    await (await SharedPreferences.getInstance()).setBool(introSeenPref, true);
    if (!mounted) return;
    if (context.canPop()) {
      context.pop();
    } else {
      context.go('/home');
    }
  }

  @override
  Widget build(BuildContext context) {
    final last = _page == _pages.length - 1;
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Align(
              alignment: Alignment.centerRight,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(0, 8, 12, 0),
                child: AnimatedOpacity(
                  duration: const Duration(milliseconds: 200),
                  opacity: last ? 0 : 1,
                  child: TextButton(onPressed: last ? null : _close, child: const Text('Geç')),
                ),
              ),
            ),
            Expanded(
              child: PageView(
                controller: _controller,
                onPageChanged: (i) => setState(() => _page = i),
                children: [
                  for (final p in _pages)
                    SingleChildScrollView(
                      padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 24),
                      child: Column(
                        children: [
                          const SizedBox(height: 32),
                          Container(
                            width: 120,
                            height: 120,
                            alignment: Alignment.center,
                            decoration: const BoxDecoration(color: LU.surface, shape: BoxShape.circle, boxShadow: LU.shadow),
                            child: Text(p.emoji, style: const TextStyle(fontSize: 56, height: 1)),
                          ),
                          const SizedBox(height: 32),
                          Text(p.title, textAlign: TextAlign.center, style: display(28)),
                          const SizedBox(height: 14),
                          Text(p.text,
                              textAlign: TextAlign.center,
                              style: const TextStyle(fontSize: 16, color: LU.muted, height: 1.45)),
                        ],
                      ),
                    ),
                ],
              ),
            ),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                for (var i = 0; i < _pages.length; i++)
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    margin: const EdgeInsets.symmetric(horizontal: 4),
                    width: i == _page ? 22 : 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color: i == _page ? LU.hand : LU.line,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
              ],
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 20, 20, 20),
              child: SizedBox(
                width: double.infinity,
                child: FilledButton(
                  style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(52)),
                  onPressed: last
                      ? _close
                      : () => _controller.nextPage(
                          duration: const Duration(milliseconds: 280), curve: Curves.easeOutCubic),
                  child: Text(last ? 'Başla' : 'İleri'),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
