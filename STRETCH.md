# Stretch: 5,000 Workers in One Weekend

The first failure point is likely **file upload/storage**, not the HTML form. Thousands of concurrent uploads can saturate a single application container's disk, bandwidth, or request workers.

Before launch I would change:

1. **Object storage:** upload directly to S3-compatible object storage using pre-signed URLs rather than storing audio on the web server.
2. **Async processing:** put uploaded files on a queue and extract metadata asynchronously. The submission API should return quickly.
3. **Database:** use managed Postgres rather than SQLite so multiple application instances can write safely.
4. **Idempotency:** give every submission an idempotency key and reject/reconcile duplicate retries.
5. **Validation:** enforce file size, duration, MIME type, and extension limits before processing.
6. **Retries:** retry metadata extraction and storage operations with bounded backoff; keep failed jobs in a dead-letter queue.
7. **Observability:** add structured logs, error tracking, queue depth, upload success rate, processing latency, and storage alerts.
8. **Cost controls:** lifecycle old audio into cheaper storage, cap upload size, and estimate egress/storage cost before launch.
9. **Scaling:** horizontally scale the API and workers independently.
10. **Backpressure:** reject or queue excess work instead of letting requests time out.

The architecture becomes:

Worker browser → pre-signed upload → object storage → submission DB row → queue → metadata worker → DB update → monitoring.
