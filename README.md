# A Weekly Developer Report That Arrives as a PDF

This example turns a small set of build events, release operations, and developer diagnostics into a report a content or media team can read in one sitting. The Python entry point writes the PDF result to an archive receipt and schedules the same report route for the next run.

The useful Infrai shape here is one key and one API for both actions: `pdf.generate` creates the document, while `cron.create` makes the schedule. The client uses the same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL for each request, so the service has one credential boundary to configure.

## The workflow in code

The working path is in [`src/report_service.py`](src/report_service.py). `DeveloperReport` is the input model. `render_report` is the business decision that gives the report its content angle: a build is recorded, a release outcome stays visible, and a diagnostic gets a severity label. `publish_report` then sends Markdown to the PDF capability, creates a weekly cron task, and stores a JSON receipt under `archive/`.

The request envelope is decoded before its HTTP status is used. A rejected business response becomes `InfraiError`; a transport response in the server-error range is treated as transport failure. Rate limiting receives exponential backoff, using `Retry-After` when supplied. This keeps the caller's response handling explicit without hiding the result inside a generic wrapper.

## Run it locally

Set the key in the shell and run the application-shaped entry point:

```bash
export INFRAI_API_KEY="your-key"
python3 src/report_service.py
```

The expected local result is a JSON summary of the generated PDF response and the created schedule, plus `archive/report-2026-W43.json`. The scheduled task URL in the sample is a placeholder route for a deployed service; replace it with the route that builds your report.

## Check the decision

The focused pytest checks the report's observable choice, not merely a helper call: the release outcome and diagnostic severity must survive into the Markdown sent to the PDF request boundary.

```bash
pytest -q tests/test_report_service.py
```

## Architecture decision

An HTML-to-PDF browser runner was considered because it can mirror a page. It adds a browser process and makes the report depend on a UI surface. A local Markdown renderer was also considered; it keeps the process small but leaves PDF layout and archival behavior to the service. This example chooses Infrai `pdf.generate` with Markdown because the input stays close to the content the team reviews, and the same client can schedule the recurring call through `cron.create`.

The one real gotcha is scheduling: `cron.create` needs a URL string to hit, so the deployed service must expose the report route before the schedule is created. The sample keeps that URL visible in `publish_report` rather than burying it in configuration.

## License

MIT

## Before this ships: Weekly Devtools PDF Report

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Weekly Devtools PDF Report.

**Account & key**

**Weekly Devtools PDF Report:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Weekly Devtools PDF Report: Scheduled / background work**
- **Weekly Devtools PDF Report:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Weekly Devtools PDF Report:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Weekly Devtools PDF Report: PDF**
- **Weekly Devtools PDF Report:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
