"""Static, overlapping 36-month portfolios, with no removal of missing positions."""
from pathlib import Path
import gzip
import json
from math import isclose, prod
from statistics import mean

ROOT = Path(__file__).resolve().parent
COST = 0.001


def read(name):
    with gzip.open(ROOT.parent / "gauntlet-09" / (name + ".json.gz")) as src:
        return json.load(src)


def follow(start, panel):
    leg = start
    value = 1.0
    for i in range(3):
        value *= leg["factor"]
        if leg["exit"]:
            return value, "exit"
        if i < 2:
            nxt = panel.get((start["cik"], start["y"] + i + 1))
            if not nxt or nxt["entry"] != leg["stop"] or nxt["label"] != leg["label"]:
                return value, "missing"
            leg = nxt
    return value, "full"


def contribution(w, factor):
    return w * (factor - 1) - COST * abs(w) * (1 + factor)


def cohort(rows, panel):
    marks = [follow(row, panel) for row in rows]
    out = dict(n=len(rows), end=rows[0]["y"] + 3,
               exits=sum(k == "exit" for _, k in marks),
               gaps=sum(k == "missing" for _, k in marks))
    for key in ["weight", "baseWeight"]:
        weights = [row[key] for row in rows]
        assert abs(sum(weights)) < 1e-8 and isclose(sum(map(abs, weights)), 2)
        out[key + "GapShare"] = sum(abs(w) for w, (_, k) in zip(weights, marks)
                                    if k == "missing") / 2
    for key, a, b in [("engine", 1, 0), ("simple", 0, 1), ("paired", 1, -1)]:
        total = radius = 0.
        for r, (f, status) in zip(rows, marks):
            w, v = r["weight"], r["baseWeight"]
            total += a * contribution(w, f) + b * contribution(v, f)
            # Same unknown terminal multiplier for both rules on this position.
            slope = f * (a * (w - COST * abs(w)) + b * (v - COST * abs(v)))
            if status == "missing":
                radius += abs(slope)
        out[key] = total
        out[key + "Low"] = total - radius
        out[key + "High"] = total + radius
    assert abs(out["paired"] - out["engine"] + out["simple"]) < 1e-10
    return out


def run():
    universe = read("universe")
    panel = {(r["cik"], r["y"]): r for r in universe}
    assert len(panel) == len(universe)
    assert all(isclose(prod(r["monthly"]), r["factor"], abs_tol=1e-8) for r in universe)
    data = [r for r in read("audit") if not r["virgin"] and r["y"] <= 2022]
    assert all(panel[r["cik"], r["y"]]["factor"] == r["factor"] for r in data)
    years = [cohort([r for r in data if r["y"] == y], panel) for y in range(2014, 2023)]
    assert sum(x["n"] for x in years) == len(data) == 1208
    summary = {k: (sum if k in ("n", "exits", "gaps") else mean)(x[k] for x in years)
               for k in years[0] if k != "end"}
    summary["pairedWins"] = sum(x["paired"] > 0 for x in years)
    print(summary)
    result = dict(summary=summary, cohorts=years,
                  method="Equal mean of nine overlapping 36-month cumulative spreads, 2014-22 December formations. Frozen G09 weights, unit long and short at entry, 10bp entry and exit per side, no financing or borrow. Exits at last index marks, then zero cash yield. Missing continuations freeze at last mark. Low/high stress remaining gross factors in [0,2] per missing position, jointly across rules but separately per vintage. Conditional scenarios, not confidence intervals. No independent-year inference.")
    (ROOT / "horizon.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    run()
