import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from saving_budget.models import StatementAIRead
from saving_budget.statements.registry import BANK_LABELS
from saving_budget.statements.samples import FIXTURE_VERSION


class Command(BaseCommand):
    help = (
        "Report on statements read again by Claude (StatementAIRead): where the engine fails, Claude's analysis "
        "(causes, suggested engine fixes, unknown labels). --export writes verified reads as sample fixtures "
        "(masked input + Claude's checked result as expected) for `check_statements --dir <dir>`."
    )

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30)
        parser.add_argument("--out", help="Write the Markdown report to this file (default: stdout)")
        parser.add_argument("--export", nargs="?", const=str(Path(settings.BASE_DIR) / "statement_samples" / "ai"),
                            help="Export adopted reads as fixtures (default dir: statement_samples/ai)")

    def handle(self, *args, days, out, export, **options):
        since = timezone.now() - timedelta(days=days)
        reads = list(StatementAIRead.objects.filter(created_at__gte=since).order_by("created_at"))
        report = self.report(reads, days)
        if out:
            Path(out).write_text(report, encoding="utf-8")
            self.stdout.write(f"Report: {out} ({len(reads)} reads)")
        else:
            self.stdout.write(report)
        if export:
            self.export(reads, Path(export))

    # ------------------------------------------------------------------ report
    def report(self, reads, days) -> str:
        lines = [f"# Ekstre okuma raporu (Claude ile ikinci okuma) — son {days} gün",
                 f"_Oluşturuldu: {timezone.localtime():%Y-%m-%d %H:%M}_", ""]
        if not reads:
            return "\n".join(lines + ["Bu dönemde Claude'a giden ekstre yok."])
        outcome = Counter(r.outcome or r.status for r in reads)
        cost = sum((r.cost_usd or Decimal(0) for r in reads), Decimal(0))
        durations = [r.duration_ms for r in reads if r.duration_ms]
        lines += ["## Özet",
                  f"- Toplam: **{len(reads)}** (motor hata: {sum(r.reason == 'failed' for r in reads)}, "
                  f"motor tutmadı: {sum(r.reason == 'mismatch' for r in reads)})",
                  "- Sonuç: " + ", ".join(f"{k or '-'} {v}" for k, v in outcome.most_common()),
                  f"- Claude süresi ort.: {sum(durations) / len(durations) / 1000:.1f} sn" if durations else "- Süre: -",
                  f"- Abonelik karşılığı tahmini maliyet: ${cost:.2f}", ""]

        groups = defaultdict(list)
        for r in reads:
            groups[(r.bank or "?", r.statement_type or "?", r.file_type)].append(r)
        lines += ["## Banka / tür", "| Banka | Tür | Dosya | Adet | Claude kullanıldı | Motor kaldı | Okunamadı |",
                  "|---|---|---|---|---|---|---|"]
        for (bank, kind, ftype), items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            c = Counter(i.outcome for i in items)
            lines.append(f"| {BANK_LABELS.get(bank, bank)} | {kind} | {ftype} | {len(items)} | {c['adopted']} | "
                         f"{c['engine_kept']} | {c['not_read']} |")
        lines.append("")

        analysed = [r for r in reads if r.analysis_status == "done" and isinstance(r.analysis, dict)]
        lines += [f"## Motorun hata nedenleri ({len(analysed)} analiz)"]
        causes = Counter(c.get("category", "other") for r in analysed for c in r.analysis.get("causes", []))
        lines += [f"- **{k}**: {v}" for k, v in causes.most_common()] or ["- (henüz analiz yok)"]
        lines.append("")

        lines += ["## Önerilen düzeltmeler (alana göre)"]
        by_area = defaultdict(Counter)
        examples = {}
        for r in analysed:
            for fix in r.analysis.get("fixes", []):
                key = fix.get("suggestion", "").strip()
                if key:
                    by_area[fix.get("area", "other")][key] += 1
                    examples.setdefault(key, fix.get("example", ""))
        for area, fixes in sorted(by_area.items(), key=lambda kv: -sum(kv[1].values())):
            lines.append(f"### {area}")
            for suggestion, n in fixes.most_common(15):
                example = f" — _örnek: {examples[suggestion][:160]}_" if examples.get(suggestion) else ""
                lines.append(f"- ({n}×) {suggestion}{example}")
        if not by_area:
            lines.append("- (yok)")
        lines.append("")

        labels = Counter((l.get("text", "").strip(), l.get("meaning", "").strip())
                         for r in analysed for l in r.analysis.get("new_labels", []) if l.get("text"))
        lines += ["## Motorun bilmediği etiketler (vocabulary.py adayları)"]
        lines += [f"- ({n}×) `{text}` → {meaning}" for (text, meaning), n in labels.most_common(40)] or ["- (yok)"]
        lines.append("")

        lines += ["## Tek tek", "| Tarih | Banka | Tür | Neden | Sonuç | Claude kontrol | Analiz |",
                  "|---|---|---|---|---|---|---|"]
        for r in reversed(reads):
            summary = (r.analysis or {}).get("summary", "") if isinstance(r.analysis, dict) else ""
            lines.append(f"| {timezone.localtime(r.created_at):%m-%d %H:%M} | {BANK_LABELS.get(r.bank, r.bank or '?')} | "
                         f"{r.statement_type or '?'} | {r.reason} | {r.outcome or r.status} | "
                         f"{r.claude_check_status or '-'} | {summary[:140].replace('|', '/')} |")
        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------ export
    def export(self, reads, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        written = 0
        for r in reads:
            if r.outcome != "adopted" or not r.claude_result:
                continue
            period = (r.claude_result.get("period") or [None, None])[1] or "nodate"
            name = f"ai-{r.claude_result.get('bank') or 'other'}-{r.claude_result.get('statement_type')}-{period}-" \
                   f"{r.file_type}-{str(r.pk)[-6:]}"
            fixture = {"version": FIXTURE_VERSION, **r.masked_input, "created": date.today().isoformat(),
                       "source": f"StatementAIRead {r.pk}"}
            (folder / f"{name}.json").write_text(json.dumps(fixture, ensure_ascii=False), encoding="utf-8")
            (folder / f"{name}.expected.json").write_text(json.dumps(r.claude_result, ensure_ascii=False, indent=1),
                                                          encoding="utf-8")
            written += 1
        self.stdout.write(f"Exported {written} sample(s) to {folder} -> check_statements --dir {folder}")
