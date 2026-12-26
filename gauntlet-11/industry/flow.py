"""One manager's reported share changes. Missing links are unknown, never zeros."""
from collections import Counter
import gzip
import json
from pathlib import Path

G11 = Path(__file__).resolve().parents[1]
G09 = G11.parent / "gauntlet-09"


def shares(doc, field="sshPrnamt"):
    counts = Counter()
    for row in doc["holdings"]:
        if row["sshPrnamtType"] == "SH" and not row.get("putCall"):
            counts[row["cusip"]] += row[field]
    return counts


def changes(y):
    prior, current, form = [
        json.loads((G11 / "api" / f"{name}{y}.json").read_text())
        for name in ("q2_", "viking", "form")
    ]
    p = form["provenance"]
    assert (p["cik"], p["q1"], p["q2"]) == ("0001103804", f"{y}-Q2", f"{y}-Q3")
    for doc, key in [(prior, "q1Filings"), (current, "q2Filings")]:
        filings = doc["provenance"]["filings"]
        assert filings == p[key]
        if len(filings) != 1 or filings[0]["filedDate"] > f"{y}-12-20":
            return {}  # 2021 Q3 includes a 2022 amendment
        assert filings[0]["form"] == "13F-HR" and filings[0]["cik"] == p["cik"]
    a, b = shares(prior), shares(current)
    delta = shares(form, "deltaShares")
    assert b == shares(form)
    assert all(delta[k] == b[k] - a[k] for k in set(a) | set(b) | set(delta))
    return {k: delta[k] / max(a[k], b[k]) for k in sorted(set(a) | set(b))
            if max(a[k], b[k]) > 0}


def flows() -> dict[tuple[int, str], float]:
    lookup = json.loads((G09 / "cusips.json").read_text())
    extra = json.loads((G11 / "links.json").read_text())
    assert all(lookup.get(k, v) == v for k, v in extra.items())
    lookup.update(extra)
    with gzip.open(G09 / "audit.json.gz") as source:
        rows = [r for r in json.load(source) if not r["virgin"]]
    result = {}
    for y in range(2014, 2025):
        issuers = {r["ticker"]: r["cik"] for r in rows if r["y"] == y}
        assert len(issuers) == sum(r["y"] == y for r in rows)
        for cusip, change in changes(y).items():
            ticker = lookup.get(cusip)
            if ticker in issuers:
                key = y, issuers[ticker]
                assert key not in result and -1 <= change <= 1
                result[key] = change
    return result


def coverage(data):
    return {str(y): dict(eligible=len(changes(y)), mapped=sum(k == y for k, _ in data))
            for y in range(2014, 2025)}


if __name__ == "__main__":
    data = flows()
    print(len(data), "linked issuer-years", coverage(data))
    assert len(data) == 59
    print("Increases", sum(x > 0 for x in data.values()), "decreases", sum(x < 0 for x in data.values()))
    assert not any(y == 2021 for y, _ in data)
