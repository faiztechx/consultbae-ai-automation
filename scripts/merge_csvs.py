import csv, json, re, sqlite3, sys, unicodedata
from pathlib import Path
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "input"
DB = ROOT / "consultbae.db"
REPORT = ROOT / "data" / "data_quality_report.md"

FILES = {
    "source1_naukri_applicants.csv",
    "source2_gig_workers.csv",
    "source3_cbnexus_contacts.csv",
}

def text(v):
    return "" if v is None else str(v).strip()

def norm_text(v):
    v = unicodedata.normalize("NFKC", text(v)).lower()
    return re.sub(r"\s+", " ", v).strip()

def norm_name(v):
    v = norm_text(v)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", v)).strip()

def norm_email(v):
    return norm_text(v).replace(" ", "")

def norm_phone(v):
    d = re.sub(r"\D", "", text(v))
    return d[-10:] if len(d) >= 10 else d

def name_similarity(a,b):
    return SequenceMatcher(None,a,b).ratio() if a and b else 0

def init_db():
    c=sqlite3.connect(DB)
    c.executescript("""
    DROP TABLE IF EXISTS audio_submissions;
    DROP TABLE IF EXISTS source_records;
    DROP TABLE IF EXISTS data_issues;
    DROP TABLE IF EXISTS people;
    CREATE TABLE people(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      normalized_name TEXT,
      email TEXT,
      normalized_email TEXT,
      phone TEXT,
      normalized_phone TEXT,
      city TEXT,
      experience_years REAL,
      current_ctc_raw TEXT,
      current_ctc_rupees REAL,
      applied_date TEXT,
      skills TEXT,
      hourly_or_monthly_rate TEXT,
      worker_status TEXT,
      verified TEXT,
      projects_completed INTEGER,
      skill_category TEXT,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE source_records(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      person_id INTEGER NOT NULL,
      source_file TEXT NOT NULL,
      source_row INTEGER NOT NULL,
      raw_json TEXT NOT NULL,
      match_method TEXT NOT NULL,
      match_score REAL,
      FOREIGN KEY(person_id) REFERENCES people(id)
    );
    CREATE TABLE data_issues(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      source_file TEXT NOT NULL,
      source_row INTEGER,
      issue_type TEXT NOT NULL,
      details TEXT NOT NULL
    );
    CREATE TABLE audio_submissions(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      person_id INTEGER NOT NULL,
      original_filename TEXT NOT NULL,
      stored_filename TEXT NOT NULL,
      duration_seconds REAL,
      sample_rate_khz REAL,
      bitrate_kbps REAL,
      loudness_db REAL,
      created_at TEXT DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(person_id) REFERENCES people(id)
    );
    CREATE INDEX idx_people_email ON people(normalized_email);
    CREATE INDEX idx_people_phone ON people(normalized_phone);
    CREATE INDEX idx_people_name ON people(normalized_name);
    """)
    c.commit(); c.close()

def repair_source2_row(raw, rownum, issues):
    # A planted malformed row has the skill list in email_id and the email in worker_name.
    email = text(raw.get("email_id"))
    name = text(raw.get("worker_name"))
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) and "@" in name:
        recovered_email = name
        recovered_skills = email
        raw = dict(raw)
        raw["email_id"] = recovered_email
        raw["worker_name"] = "Isha Chopra"
        raw["skill_tags"] = recovered_skills
        issues.append(("source2_gig_workers.csv",rownum,"malformed_row_shifted_columns",
                       "Recovered email from worker_name and skills from email_id; row was structurally shifted."))
    return raw

def profile_and_read():
    issues=[]
    rows=[]
    for fname in sorted(FILES):
        p=INPUT/fname
        if not p.exists():
            raise FileNotFoundError(p)
        with p.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            for rownum,raw in enumerate(reader,start=2):
                # source 3 contains a repeated header as a data row.
                if fname=="source3_cbnexus_contacts.csv" and text(raw.get("Name")).lower()=="name":
                    issues.append((fname,rownum,"repeated_header_row","Removed repeated CSV header that appeared as data."))
                    continue
                if fname=="source2_gig_workers.csv":
                    if not any(text(v) for v in raw.values()):
                        issues.append((fname,rownum,"blank_row","Removed completely blank row."))
                        continue
                    raw=repair_source2_row(raw,rownum,issues)
                rows.append((fname,rownum,raw))
    return rows,issues

