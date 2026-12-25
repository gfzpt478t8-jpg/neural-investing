from members import read, save, run, ROOT, json, csv
import os
import re, gzip
os.chdir(ROOT)

M=run(write=False)
T=json.load(gzip.open('tickers.json.gz'))
C={r['ticker']:r['related']for r in csv.DictReader(open('changes')) if r['date']>'2014-12-20' and r['reason']=='rename' and r['action']=='remove' and r['ticker']not in ('DOW','BHI','MWV','MYL','WRK','WAG','EQR','VIAC')}
def norm(s):return re.sub(r'[^A-Z0-9]','',re.split(r'\(|/| CLASS ',s.upper().removeprefix('THE '))[0].replace('&','AND')).removesuffix('CORPORATION').removesuffix('INC').removesuffix('CORP').removesuffix('PLC').removesuffix('LTD')
eds=json.load(gzip.open('edgar.json.gz'))
edmap={y:{norm(v):k for k,v in ed.items()}for y,ed in eds.items()}
maps={}
for y,rs in M.items():
 maps[y]={}
 for r in rs:
  t,n=r['ticker'],r['name']
  a=t
  for i in range(5):a=C.get(a,a)
  c=T.get(a)
  b=edmap[y].get(norm(n))
  if c in eds[y] and t not in ('ACT','LB','BBT','STI','SE','APC','POM','TE','ADT','SNDK','NU'):
   pass
  elif b and len(norm(n))>=4:c=b
  else:c=None
  maps[y][t]=c
overrides=dict(ADT=1546640,AES=874761,AMCR=1748790,AMTM=2011286,ANDV=50104,BCR=9892,BG=1996862,BHF=1685040,BHGE=1701605,BXLT=1620546,CA=356028,CBS=813828,CDAY=1725057,CPGX=1629995,CSRA=1646383,CTRA=858470,CTVA=1755672,DISCA=1437107,DISCK=1437107,DTV=1465112,DWDP=1666700,EMC=790070,ESRX=1532063,EVHC=1678531,EVRG=1711269,FTV=1659166,GCI=39899,GPS=39911,HOT=316206,HPE=1645590,IPG=51644,K=55067,KHC=1637459,KVUE=1944048,LLL=1039101,MJN=1452575,MON=1110783,MXIM=743316,NAVI=1593538,NFX=912750,NLSN=1492633,OGN=1821825,PARA=813828,PCL=849213,PXD=1038357,PYPL=1633917,RTN=1047122,SW=2005951,SWN=7332,TGNA=39899,VIAC=813828,VLTO=1967680,VNT=1786842,VTRS=1792044,WBD=1437107,WCG=1279363,XEC=1168054,XL=875159)
for y,mm in maps.items():
 h=int(y)
 overrides.update(AVGO=1441634 if h<2016 else 1649338 if h<2018 else 1730168,DD=30554 if h<2017 else 1666700,DIS=1001039 if h<2019 else 1744489,DOW=29915 if h<2017 else 1751788,MYL=69499 if h<2015 else 1623613,WRK=1636023 if h<2018 else 1732845,JCI=53669 if h<2016 else 833444,MDT=64670 if h<2015 else 1613103,GOOG=1288776 if h<2015 else 1652044,GOOGL=1288776 if h<2015 else 1652044,FTI=1135152 if h<2017 else 1681459,IR=1466258 if h<2020 else 1699150,FOX=1308161 if h<2019 else 1754301,FOXA=1308161 if h<2019 else 1754301,XRX=108772 if h<2019 else 1770450,APA=6769 if h<2021 else 1841666,CB=20171 if h<2016 else 896159,CI=701221 if h<2018 else 1739940)
 if h==2015:mm['AGN']='1578845'
 if h==2014:mm.update(NE='1458891',WIN='1282266')
 overrides['BG']=1144519 if h==2023 else 1996862
 if h==2018:overrides['CI']=701221
 overrides['LLL']=1056239 if h<2017 else 1039101
 for t in mm:
  if t in overrides:mm[t]=str(overrides[t])
 assert all(c or t in {'FRC', 'SBNY'} for t,c in mm.items())
save('map.json',maps)
run()
