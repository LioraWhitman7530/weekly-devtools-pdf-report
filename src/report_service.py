"""Periodic developer-tools report workflow."""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned by the API."""

    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class BuildEvent:
    name: str
    status: str
    commit: str
    duration_seconds: int


@dataclass(frozen=True)
class ReleaseOperation:
    version: str
    environment: str
    outcome: str
    operator: str


@dataclass(frozen=True)
class Diagnostic:
    area: str
    severity: str
    message: str


@dataclass(frozen=True)
class DeveloperReport:
    period: str
    build_events: tuple[BuildEvent, ...]
    releases: tuple[ReleaseOperation, ...]
    diagnostics: tuple[Diagnostic, ...]


def render_report(report: DeveloperReport) -> str:
    """Render the creator-facing report body before it becomes a PDF."""
    lines = [f"# Developer tools report: {report.period}", "", "## Build events", ""]
    for event in report.build_events:
        lines.append(
            f"- `{event.name}`: {event.status}; commit `{event.commit}`; "
            f"{event.duration_seconds}s"
        )
    lines.extend(["", "## Release operations", ""])
    for release in report.releases:
        lines.append(
            f"- `{release.version}` to {release.environment}: {release.outcome} "
            f"({release.operator})"
        )
    lines.extend(["", "## Developer-facing diagnostics", ""])
    for diagnostic in report.diagnostics:
        lines.append(f"- **{diagnostic.severity}** {diagnostic.area}: {diagnostic.message}")
    return "\n".join(lines) + "\n"


class InfraiClient:
    def __init__(
        self,
        key: str,
        base_url: str = "https://api.infrai.cc/v1",
        opener: Callable[..., Any] = urlopen,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.key = key
        self.base_url = base_url.rstrip("/")
        self.opener = opener
        self.sleep = sleep

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(4):
            request = Request(
                f"{self.base_url}{path}",
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                response = self.opener(request, timeout=30)
                status = getattr(response, "status", 200)
                raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    self.sleep(delay)
                    continue
                if status >= 500:
                    raise RuntimeError(f"Infrai transport response: {status}") from exc
            except URLError as exc:
                raise RuntimeError("Infrai transport could not connect") from exc

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("Infrai request retry budget exhausted")

    def generate_pdf(self, markdown: str) -> dict[str, Any]:
        return self._post(
            "/v1/pdf/generate",
            {"markdown": markdown, "page_size": "A4", "orientation": "portrait", "store": True},
        )

    def schedule_report(self, task_url: str, cron_expr: str = "0 9 * * 1") -> dict[str, Any]:
        return self._post("/v1/cron/create", {"cron_expr": cron_expr, "task": task_url})


def publish_report(report: DeveloperReport, archive_dir: Path, task_url: str) -> dict[str, Any]:
    key = os.environ["INFRAI_API_KEY"]
    client = InfraiClient(key, base_url="https://api.infrai.cc/v1")
    markdown = render_report(report)
    pdf_result = client.generate_pdf(markdown)
    schedule_result = client.schedule_report(task_url)
    archive_dir.mkdir(parents=True, exist_ok=True)
    receipt = {"report": asdict(report), "pdf": pdf_result, "schedule": schedule_result}
    receipt_path = archive_dir / f"report-{report.period}.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


def sample_report() -> DeveloperReport:
    return DeveloperReport(
        period="2026-W43",
        build_events=(BuildEvent("creator-dashboard", "passed", "a81f2c", 184),),
        releases=(ReleaseOperation("2.4.0", "production", "published", "Mina"),),
        diagnostics=(Diagnostic("asset pipeline", "info", "Three preview thumbnails are waiting for review."),),
    )


if __name__ == "__main__":
    result = publish_report(sample_report(), Path("archive"), "https://example.test/reports/weekly")
    print(json.dumps({"pdf": result["pdf"], "schedule": result["schedule"]}, indent=2))