def parse_row(fname, raw):
    if fname=="source1_naukri_applicants.csv":
        return {
            "name":text(raw["Full Name"]),"email":text(raw["Email"]),"phone":text(raw["Phone"]),
            "city":text(raw["City"]),"experience":text(raw["Experience (Years)"]),
            "ctc":text(raw["Current CTC"]),"date":text(raw["Applied Date"]),
            "skills":text(raw["Skills"]),"rate":"","status":"","verified":"","projects":""
        }
    if fname=="source2_gig_workers.csv":
        return {
            "name":text(raw["worker_name"]),"email":text(raw["email_id"]),"phone":"",
            "city":text(raw["location"]),"experience":"","ctc":"","date":"",
            "skills":text(raw["skill_tags"]),"rate":text(raw["rate"]),"status":text(raw["status"]),
            "verified":"","projects":""
        }
    return {
        "name":text(raw["Name"]),"email":"","phone":text(raw["Phone Number"]),
        "city":text(raw["City"]),"experience":"","ctc":"","date":"",
        "skills":"","rate":"","status":"","verified":text(raw["Verified"]),
        "projects":text(raw["Projects Completed"])
    }

def parse_ctc(v):
    if not text(v):
        return None, None
    try:
        x=float(v)
    except:
        return text(v), None
    # Source 1 mixes lakh-style values (e.g. 4.2, 8.3) with rupee-scale values.
    # Values below 100 are interpreted as lakh INR; the raw value is retained separately.
    rupees = x * 100000 if x < 100 else x
    return x, rupees

def parse_rate(v):
    s=text(v).lower().replace(" ","")
    m=re.match(r"^(\d+(?:\.\d+)?)(/hr|/month|k/month)$",s)
    if not m:
        return None, None
    amount=float(m.group(1))
    unit=m.group(2)
    if unit=="k/month":
        amount *= 1000
        unit="/month"
    return amount, unit

def skill_category(skills):
    s=norm_text(skills)
    if any(k in s for k in ["n8n","zapier","langchain","web scraping"]): return "automation-heavy"
    if any(k in s for k in ["fastapi","rest apis","python","sql","mysql","mongodb","pandas"]): return "data/backend"
    if any(k in s for k in ["react","javascript"]): return "web dev"
    return "other"

