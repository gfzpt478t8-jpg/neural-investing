"""Reacquire quarterly FormThirteen deltas to verify corresponding financeapis.dev positions."""
from inputs import get,save,sys,Path
import subprocess,time
def quarter(i):return f'{i//4}-Q{i%4+1}'
if __name__=='__main__':
 p=Path(sys.argv[1]);p.mkdir(exist_ok=True,parents=True)
 for i in range(2014*4+2,2026*4+2):
  file=p/(quarter(i)+'.json')
  if file.exists():continue
  url=f"https://formthirteen.com/api/v1/edgar/forms/13f/holdings/0001103804/{quarter(i-2 if quarter(i)=='2025-Q3' else i-1)}/{quarter(i)}"
  res=subprocess.run(['curl','-fsSL','--retry','2','--max-time','35',url],capture_output=True)
  if res.returncode:print(quarter(i),res.returncode,flush=True)
  else:file.write_bytes(res.stdout)
  time.sleep(.25)
