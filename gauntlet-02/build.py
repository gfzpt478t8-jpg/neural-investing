from prepare import *
def build():
    result={k:read(k) for k in ['panel','valuations','study','future','balances','policy','robust','audit','diagnostic']}
    result['ret']={**read('ret/returns'),**read('events/returns')}
    result['prices']=read('price/prices')
    result['names']=dict(zip(Path('names.txt').read_text().split(),[r['nameOfIssuer'] for r in sorted(read('altimeter')['holdings'],key=lambda t:-t['value'])]))
    html=Path('view.html').read_text().replace('/*DATA*/',json.dumps(result,separators=(',',':')).replace('</','<\\/'))
    Path('Neural-Investing-02.html').write_text(html)
if __name__=='__main__':build()
