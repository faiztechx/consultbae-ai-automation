# 6-Minute Screen Recording Plan

Target: 5:15–5:45.

## 0:00–0:30 — What I built
Say:
“I built a small pipeline that merges three messy sources into SQLite, an n8n duplicate-alert workflow, and an audio collection app that stores audio metadata.”

Show the repo tree.

## 0:30–1:30 — Merge
Run:

```bash
python scripts/merge_csvs.py
```

Show:
- source row counts;
- canonical people count;
- one example where multiple source rows map to one person;
- `data/data_quality_report.md`.

Say why email/phone are stronger identity signals than name alone.

## 1:30–2:20 — n8n
Open the imported workflow.

Show:
Webhook → HTTP Request → IF → Email Send → Respond.

Trigger it with a duplicate payload and show the duplicate response/email.

## 2:20–4:20 — Audio app
Open the form.

Enter a name and phone, upload/record audio, submit.

Show:
- successful submission;
- audio player;
- duration;
- sample rate;
- bitrate;
- loudness.

Refresh/show the submissions list.

## 4:20–5:15 — Hard decisions
Explain:
1. conservative entity matching;
2. FFmpeg for cross-format audio metadata;
3. n8n calling a small HTTP endpoint rather than turning the automation into pure code.

## 5:15–5:45 — Data quality + close
Show one real issue from the generated report and what the pipeline did about it.

Do not spend time explaining every file.
