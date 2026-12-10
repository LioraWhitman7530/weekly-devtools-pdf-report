from pathlib import Path

from src.report_service import DeveloperReport, Diagnostic, BuildEvent, ReleaseOperation, render_report


def test_report_keeps_release_decision_visible(tmp_path: Path) -> None:
    report = DeveloperReport(
        period="2026-W43",
        build_events=(BuildEvent("media-preview", "passed", "abc123", 42),),
        releases=(ReleaseOperation("1.8.0", "staging", "held", "Kai"),),
        diagnostics=(Diagnostic("render queue", "warning", "One item needs a source image."),),
    )

    body = render_report(report)

    assert "`1.8.0` to staging: held (Kai)" in body
    assert "**warning** render queue" in body
    assert body.startswith("# Developer tools report: 2026-W43")
