import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// Pieces shared by the game screens (Phase 8 "Gündüz" design).

/// Back button, title and an optional trailing widget (continues left, streak counter, ...).
class GameHeader extends StatelessWidget {
  const GameHeader({super.key, required this.title, this.trailing, this.back = true});

  final String title;
  final Widget? trailing;

  /// False on screens the session router decides (login without a session): nowhere to go back to.
  final bool back;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 8),
        child: Row(
          children: [
            if (back) ...[
              CircleIconButton(
                icon: Icons.chevron_left,
                tooltip: 'Geri',
                // maybePop: a screen may ask before leaving (PopScope)
                onPressed: () => context.canPop() ? Navigator.of(context).maybePop() : context.go('/home'),
              ),
              const SizedBox(width: 12),
            ],
            Expanded(child: Text(title, style: display(20), maxLines: 1, overflow: TextOverflow.ellipsis)),
            ?trailing,
          ],
        ),
      );
}

/// The jeton continues left in the run (a coin per continue; a used one turns grey).
class ContinueCoins extends StatelessWidget {
  const ContinueCoins({super.key, required this.left, required this.max});

  final int left;
  final int max;

  @override
  Widget build(BuildContext context) => Semantics(
        label: '$max devam hakkından $left kaldı',
        excludeSemantics: true,
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (var i = 0; i < max; i++)
              Padding(
                padding: const EdgeInsets.only(left: 2),
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 450),
                  transitionBuilder: (child, animation) => FadeTransition(
                    opacity: animation,
                    child: ScaleTransition(
                      scale: Tween(begin: 1.8, end: 1.0)
                          .animate(CurvedAnimation(parent: animation, curve: Curves.easeOutBack)),
                      child: child,
                    ),
                  ),
                  child: Icon(
                    Icons.toll,
                    key: ValueKey(i < left),
                    size: 20,
                    color: i < left ? LU.accent : LU.line,
                  ),
                ),
              ),
          ],
        ),
      );
}

/// White rounded panel (end of a run, intro boxes).
class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.padding = const EdgeInsets.all(20), this.margin});

  final Widget child;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry? margin;

  @override
  Widget build(BuildContext context) => Container(
        margin: margin,
        padding: padding,
        decoration: BoxDecoration(color: LU.surface, borderRadius: BorderRadius.circular(24), boxShadow: LU.shadow),
        child: child,
      );
}

/// Error text + retry button, centered.
class GameMessage extends StatelessWidget {
  const GameMessage({super.key, required this.text, required this.action, required this.onAction});

  final String text;
  final String action;
  final VoidCallback onAction;

  @override
  Widget build(BuildContext context) => Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Padding(padding: const EdgeInsets.all(24), child: Text(text, textAlign: TextAlign.center)),
            FilledButton(onPressed: onAction, child: Text(action)),
          ],
        ),
      );
}

/// The menu screens (profile, store, challenges, archive, sign-in) in the game screens' look: [GameHeader] over
/// [body]. Use [LuPage.list] for the usual padded, optionally pull-to-refresh list.
class LuPage extends StatelessWidget {
  const LuPage({super.key, required this.title, required this.body, this.trailing, this.back = true});

  /// A padded list (20 px sides like the game screens); [onRefresh] adds pull-to-refresh.
  LuPage.list({
    super.key,
    required this.title,
    required List<Widget> children,
    Future<void> Function()? onRefresh,
    this.trailing,
    this.back = true,
  }) : body = _list(children, onRefresh);

  final String title;
  final Widget body;
  final Widget? trailing;
  final bool back;

  static Widget _list(List<Widget> children, Future<void> Function()? onRefresh) {
    final list = ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
      children: children,
    );
    return onRefresh == null ? list : RefreshIndicator(onRefresh: onRefresh, child: list);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              GameHeader(title: title, trailing: trailing, back: back),
              Expanded(child: body),
            ],
          ),
        ),
      );
}

/// Section title of a menu screen (Space Grotesk, with the usual gap above).
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 22, bottom: 8),
        child: Text(text, style: display(17)),
      );
}

/// Rows (usually ListTiles) on one white panel, separated by hairlines.
class PanelGroup extends StatelessWidget {
  const PanelGroup({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Panel(
        padding: const EdgeInsets.symmetric(vertical: 4),
        // ListTiles paint their ink on the nearest Material: give them one above the panel's white box.
        child: Material(
          type: MaterialType.transparency,
          child: Column(
            children: [
              for (final (i, child) in children.indexed) ...[
                if (i > 0) const Divider(indent: 16, endIndent: 16),
                child,
              ],
            ],
          ),
        ),
      );
}
