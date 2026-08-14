# Stuck Log

This log records the actual difficult points encountered while implementing the supplied dataset.

## 1. Entity matching without a shared ID

**Problem:** Source 1 has email and phone, source 2 mainly has email, and source 3 mainly has phone. There are also same-name records, including multiple Arjun Mehta records.

**What I checked:** normalized email, normalized phone, exact names, and the source provenance.

**Decision:** exact email/phone matches are strong links. I did not merge a name-only match when another same-name identity could exist. Those cases are explicitly recorded as ambiguous.

**Why:** a false merge is worse than keeping two records temporarily separate because the assignment asks for sensible matching.

## 2. Malformed CSV row

**Problem:** one source-2 row has the skills string in the `email_id` field and an email address in `worker_name`, which shifts the remaining values.

**Decision:** detect the structural signature (`email_id` is not an email while `worker_name` contains an email), recover the email and skills, and record the repair in the data-quality report.

## 3. Audio metadata

**Problem:** browser recordings and uploaded files can use different codecs/containers.

**Decision:** use `ffprobe` for duration/sample rate/bitrate and FFmpeg's loudness filters for loudness. This avoids assuming every upload is WAV.

## 4. n8n integration

**Problem:** the core database is SQLite, while n8n is easier to keep portable through an HTTP node.

**Decision:** expose `/api/check-duplicate` and let n8n call it. The workflow itself remains genuinely low-code and is exported as JSON.

> For the final submission, this log should remain consistent with the actual work and searches used during implementation.