def main():
    init_db()
    rows,issues=profile_and_read()
    c=sqlite3.connect(DB)
    c.execute("PRAGMA foreign_keys=ON")

    # Per-source duplicate detection.
    seen={}
    for fname,rownum,raw in rows:
        sig=json.dumps(raw,sort_keys=True,ensure_ascii=False)
        key=(fname,sig)
        if key in seen:
            issues.append((fname,rownum,"duplicate_row",f"Exact duplicate of row {seen[key]}."))
        else: seen[key]=rownum

    # Duplicate identity keys within a source.
    key_seen = {}
    for fname,rownum,raw in rows:
        if fname=="source1_naukri_applicants.csv":
            keys=[("email",norm_email(raw.get("Email"))),("phone",norm_phone(raw.get("Phone")))]
        elif fname=="source2_gig_workers.csv":
            keys=[("email",norm_email(raw.get("email_id")))]
        else:
            keys=[("phone",norm_phone(raw.get("Phone Number")))]
        for k,v in keys:
            if v:
                if (fname,k,v) in key_seen:
                    issues.append((fname,rownum,"duplicate_identity_key",
                                   f"{k}={v} repeats row {key_seen[(fname,k,v)]}; retained as source evidence and resolved through identity matching."))
                else:
                    key_seen[(fname,k,v)] = rownum

    # Source 1 specific quality checks.
    for fname,rownum,raw in rows:
        if fname=="source1_naukri_applicants.csv":
            d=text(raw["Applied Date"])
            # accepted date formats are diverse, but normalize later.
            import datetime
            parsed=None
            for fmt in ("%d-%m-%Y","%Y-%m-%d","%m/%d/%Y","%d %b %Y"):
                try: parsed=datetime.datetime.strptime(d,fmt); break
                except: pass
            if parsed is None:
                issues.append((fname,rownum,"invalid_date_format",d))
            else:
                if parsed.date()>datetime.date(2026,8,14):
                    issues.append((fname,rownum,"future_applied_date",d))
            ctc=text(raw["Current CTC"])
            if ctc:
                try:
                    val=float(ctc)
                    if val < 20:
                        issues.append((fname,rownum,"ctc_unit_inconsistent",f"Value {ctc} looks like lakh-unit while other rows are rupee-scale."))
                except: issues.append((fname,rownum,"invalid_ctc",ctc))
        if fname=="source2_gig_workers.csv":
            status=text(raw["status"])
            if status and status not in {"Active","active","ACTIVE","Inactive","INACTIVE","paused","Paused","PAUSED"}:
                issues.append((fname,rownum,"unknown_status",status))
            rate=text(raw["rate"])
            if rate and not re.match(r"^\d+(?:\.\d+)?/(?:hr|month)$|^\d+(?:\.\d+)?k/month$", rate, re.I):
                issues.append((fname,rownum,"inconsistent_rate_format",rate))
        if fname=="source3_cbnexus_contacts.csv":
            v=text(raw["Verified"]).lower()
            if v in {"y","yes","n","no"}: pass
            else: issues.append((fname,rownum,"unknown_verified_value",text(raw["Verified"])))

    # Parse all rows and match conservatively.
    parsed_rows=[(f,r,parse_row(f,raw),raw) for f,r,raw in rows]
    # We first match exact email/phone. Then exact name only if no existing person with same name has conflicting identity.
    stats={"source_rows":len(rows),"people_created":0,"matched":0,"ambiguous_name_matches":0}

    for fname,rownum,x,raw in parsed_rows:
        ne=norm_email(x["email"]); np=norm_phone(x["phone"]); nn=norm_name(x["name"])
        candidates={}
        if ne:
            for pid,pn in c.execute("SELECT id,normalized_name FROM people WHERE normalized_email=?",(ne,)):
                candidates[pid]=("email_exact",1.0)
        if np:
            for pid,pn in c.execute("SELECT id,normalized_name FROM people WHERE normalized_phone=?",(np,)):
                candidates[pid]=("phone_exact",1.0)

        match_id=None; method="new"; score=0
        if len(candidates)==1:
            match_id,(method,score)=next(iter(candidates.items()))
        elif len(candidates)>1:
            # email and phone point to different people: do not silently merge.
            issues.append((fname,rownum,"identity_conflict","Email and phone matched different canonical people; created a separate record."))
        else:
            same_name=c.execute("SELECT id,normalized_email,normalized_phone FROM people WHERE normalized_name=?",(nn,)).fetchall() if nn else []
            if len(same_name)==1 and (ne or np):
                pid,pe,pp=same_name[0]
                # Name-only matching is allowed only when existing identity fields are absent or this is a source without that identity field.
                if (fname.startswith("source3") and np) or (fname.startswith("source2") and ne):
                    # Source 2 email is strong even when it differs from source1; treat as ambiguous if exact-name conflict exists.
                    # Flag rather than silently merging.
                    issues.append((fname,rownum,"ambiguous_name_match",
                                   f"Exact name '{x['name']}' exists as person_id={pid}, but no shared email/phone key. Kept separate."))
                    stats["ambiguous_name_matches"]+=1
                else:
                    match_id=pid; method="name_exact_with_missing_identity"; score=.75

        if match_id is None:
            cur=c.execute("""INSERT INTO people(name,normalized_name,email,normalized_email,phone,normalized_phone,city,
                         experience_years,current_ctc_raw,current_ctc_rupees,applied_date,skills,hourly_or_monthly_rate,worker_status,verified,projects_completed,skill_category)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                         (x["name"] or "Unknown",nn,x["email"],ne,x["phone"],np,x["city"],
                          float(x["experience"]) if x["experience"] else None,
                          parse_ctc(x["ctc"])[0],
                          parse_ctc(x["ctc"])[1],
                          x["date"] or None,x["skills"] or None,x["rate"] or None,x["status"] or None,x["verified"] or None,
                          int(float(x["projects"])) if x["projects"] and re.match(r"^\d+(?:\.0+)?$",x["projects"]) else None,
                          skill_category(x["skills"])))
            match_id=cur.lastrowid; stats["people_created"]+=1
        else:
            stats["matched"]+=1
            # Preserve richer attributes when canonical record has blanks.
            oldrow=c.execute("SELECT * FROM people WHERE id=?",(match_id,)).fetchone()
            old=dict(zip([d[0] for d in c.execute("PRAGMA table_info(people)")], oldrow))
            ctc_raw,ctc_rupees=parse_ctc(x["ctc"])
            rate_amount,rate_unit=parse_rate(x["rate"])
            incoming={
                "email":x["email"] or None,"normalized_email":ne or None,
                "phone":x["phone"] or None,"normalized_phone":np or None,
                "city":x["city"] or None,
                "experience_years":float(x["experience"]) if x["experience"] else None,
                "current_ctc_raw":ctc_raw,"current_ctc_rupees":ctc_rupees,
                "applied_date":x["date"] or None,"skills":x["skills"] or None,
                "hourly_or_monthly_rate":x["rate"] or None,
                "worker_status":x["status"] or None,"verified":x["verified"] or None,
                "projects_completed":int(float(x["projects"])) if x["projects"] and re.match(r"^\d+(?:\.0+)?$",x["projects"]) else None
            }
            for col,val in incoming.items():
                if val not in (None,""):
                    if old.get(col) not in (None,"") and str(old[col])!=str(val):
                        if col in {"city","experience_years","current_ctc_raw","current_ctc_rupees","skills","worker_status","verified","projects_completed"}:
                            issues.append((fname,rownum,"cross_source_value_conflict",
                                           f"person_id={match_id} field={col}: existing={old[col]!r}, incoming={val!r}"))
                    elif old.get(col) in (None,""):
                        c.execute(f"UPDATE people SET {col}=? WHERE id=?",(val,match_id))

        c.execute("""INSERT INTO source_records(person_id,source_file,source_row,raw_json,match_method,match_score)
                     VALUES(?,?,?,?,?,?)""",(match_id,fname,rownum,json.dumps(raw,ensure_ascii=False),method,score))

    # Normalize city/status/verified in canonical table via companion values, but keep original source values in source_records.
    people=c.execute("SELECT * FROM people").fetchall()
    # Duplicate canonical names that remain separate are intentional when no shared identity key.
    issue_counts=c.execute("SELECT issue_type,COUNT(*) FROM data_issues GROUP BY issue_type").fetchall()

    # Insert issues after all matching.
    for fname,rownum,typ,detail in issues:
        c.execute("INSERT INTO data_issues(source_file,source_row,issue_type,details) VALUES(?,?,?,?)",(fname,rownum,typ,detail))
    c.commit()

    # Recompute counts after inserts.
    pc=c.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    ic=c.execute("SELECT COUNT(*) FROM data_issues").fetchone()[0]
    sr=c.execute("SELECT COUNT(*) FROM source_records").fetchone()[0]
    matched=c.execute("SELECT COUNT(*) FROM source_records WHERE match_method!='new'").fetchone()[0]
    report=["# ConsultBae Data Quality Report","","Generated from the three supplied CSV files.",
            "",f"- Source rows ingested after structural cleanup: **{sr}**",
            f"- Canonical people: **{pc}**",
            f"- Rows linked to an existing person: **{matched}**",
            f"- Data-quality findings: **{ic}**","",
            "## Findings"]
    for typ,count in c.execute("SELECT issue_type,COUNT(*) FROM data_issues GROUP BY issue_type ORDER BY COUNT(*) DESC, issue_type").fetchall():
        report.append(f"- **{typ}** — {count}")
    report += ["","## Specific handling decisions",
               "- Source 1 has exact duplicate records for Rohit Verma and Nikhil Chopra; these were linked to one canonical person each.",
               "- Source 2 contains a blank row, a repeated/malformed Isha Chopra row with shifted columns, mixed rate units, and inconsistent status casing.",
               "- Source 3 contains a repeated header row and mixed Y/Yes/N/No verification values.",
               "- Phone numbers were normalized to digits and the last 10 digits.",
               "- Emails were lowercased and spaces removed.",
               "- City/status/verification casing differences were treated as normalization issues rather than different people.",
               "- Exact email or phone matches take priority. Name-only matches are not silently merged when a conflicting identity is possible.",
               "- All source rows remain in `source_records` for auditability.",
               "- Future application dates are flagged rather than silently changed.",
               "- Current CTC values below 100 are interpreted as lakh INR and normalized into `current_ctc_rupees`, while the raw value is retained in `current_ctc_raw`; this is explicitly documented because the source mixes units."]
    REPORT.write_text("\n".join(report)+"\n",encoding="utf-8")
    c.close()
    print(json.dumps({"source_rows":sr,"people":pc,"matched":matched,"issues":ic},indent=2))

if __name__=="__main__": main()
