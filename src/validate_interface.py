#!/usr/bin/env python3
"""
Virtual Sensor Monitor - interface validator and reference implementation.
All data is synthetic. Standard library only (Python 3.8+).

Usage:  python3 src/validate_interface.py          (run from the package root)

What it does
  1. Fingerprints the original input (SHA-256) so we can prove it was not modified.
  2. Validates every record against the interface contract (see interface-spec.md).
  3. Writes accepted records (+ derived `unit`, `exceeds_threshold`) and rejected records
     (+ error code and reason). Missing values are REJECTED, never silently filled in.
  4. Runs the validation test suite and writes output/validation-results.csv + validation-log.txt.
"""
import csv, hashlib, json, math, os, re, sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN, TESTS, OUT = (os.path.join(ROOT, d) for d in ("input", "tests", "output"))

FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]
# sensor -> (unit, min, max). Units/ranges are DOCUMENTED ASSUMPTIONS (data dictionary gives none).
SENSORS = {"voltage": ("V", 0.0, 100.0),
           "current": ("mA", 0.0, 100.0),
           "temperature": ("degC", -40.0, 125.0)}
STATUSES = {"open", "pending", "closed"}
ID_RE = re.compile(r"^SAMPLE-\d{4}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
OUT_FIELDS = FIELDS + ["unit", "exceeds_threshold"]

def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()

def to_number(text):
    try:
        x = float(text)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None

def check_record(row):
    """Return list of (code, field, message). Empty list == valid. First problem per field only."""
    errs = []
    if None in row:                       # more cells than header columns
        return [("E_EXTRA_FIELDS", "*", "row has more columns than the header")]
    missing = [f for f in FIELDS if row.get(f) is None or str(row[f]).strip() == ""]
    if missing:
        return [("E_MISSING_VALUE", f, "required field is empty or absent (not imputed)") for f in missing]
    if not ID_RE.match(row["sample_id"]):
        errs.append(("E_BAD_SAMPLE_ID", "sample_id", "expected SAMPLE-NNNN"))
    ts = row["timestamp"]
    ok_ts = bool(TS_RE.match(ts))
    if ok_ts:
        try: datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        except ValueError: ok_ts = False
    if not ok_ts:
        errs.append(("E_BAD_TIMESTAMP", "timestamp", "expected ISO 8601 UTC, YYYY-MM-DDTHH:MM:SSZ"))
    sensor = row["sensor"]
    if sensor not in SENSORS:
        errs.append(("E_UNKNOWN_SENSOR", "sensor", f"'{sensor}' not in {sorted(SENSORS)}"))
    if row["status"] not in STATUSES:
        errs.append(("E_BAD_STATUS", "status", f"'{row['status']}' not in {sorted(STATUSES)}"))
    for f in ("value", "threshold"):
        n = to_number(row[f])
        if n is None:
            errs.append(("E_NOT_NUMERIC", f, f"'{row[f]}' is not a finite number"))
        elif sensor in SENSORS:
            _, lo, hi = SENSORS[sensor]
            if not lo <= n <= hi:
                errs.append(("E_RANGE_VALUE" if f == "value" else "E_RANGE_THRESHOLD", f,
                             f"{n:g} outside allowed {lo:g}..{hi:g} {SENSORS[sensor][0]}"))
    return errs

def process_csv(path):
    """Return dict(file_status, file_errors, accepted[], rejected[])."""
    res = {"file_status": "OK", "file_errors": [], "accepted": [], "rejected": []}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rdr = csv.DictReader(fh)
        header = rdr.fieldnames
        if header is None:
            res.update(file_status="REJECTED", file_errors=["E_EMPTY_INPUT"]); return res
        if header != FIELDS:
            res.update(file_status="REJECTED", file_errors=["E_BAD_HEADER"]); return res
        rows = list(rdr)
    if not rows:
        res.update(file_status="REJECTED", file_errors=["E_EMPTY_INPUT"]); return res
    seen = set()
    for i, row in enumerate(rows, start=2):              # line 1 is the header
        errs = check_record(row)
        sid = row.get("sample_id")
        if not errs and sid in seen:
            errs = [("E_DUPLICATE_ID", "sample_id", "sample_id already accepted earlier in this file")]
        if errs:
            res["rejected"].append({"line": i, "row": row, "errors": errs})
        else:
            seen.add(sid)
            unit = SENSORS[row["sensor"]][0]
            flag = float(row["value"]) > float(row["threshold"])   # strictly greater
            res["accepted"].append({**row, "unit": unit, "exceeds_threshold": str(flag).lower()})
    if res["rejected"]:
        res["file_status"] = "PARTIAL"
    return res

def write_run(res, folder):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "accepted.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS); w.writeheader(); w.writerows(res["accepted"])
    with open(os.path.join(folder, "rejected.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["source_line"] + FIELDS + ["error_codes", "reasons"])
        for r in res["rejected"]:
            w.writerow([r["line"]] + [r["row"].get(k, "") for k in FIELDS] +
                       ["|".join(sorted({e[0] for e in r["errors"]})),
                        "; ".join(f"{e[1]}: {e[2]}" for e in r["errors"])])

def summarize(res):
    codes = sorted({e[0] for r in res["rejected"] for e in r["errors"]} | set(res["file_errors"]))
    return (f"file_status={res['file_status']}; accepted={len(res['accepted'])}; "
            f"rejected={len(res['rejected'])}; codes={','.join(codes) or '-'}")

# ---------------- Test suite ----------------
# (id, category, description, file, expected dict)
CASES = [
 ("T01","Normal","Supplied practice file (24 synthetic records)","input/practice-data.csv",
   dict(status="OK", ok=24, rej=0, codes=[])),
 ("T02","Normal","Boundary values: value==threshold is NOT an exceedance; range limits 0 and 100 accepted","tests/t02_boundary.csv",
   dict(status="OK", ok=3, rej=0, codes=[], flags=["false","true","false"])),
 ("T03","Empty/missing","Header only, zero data rows","tests/t03_empty_header_only.csv",
   dict(status="REJECTED", ok=0, rej=0, codes=["E_EMPTY_INPUT"])),
 ("T04","Empty/missing","Completely empty (0-byte) file","tests/t04_empty_zero_bytes.csv",
   dict(status="REJECTED", ok=0, rej=0, codes=["E_EMPTY_INPUT"])),
 ("T05","Empty/missing","One record has a blank `value`; it must be rejected, not filled in; other rows unaffected","tests/t05_missing_value.csv",
   dict(status="PARTIAL", ok=2, rej=1, codes=["E_MISSING_VALUE"])),
 ("T06","Empty/missing","Header lacks the `threshold` column","tests/t06_missing_column.csv",
   dict(status="REJECTED", ok=0, rej=0, codes=["E_BAD_HEADER"])),
 ("T07","Constraint violation","temperature = 500 degC (allowed -40..125)","tests/t07_range_violation.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_RANGE_VALUE"])),
 ("T08","Constraint violation","Unknown sensor 'pressure'","tests/t08_unknown_sensor.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_UNKNOWN_SENSOR"])),
 ("T09","Constraint violation","Status 'done' not in open/pending/closed","tests/t09_bad_status.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_BAD_STATUS"])),
 ("T10","Constraint violation","Duplicate sample_id","tests/t10_duplicate_id.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_DUPLICATE_ID"])),
 ("T11","Constraint violation","Timestamp not ISO 8601 UTC ('2026-01-01 08:00:00')","tests/t11_bad_timestamp.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_BAD_TIMESTAMP"])),
 ("T12","Constraint violation","Non-numeric value 'abc'","tests/t12_non_numeric.csv",
   dict(status="PARTIAL", ok=1, rej=1, codes=["E_NOT_NUMERIC"])),
]

