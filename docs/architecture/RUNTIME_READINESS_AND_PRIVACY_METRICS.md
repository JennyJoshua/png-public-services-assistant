# Runtime readiness and privacy-preserving metrics

## Health and readiness

- \`/api/v1/health\` is a liveness endpoint: it confirms the API process responds.
- \`/api/v1/ready\` is a readiness endpoint: it returns 200 only after startup has loaded at least one active approved-source page from the selected source store. Otherwise it returns 503.
- The existing Render health-check path is not changed automatically. The owner may choose to configure Render to use readiness after confirming the desired platform behaviour.

## Admin metrics

\`/api/v1/metrics\` is protected by the same bearer token as \`/sources-status\` (\`SOURCES_STATUS_TOKEN\`). It returns aggregate request latency/status counts, model call outcome counters, source-cache counts and startup readiness.

The source-status endpoint also labels its rows as legacy in-memory fetch status. In database mode those rows are marked unavailable rather than fabricated; the actual active-page count is reported separately by readiness and metrics.

The metrics deliberately exclude:
- user questions and conversation history;
- retrieved page text and answer content;
- client IP addresses;
- API keys, bearer tokens and provider response bodies.

Metrics are held in process memory only and reset on restart. They are diagnostic signals, not durable analytics or an external alerting service. Source governance/freshness monitoring remains in the scheduled GitHub Actions workflow.

## Operational boundaries

The application has no production packaged-index runtime dependency under the adopted web-first v1.1 architecture. Index-probe failures therefore do not affect application readiness. No conversation content is persisted by this metrics layer.
