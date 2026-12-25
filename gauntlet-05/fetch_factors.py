"""Optional download for local academic use under the French Data Library terms."""
from pathlib import Path
import urllib.request
import zipfile,io
root=Path('factors')
root.mkdir(exist_ok=True)
for name in ['F-F_Research_Data_5_Factors_2x3_CSV.zip','F-F_Momentum_Factor_CSV.zip']:
    p=root/name
    if not p.exists():
        url='https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/'+name
        data=urllib.request.urlopen(url,timeout=60).read()
        with zipfile.ZipFile(io.BytesIO(data)) as z:assert z.testzip() is None
        p.write_bytes(data)
