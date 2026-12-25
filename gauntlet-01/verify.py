"""Offline cross-checks of the source observations, path kernel and historical rankings."""
from pathlib import Path
from datetime import date
import math
import json
import os

import numpy as np
from scipy.optimize import brentq

import models
import cohort

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
Q = [.05, .50, .95]
N = 100_000


def load(path):
    return json.loads(Path(path).read_text())


def age(a, b):
    return (date.fromisoformat(a) - date.fromisoformat(b)).days


def eligible(rows, cut, walk=False):
    a = sorted((r for r in rows if r[1] <= r[2] <= cut), key=lambda r:r[1])[-3:]
    if len(a) < 3 or age(cut, a[-1][1]) > (548 if walk else 550):
        return []
    if any(age(b[0], a0[1]) != 1 for a0,b in zip(a, a[1:])):
        return []
    for r in a:
        if r[4] != 'USD' or r[3] <= 0 or not 350 <= age(r[1], r[0]) <= (378 if walk else 380):
            return []
        if walk and r[7]:
            return []
        assert r[6] and sum(v*w for _,v,w in r[6]) == r[3]
    return a


def source_check():
    selection, ciks, missing, mismatch = {}, set(), [], []
    raw_hits = hits = late = 0
    for s in Path('universe.txt').read_text().split():
        p = Path(f'data/{s}-revenue.json')
        if not p.exists():
            continue
        src = load(p)
        a = eligible(src['rows'], '2025-06-30')
        if not a or src['cik'] in ciks:
            continue
        ciks.add(src['cik'])
        selection[s] = a
        p = Path(f'check/{s}.json')
        if not p.exists():
            missing.append(s)
            continue
        check = load(p)
        assert check['url'].endswith('CIK'+src['cik']+'.json')
        raw_path = Path('/tmp/ed') / s
        facts = load(raw_path) if raw_path.is_file() else None
        for r in a:
            late += int(age(r[2],r[1]) > 365)
            if sum(item[:3] == [r[1],r[5],True] for item in check['rows']) == 1:
                hits += 1
            else:
                mismatch.append([s,r[1]])
            if facts:
                assert int(facts['cik']) == int(src['cik'])
                for tag, val, _ in r[6]:
                    ns, key = tag.split(':')
                    usd = facts['facts'][ns][key]['units']['USD']
                    assert any([item.get(k) for k in ('start','end','filed','val','accn')] ==
                               [r[0],r[1],r[2],val,r[5]] for item in usd)
                raw_hits += 1
        if len(selection) == 100:
            break
    assert len(ciks) == 100 and selection == cohort.cohort()[0]
    return selection, dict(issuers=len(ciks),periods=3*len(selection), matched_to_check=hits,
                           matched_to_local_SEC_Companyfacts_if_cached=raw_hits,
                           missing_checks=missing, mismatch=mismatch, filed_over_one_year_later=late)


def params(rows):
    a,b,c = (r[3] for r in rows)
    return math.log(c/a)/2, min(.22,max(.04,abs(math.log(a*c/(b*b)))/math.sqrt(2)))


def prices(x, shocks):
    out = []
    for g, sig, rate in x:
        sales = np.ones(shocks.shape[1])
        present = np.zeros_like(sales)
        for t, shock in enumerate(shocks, 1):
            sales *= np.exp(g + sig * shock)
            present += .16 * sales / (1 + rate)**t
            g = .65*g + .35*.03
        present += (.16*sales*1.025/(rate-.025))/(1+rate)**5
        out.append(np.quantile(present,Q,method='linear'))
    return np.array(out)


def kernel(selection):
    base = np.array([(*params(rows),.10) for rows in selection.values()])
    np.testing.assert_allclose(base,cohort.features(np.array([[r[3] for r in a] for a in selection.values()])),
                               atol=1e-13,rtol=0.)
    tests = np.vstack([base + [dg,0,dr] for dg,dr in
                       [(0,0),(0,-.01),(0,.01),(-.02,0),(.02,0),(-.10,.04)]])
    report = {}
    for seed, x in [(3091,tests),(9013,base)]:
        rng = np.random.Generator(np.random.PCG64(seed))
        expected = prices(x,rng.normal(size=(5,N)))
        actual = models.reference(seed,N)(x)
        errs = np.abs(actual/expected-1)
        assert errs.max() < 1e-12
        report[seed] = dict(rows=len(x),max_relative_error_p05_p50_p95=errs.max(axis=0).tolist())
    exact = models.reference()
    zero = exact(np.array([[.03,0.,.10]]))
    dcf = .16 * (sum((math.exp(.03)/1.10)**i for i in range(1,6)) + (math.exp(.03)/1.10)**5 * 1.025/.075)
    assert np.max(np.abs(zero/dcf-1)) < 1e-12
    rejected = {}
    for k,row in {'nan':[np.nan,.1,.1],'inf':[0,np.inf,.1],'rate_at_pole':[0,.1,.025],
                  'rate_below_pole':[0,.1,.01],'negative_volatility':[0,-.1,.1]}.items():
        try:
            exact(np.array([row]))
            rejected[k] = False
        except ValueError:
            rejected[k] = True
    for k,invalid in [("three_paths",lambda:models.reference(n=3)),
                      ("wrong_dimension",lambda:exact(np.ones(3)))]:
        try:
            invalid()
            rejected[k] = False
        except ValueError:
            rejected[k] = True
    assert all(rejected.values())
    broken = actual.copy()
    broken[:,0] *= 1.03
    broken[:,1] *= .98
    broken[:,2] *= .97
    bad = np.abs(broken/expected-1)
    fails = [np.quantile(bad[:,0],.95) >= .02, np.median(bad[:,1]) >= .01, np.quantile(bad[:,2],.95) >= .02]
    assert all(fails)
    return dict(paths=N, by_seed=report, deterministic_abs_relative_error=float(np.max(np.abs(zero/dcf-1))),
                invalid_input_rejected=rejected, corrupted_3_2_3_pct_detected=list(map(bool,fails)))


