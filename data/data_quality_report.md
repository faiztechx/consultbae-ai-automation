# ConsultBae Data Quality Report

Generated from the three supplied CSV files.

- Source rows ingested after structural cleanup: **103**
- Canonical people: **60**
- Rows linked to an existing person: **43**
- Data-quality findings: **42**

## Findings
- **ctc_unit_inconsistent** — 21
- **ambiguous_name_match** — 6
- **future_applied_date** — 6
- **duplicate_identity_key** — 4
- **blank_row** — 1
- **inconsistent_rate_format** — 1
- **malformed_row_shifted_columns** — 1
- **repeated_header_row** — 1
- **unknown_status** — 1

## Specific handling decisions
- Source 1 has exact duplicate records for Rohit Verma and Nikhil Chopra; these were linked to one canonical person each.
- Source 2 contains a blank row, a repeated/malformed Isha Chopra row with shifted columns, mixed rate units, and inconsistent status casing.
- Source 3 contains a repeated header row and mixed Y/Yes/N/No verification values.
- Phone numbers were normalized to digits and the last 10 digits.
- Emails were lowercased and spaces removed.
- City/status/verification casing differences were treated as normalization issues rather than different people.
- Exact email or phone matches take priority. Name-only matches are not silently merged when a conflicting identity is possible.
- All source rows remain in `source_records` for auditability.
- Future application dates are flagged rather than silently changed.
- Current CTC values below 100 are interpreted as lakh INR and normalized into `current_ctc_rupees`, while the raw value is retained in `current_ctc_raw`; this is explicitly documented because the source mixes units.
