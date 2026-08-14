## \# ConsultBae AI Automation Take-Home

##### 

##### This repository implements the assignment in five parts:

##### \- Merge three messy CSV sources into one SQLite database.

##### \- No-code/low-code automation using n8n for duplicate alerts.

##### \- Mini audio collection app with browser upload/recording, audio metadata extraction, storage, and a submissions view.

##### \- Data quality report generated from the three source CSVs.

##### \- Stretch note for a 5,000-worker weekend launch.

##### 

##### > The three supplied CSV files are included under `data/input/`. The merge pipeline processes the files, handles the observed data-quality issues, creates canonical people records, and generates `data/data\_quality\_report.md`.

##### 

##### \## 1. Run locally

### Requirements

* Python 3.11+
* FFmpeg installed and available as `ffmpeg` and `ffprobe`
* Git

### Setup

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

The supplied files are already under `data/input/`. Then:

```bash
python scripts/merge\_csvs.py
python scripts/init\_db.py
python -m flask --app app.main run --debug
```

Open `http://127.0.0.1:5000`.

## 2\. Merge pipeline

Run:

```bash
python scripts/merge\_csvs.py
```

The pipeline:

* repairs the known structurally shifted source-2 row;
* removes the blank source-2 row and repeated source-3 header;
* normalizes names, phones and emails;
* detects exact duplicate source rows;
* creates one canonical person per strong email/phone match;
* flags ambiguous name-only matches instead of silently merging them;
* preserves source provenance;
* records data-quality findings;
* writes SQLite to `consultbae.db`;
* writes `data/data\_quality\_report.md`.

### Matching approach

The order is deliberately conservative:

1. exact normalized email;
2. exact normalized phone;
3. exact phone + compatible name;
4. exact email local part + compatible name;
5. fuzzy name only when there is enough supporting evidence;
6. otherwise create a new person.

The pipeline avoids using name-only matching as a hard identity key because common names can collide.

## 3\. n8n automation

Import:

`n8n/duplicate\_alert\_workflow.json`

The workflow is:

**Webhook → HTTP Request to `/api/check-duplicate` → IF duplicate → Email Send → Respond to Webhook**

It is intentionally a real n8n workflow rather than a Python-only replacement.

After import:

1. Set the HTTP Request URL to your deployed/local app.
2. Configure SMTP credentials in the Email Send node.
3. Activate the workflow.
4. POST a JSON body such as:

```json
{
  "name": "Asha Khan",
  "phone": "+91 98765 43210",
  "email": "asha@example.com"
}
```

The app endpoint returns whether a likely duplicate exists.

## 4\. Audio app

The form accepts:

* name
* phone
* audio file

The backend stores:

* original file
* duration
* sample rate in kHz
* bitrate
* loudness in dB
* submission timestamp
* linked person record

The submissions page has an HTML audio player and shows the extracted properties.

FFmpeg is used because browser recordings may be WebM/Opus while uploads may be WAV/MP3/M4A.

## 5\. Data issues report



After processing the three supplied CSV files, the pipeline found 42 data-quality findings.



The generated report is:



`data/data\_quality\_report.md`



Summary:



\- CTC unit inconsistent: 21

\- Ambiguous name match: 6

\- Future applied date: 6

\- Duplicate identity key: 4

\- Blank row: 1

\- Inconsistent rate format: 1

\- Malformed row with shifted columns: 1

\- Repeated header row: 1

\- Unknown status: 1



The pipeline normalizes phone numbers and emails, handles structural problems, preserves source records for auditability, uses conservative identity matching, and flags future dates rather than silently changing them.



The complete findings and handling decisions are documented in `data/data\_quality\_report.md`.6. Stuck log

See `STUCK\_LOG.md`. Replace the examples with the exact searches/AI prompts you actually used while completing the assignment. The assignment explicitly says the stuck log should be honest and specific.

## 7\. Six-minute recording plan

See `VIDEO\_SCRIPT.md`.

Keep the recording under 6 minutes and show:

1. repository structure;
2. merge command and resulting counts;
3. one example of messy records becoming one person;
4. n8n workflow running;
5. audio upload end-to-end;
6. submissions table with extracted metadata;
7. two or three design decisions;
8. one data-quality issue you caught.

## 8\. Git history

The assignment says they inspect commit history. Do not make one giant final commit. Use small commits, for example:

```bash
git init
git add README.md scripts/merge\_csvs.py
git commit -m "build CSV merge pipeline"

git add app
git commit -m "add audio collection app"

git add n8n
git commit -m "add n8n duplicate alert"

git add data/data\_quality\_report.md
git commit -m "document data quality findings"
```

Then push the repository to GitHub.

## Submission

The assignment asks for:

* GitHub repo link
* screen-recording/video link
* README with setup + data issues
* stuck log

Reply to the assignment email with the GitHub URL and video URL before the 48-hour deadline.

Source: ConsultBae assignment PDF, especially the submission requirements and AI-use note.

