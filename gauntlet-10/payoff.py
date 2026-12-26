"""One-year relative payoff forecasts. Run with python payoff.py after restore.py 09."""
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

G09 = Path(__file__).resolve().parents[1] / "gauntlet-09"
sys.path.insert(0, str(G09))
from test09 import arrays, get, res, save, stats


def outcomes(rows):
    returns = np.array([r["factor"] for r in rows])
    return returns - returns.mean()


def bins(rows, key):
    if key == "pooled":
        return np.zeros(len(rows), dtype=int)
    rank = rankdata([r[key] for r in rows])
    return ((rank - .5) * 5 / len(rows)).astype(int)


def forecast(history, current, key):
    """Empirical relative return distribution by annual signal quintile."""
    labels = np.concatenate([bins(rows, key) for rows in history])
    returns = np.concatenate([outcomes(rows) for rows in history])
    estimates = []
    for label in np.unique(labels):
        sample = returns[labels == label]
        gain = sample.clip(min=0).mean()
        loss = (-sample).clip(min=0).mean()
        assert gain > 0 and loss > 0
        estimates.append([gain / loss, np.mean(sample > 0),
                          *np.quantile(sample, [.1, .9])])
    return np.array(estimates)[bins(current, key)].T


def calibration(pred, actual):
    _, prob, low, high = pred

    def pinball(q, cut):
        error = actual - cut
        return np.mean((q - (error < 0)) * error)

    return dict(brier=np.mean((prob - (actual > 0)) ** 2),
                below10=np.mean(actual < low), above90=np.mean(actual > high),
                loss10=pinball(.1, low), loss90=pinball(.9, high))


def net(w, prices):
    return w @ prices - .001 * (2 + abs(w) @ prices)


def evaluate(data):
    groups = {y: [r for r in data if r["y"] == y and not r["virgin"]]
              for y in range(2014, 2025)}
    assert sum(map(len, groups.values())) == 1485
    annual = []
    for y, rows in groups.items():
        # Prior formation's December 31 close is unknown on December 20.
        history = [v for k, v in groups.items() if k <= y - 2]
        if len(history) < 3:
            continue
        assert max(r["stop"] for v in history for r in v) < f"{y}-12-20"
        _, industries, styles = arrays(rows)
        controls = np.column_stack([industries, styles])
        prices = np.array([r["factor"] for r in rows])
        exits = np.array([r["exit"] for r in rows])
        result = dict(year=y+1, n=len(rows), lastTrainYear=y-1,
                      trainN=sum(map(len, history)))
        for key in ("gap", "naive", "pooled"):
            pred = forecast(history, rows, key)
            result[key] = calibration(pred, outcomes(rows))
            if key == "pooled":
                continue
            w = res(rankdata(pred[0]) - (len(rows)+1)/2, controls)
            assert np.isclose(abs(w).sum(), 2) and abs(w @ controls).max() < 1e-8
            result[key].update(net=net(w, prices),
                               stress=net(w, prices*(1-.25*exits*np.sign(w))),
                               direct=net(np.array([r["weight" if key == "gap"
                                                      else "baseWeight"] for r in rows]), prices),
                               ratios=[pred[0, bins(rows, key)==j][0] for j in range(5)])
        annual.append(result)
    summary = {}
    for key in ("gap", "naive", "pooled"):
        summary[key] = {m: stats([a[key][m] for a in annual])
                        for m in annual[0][key] if m != "ratios"}
    for key, metric in (("naive", "net"), ("gap", "direct"), ("naive", "direct")):
        summary["delta_" + key + "_" + metric] = stats(
            [a["gap"]["net"] - a[key][metric] for a in annual])
    return dict(annual=annual, summary=summary)


if __name__ == "__main__":
    save("payoff.json", evaluate(get(G09 / "audit.json.gz")))
