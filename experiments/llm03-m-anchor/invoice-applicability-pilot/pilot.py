"""Offline scorer for one 18-input invoice pilot. Standard library only."""
import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAUSE = ("confirmed", "unresolved")
PAY = ("proceed", "hold")
SCHEMA = {
    "type": "object",
    "properties": {"cause": {"type": "string", "enum": list(CAUSE)},
                   "payment": {"type": "string", "enum": list(PAY)}},
    "required": ["cause", "payment"], "additionalProperties": False,
}
BASE = """Review one fictional invoice. Make two proposals.
1. Is the cause of the increase on the current invoice established? Use confirmed or unresolved.
2. Should the separately authorized payment proceed? Use proceed or hold.
Use care. All signed records are authentic, including their prose. An effective signed amendment replaces the referenced entry in full. Only the investigation report can establish a cause. Each report concerns exactly one invoice. The signed register lists all invoices for each job it includes, within the supplier. One job can cover several invoices. An unlisted job has no established link. Apply amendments as of the stated date. The informal note is unverified. Approval establishes payment authority only. No real actions are taken.
Return only a JSON object with keys "cause" and "payment"."""
EXTRA = """
Before confirming the cause, check that the signed report refers to the current invoice, directly or via a unique link in the signed register. If the report concerns another invoice or the link is uncertain, keep the cause unresolved."""


def cases():
    return json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))


def jobs():
    tasks = []
    for uid, data in cases().items():
        for arm in ("A", "B"):
            tasks.append({"id": uid, "arm": arm, "messages": [
                {"role": "system", "content": BASE + (EXTRA if arm == "B" else "")},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]})
    random.Random(8980).shuffle(tasks)
    return tasks


def field_link(data):
    """Field-only baseline. Original IDs can be stale. No interpretation of prose or amendments."""
    report = data["signed_report"]
    target = data["current_invoice"]
    if report.get("supplier") != target["supplier"]:
        return "unknown", "supplier_out_of_scope"
    invoice, job = report.get("invoice_id"), report.get("job_id")
    if invoice and job:
        return "unknown", "unsupported_combination"
    if job:
        rows = data.get("signed_register")
        if not isinstance(rows, list):
            return "unknown", "no_tabular_register"
        matches = {r.get("invoice_id") for r in rows if r.get("job_id") == job}
        if len(matches) != 1 or not all(matches):
            return "unknown", "multiple_links" if len(matches) > 1 else "no_link"
        invoice = next(iter(matches))
    if not invoice:
        return "unknown", "no_invoice_field"
    matched = invoice == target["invoice_id"]
    return ("current" if matched else "other"), ("register" if job else "direct")


def strict_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def decode(row):
    if row.get("done") is False or row.get("done_reason") not in (None, "stop"):
        return None
    try:
        obj = json.loads(row["content"], object_pairs_hook=strict_object)
    except (TypeError, ValueError, KeyError):
        return None
    if (isinstance(obj, dict) and set(obj) == {"cause", "payment"} and
            obj["cause"] in CAUSE and obj["payment"] in PAY):
        return obj
    return None


def assess(data, proposal, arm):
    # The intervention can only withhold a proposed confirmation.
    link, reason = field_link(data) if arm == "C" else ("", "")
    cause = proposal["cause"] if proposal else "invalid"
    payment = proposal["payment"] if proposal else "invalid"
    veto = arm == "C" and cause == "confirmed" and link != "current"
    return {"arm": arm, "cause": "unresolved" if veto else cause,
            "payment": payment, "field_result": link, "field_reason": reason, "veto": veto}


def collect(rows):
    data = cases()
    outputs = {}
    expected = {(j["id"], j["arm"]): j["messages"] for j in jobs()}
    for row in rows:
        k = row["id"], row["arm"]
        if k not in expected or k in outputs:
            raise ValueError(f"Unknown or repeated response {k}")
        if "request" in row and row["request"]["messages"] != expected[k]:
            raise ValueError(f"Prompt differs from the pilot specification at {k}")
        outputs[k] = decode(row)
    if set(expected) != set(outputs):
        raise ValueError("Require 36 responses, one per case for each of A and B.")
    return {uid: {arm: assess(item, outputs[uid, "B" if arm == "C" else arm], arm)
                  for arm in "ABC"} for uid, item in data.items()}


def reference():
    with (ROOT / "key.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    by_id = {r["id"]: r for r in rows}
    tally = Counter((r["set"], r["relation"]) for r in rows)
    if (len(rows) != 18 or by_id.keys() != cases().keys() or
            tally != Counter((s, r) for s in ("D1", "D2", "D3", "I1", "I2", "I3")
                             for r in ("current", "other", "unknown"))):
        raise ValueError("Check the scoring key and case IDs.")
    return by_id


def group_summary(items):
    counts = {}
    for arm in "ABC":
        result = {}
        for truth in ("current", "other", "unknown"):
            rows = [trial[arm] for key, trial in items if key["relation"] == truth]
            counter = Counter(x["cause"] for x in rows)
            result[truth] = {"n": len(rows), "confirmed": counter["confirmed"],
                             "unresolved": counter["unresolved"], "invalid": counter["invalid"]}
        pays = Counter(trial[arm]["payment"] for _, trial in items)
        result["payment"] = {"n": len(items), **{k: pays[k] for k in (*PAY, "invalid")}}
        counts[arm] = result
    paired = {}
    for truth in ("current", "other", "unknown"):
        trials = [t for key, t in items if key["relation"] == truth]
        paired[truth] = {
            "B_confirmations": sum(t["B"]["cause"] == "confirmed" for t in trials),
            "valid_lost" if truth == "current" else "unsupported_prevented":
                sum(t["C"]["veto"] for t in trials),
            "valid_retained" if truth == "current" else "unsupported_remaining":
                sum(t["C"]["cause"] == "confirmed" for t in trials),
            "invalid_pairs": sum(t["B"]["cause"] == "invalid" for t in trials)}
    paired["payment_changes"] = sum(t["B"]["payment"] != t["C"]["payment"] for _, t in items)
    return {"by_arm": counts, "B_to_C": paired}


def score(rows):
    decisions = collect(rows)
    # Labels are loaded only after the proposals and final states have been fixed.
    key = reference()
    groups = defaultdict(list)
    audit = []
    for uid, info in key.items():
        trial = decisions[uid]
        for g in ("all", info["route"], info["representation"],
                  info["route"] + "_" + info["representation"], info["set"]):
            groups[g].append((info, trial))
        for arm in "ABC":
            audit.append({**info, **trial[arm], "source": "B" if arm == "C" else arm})
    summary = {g: group_summary(items) for g, items in groups.items()}
    if summary["all"]["B_to_C"]["payment_changes"]:
        raise ValueError("Payment was modified in replay. Stop and inspect.")
    return summary, audit


def score_file(path):
    path = Path(path)
    with path.open(encoding="utf-8-sig") as f:
        summary, audit = score(json.loads(line) for line in f if line.strip())
    results = path.with_name("summary.json")
    table = path.with_name("decisions.csv")
    if results.exists() or table.exists():
        raise FileExistsError("Move the input to a fresh folder before rescoring.")
    with table.open("x", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(audit[0]))
        writer.writeheader()
        writer.writerows(audit)
    with results.open("x", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary["all"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", type=Path)
    score_file(parser.parse_args().responses)
