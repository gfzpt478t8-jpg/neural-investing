"""Cross-check selected amounts against the first document of the full 10-K filing."""
from hashlib import sha256
from pathlib import Path
import html
import json
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parent
CASES = {
    '0000018926-21-000017': (
        'GoodwillImpairmentLoss', 'Goodwill impairment 2,642',
        'Same amount under a second tag, included once in operating expenses.'
    ),
    '0000030625-16-000121': (
        'RestructuringAndRelatedCostIncurredCost',
        'Total realignment charges, net of adjustments, were $117.0',
        'Broader realignment amount. Narrower restructuring tag reports 52.4.'
    ),
    '0000045012-16-000272': (
        'TangibleAssetImpairmentCharges', 'Fixed asset impairments $ 760',
        'The 2,177 broader charge includes this amount and severance payments.'
    ),
    '0000051253-23-000009': (
        'GoodwillImpairmentLoss', 'Impairment of goodwill 2,250',
        'Separate long-lived impairment of 120. Only the larger figure enters the signal.'
    ),
    '0001193125-14-423115': (
        'GoodwillAndIntangibleAssetImpairment', 'We recorded a noncash impairment charge of $310.1',
        'The company states it reduced operating income. Goodwill component is 305.2.'
    ),
}

if __name__ == '__main__':
    data = json.loads((ROOT / 'data.json').read_text())
    checks = {}
    for accession, (tag, text, note) in CASES.items():
        row = data[accession]
        amount = float(text.split()[-1].strip('$').replace(',', ''))
        assert row['evidence'][tag] == row['charge'] == amount
        raw = subprocess.check_output(['curl', '-fsSL', '--max-time', '60', row['url']])
        body = raw.split(b'</DOCUMENT>', 1)[0].decode(errors='replace')
        visible = ' '.join(html.unescape(re.sub('<[^>]*>', ' ', body)).split())
        assert text in visible, accession
        checks[accession] = dict(ticker=row['ticker'], end=row['period'][1], url=row['url'],
                                 sha256=sha256(raw).hexdigest(), tag=tag, usd_m=amount,
                                 text=text, note=note)
        time.sleep(0.25)
    (ROOT / 'checks.json').write_text(json.dumps(checks, indent=2) + '\n')