def walk_check():
    caps, returns, scores, paths, report, parity = (load('walk/'+f+'.json') for f in
                                                  ('caps','returns','scores','paths','results','parity'))
    shocks = np.random.Generator(np.random.PCG64(5501)).normal(size=(N,5)).T.copy()
    choices = {}
    years = sorted(scores)
    score_errors, path_errors, cagr_errors = [], [], []
    for y in years:
        cut = str(int(y)-1)+'-11-30'
        ranking = {}
        for s in caps:
            rows = eligible(load(f'data/{s}-revenue.json')['rows'],cut,walk=True)
            saved = scores[y][s]
            assert bool(rows) == ('skip' not in saved)
            if not rows:
                continue
            assert [r[5] for r in rows] == saved['accessions']
            assert [r[2] for r in rows] == saved['filed']
            stamp, cap = max((d,v) for d,v in caps[s]['market_cap_100k_USD'].items() if d <= cut)
            assert stamp == saved['asof'] and saved['cap'] == cap*100_000
            g, sig = params(rows)
            raw = rows[-1][3] / (cap*100_000)
            val = raw * prices([(g, sig, .10)],shocks)[0,1]
            score_errors.append(abs(val/saved['proxy_to_cap']-1))
            np.testing.assert_allclose([g,sig,raw],[saved['g'],saved['sigma'],saved['sales_to_cap']],atol=1e-14)
            ranking[s] = (val,raw)
        assert len(ranking) == report['eligible_counts'][y]
        choices[y] = {'equal_weight_10':list(caps),'equal_eligible':list(ranking),'SPY':['SPY']}
        for i,k in enumerate(['proxy_to_cap','sales_to_cap']):
            choices[y][k] = sorted(ranking,key=lambda s:ranking[s][i],reverse=True)

    def backtest(k, bps, drop=None):
        dollars = {}
        value = 1.
        rate = bps/10000
        for i,y in enumerate(years):
            names = [s for s in choices[y][k] if s != drop]
            if k.endswith('_to_cap'):
                names = names[:3]
            def traded(after):
                return sum(abs((after/len(names) if s in names else 0.)-dollars.get(s,0.))
                           for s in sorted(set(names).union(dollars)))
            invested = brentq(lambda p:p+rate*traded(p)-value,0.,value,xtol=1e-15)
            turnover = traded(invested)/value
            dollars = {s:invested/len(names)*(1+returns[s]['pct_total_return'][y]/100) for s in names}
            previous, value = value, math.fsum(dollars.values())
            if y == years[-1]:
                value -= rate*value
            if bps == 10 and drop is None:
                saved = paths[k]['annual'][i]
                assert saved['names'] == names and saved['year'] == int(y)
                path_errors.extend([abs(saved['net_return']-(value/previous-1)),abs(saved['wealth']-value),
                                    abs(saved['notional_per_dollar']-turnover)])
        return math.expm1(math.log(value)/len(years))

    for fee, d in report['cagr_by_fee_bps'].items():
        for k,r in d.items():
            cagr_errors.append(abs(r-(0. if k == 'idle_USD' else backtest(k,int(fee)))))
    for s, gap in parity['leave_one_out_cagr_gap_vs_sales'].items():
        cagr_errors.append(abs(gap-(backtest('proxy_to_cap',10,s)-backtest('sales_to_cap',10,s))))
    assert max(score_errors+path_errors+cagr_errors) < 1e-12
    return dict(raw_annual_returns=sum(len(r['pct_total_return']) for r in returns.values()),
                scores=len(score_errors),max_relative_score_error=max(score_errors),
                checked_annual_paths_10bp=len(path_errors)//3, max_absolute_annual_path_error=max(path_errors),
                checked_cagrs_and_leave_one_out_gaps=len(cagr_errors),max_absolute_cagr_error=max(cagr_errors),
                limits='Recomputed from local caps, sales and return inputs. No independent market data or vintage verification.')


if __name__ == '__main__':
    selection, sources = source_check()
    audit = dict(sources=sources, reference=kernel(selection), walk=walk_check())
    print(json.dumps(audit,indent=2))
    Path('audit.json').write_text(json.dumps(audit,indent=2)+'\n')