def main():
    os.makedirs(OUT, exist_ok=True)
    log, rows_out, all_pass = [], [], True
    def L(s=""): log.append(s); print(s)

    L("Virtual Sensor Monitor - validation log (synthetic data)")
    L("=" * 60)

    # Original-input integrity
    orig = os.path.join(IN, "practice-data.csv")
    h_before = sha256(orig)
    L(f"Original input SHA-256 (before): {h_before}")

    # Data profile of the supplied file
    prof = process_csv(orig)
    from collections import Counter
    acc = prof["accepted"]
    L(f"Profile: {len(acc)} records; sensors={dict(Counter(r['sensor'] for r in acc))}; "
      f"status={dict(Counter(r['status'] for r in acc))}")
    for s, (u, lo, hi) in SENSORS.items():
        vals = [float(r["value"]) for r in acc if r["sensor"] == s]
        ths = [float(r["threshold"]) for r in acc if r["sensor"] == s]
        L(f"  {s:<11} n={len(vals):>2}  value {min(vals):g}..{max(vals):g}  threshold {min(ths):g}..{max(ths):g}  unit={u}")
    L(f"  exceeds_threshold=true: {sum(r['exceeds_threshold']=='true' for r in acc)} of {len(acc)}")
    ts = [r["timestamp"] for r in acc]
    L(f"  timestamps {ts[0]} .. {ts[-1]}; strictly increasing={ts == sorted(set(ts))}")
    L("")

    # Working output for the supplied file
    write_run(prof, os.path.join(OUT, "working-output"))
    L("Working output written to output/working-output/{accepted,rejected}.csv")
    L("")

    # Test cases
    for tid, cat, desc, rel, exp in CASES:
        path = os.path.join(ROOT, rel)
        res = process_csv(path)
        write_run(res, os.path.join(OUT, "test-runs", tid))
        codes = sorted({e[0] for r in res["rejected"] for e in r["errors"]} | set(res["file_errors"]))
        obs = dict(status=res["file_status"], ok=len(res["accepted"]), rej=len(res["rejected"]), codes=codes)
        got = {k: obs[k] for k in ("status", "ok", "rej", "codes")}
        want = {k: exp[k] for k in ("status", "ok", "rej", "codes")}
        passed = got == want
        if "flags" in exp:
            flags = [r["exceeds_threshold"] for r in res["accepted"]]
            passed = passed and flags == exp["flags"]
            obs["flags"] = flags
        all_pass &= passed
        e_txt = f"file_status={exp['status']}; accepted={exp['ok']}; rejected={exp['rej']}; codes={','.join(exp['codes']) or '-'}" \
                + (f"; exceeds_threshold={exp['flags']}" if "flags" in exp else "")
        o_txt = summarize(res) + (f"; exceeds_threshold={obs['flags']}" if "flags" in obs else "")
        ev = f"output/test-runs/{tid}/ (accepted.csv, rejected.csv); validation-log.txt"
        rows_out.append([tid, cat, desc, rel, e_txt, o_txt, ev, "PASS" if passed else "FAIL"])
        L(f"{tid} [{cat}] {desc}")
        L(f"    expected: {e_txt}")
        L(f"    observed: {o_txt}")
        for r in res["rejected"]:
            L(f"    rejected line {r['line']}: " + "; ".join(f"{e[0]} ({e[1]}: {e[2]})" for e in r["errors"]))
        L(f"    result:   {'PASS' if passed else 'FAIL'}")

    # Extra checks: parity, text preservation, immutability
    L("")
    # T13 JSON mock input parity with CSV
    mock = json.load(open(os.path.join(IN, "mock-input.json")))
    csv_rows = list(csv.DictReader(open(orig, newline="")))
    same = len(mock) == len(csv_rows) and all(
        {k: str(v) for k, v in m.items()} == c for m, c in zip(mock, csv_rows))
    exp13 = "mock-input.json has 24 records identical to practice-data.csv (field by field, values compared as text)"
    obs13 = f"records json={len(mock)} csv={len(csv_rows)}; identical={same}"
    rows_out.append(["T13","Consistency","JSON mock input matches CSV practice input","input/mock-input.json",
                     exp13, obs13, "validation-log.txt", "PASS" if same else "FAIL"]); all_pass &= same
    L(f"T13 [Consistency] expected: {exp13}\n    observed: {obs13}\n    result:   {'PASS' if same else 'FAIL'}")

    # T14 round trip: first six output columns == original input text (no silent changes)
    out_rows = list(csv.DictReader(open(os.path.join(OUT, "working-output", "accepted.csv"), newline="")))
    rt = len(out_rows) == len(csv_rows) and all({k: o[k] for k in FIELDS} == c for o, c in zip(out_rows, csv_rows))
    exp14 = "Original six fields pass through byte-for-byte as text (IDs not altered, no values replaced); only unit and exceeds_threshold are added"
    obs14 = f"rows compared={len(out_rows)}; identical_original_fields={rt}"
    rows_out.append(["T14","Integrity","Original-to-output round trip preserves input fields","output/working-output/accepted.csv",
                     exp14, obs14, "validation-log.txt", "PASS" if rt else "FAIL"]); all_pass &= rt
    L(f"T14 [Integrity] expected: {exp14}\n    observed: {obs14}\n    result:   {'PASS' if rt else 'FAIL'}")

    # T15 original unchanged
    h_after = sha256(orig)
    unchanged = h_before == h_after
    exp15 = "SHA-256 of input/practice-data.csv identical before and after processing"
    obs15 = f"before={h_before[:16]}...; after={h_after[:16]}...; equal={unchanged}"
    rows_out.append(["T15","Integrity","Original input file is never modified","input/practice-data.csv",
                     exp15, obs15, "validation-log.txt", "PASS" if unchanged else "FAIL"]); all_pass &= unchanged
    L(f"T15 [Integrity] expected: {exp15}\n    observed: {obs15}\n    result:   {'PASS' if unchanged else 'FAIL'}")

    L("")
    npass = sum(r[-1] == "PASS" for r in rows_out)
    L(f"SUMMARY: {npass}/{len(rows_out)} validation cases passed.")

    with open(os.path.join(OUT, "validation-results.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["test_id","category","description","input","expected_result","observed_result","evidence","status"])
        w.writerows(rows_out)
    open(os.path.join(OUT, "validation-log.txt"), "w").write("\n".join(log) + "\n")
    return 0 if all_pass else 1

if __name__ == "__main__":
    sys.exit(main())
