from reports import *
def text(s):
 html=(dest/s).read_text(errors='ignore')
 html=re.sub('<ix:header.*?</ix:header>', '',html,flags=re.I|re.S)
 return ' '.join(html_lib.unescape(re.sub("<[^>]*>", " ", html)).split())
if __name__=='__main__':
 for s in names:
    if not (dest/s).exists():continue
    a=text(s)
    print(s, re.findall(r'(?i).{0,95}[0-9]{1,3},[0-9]{3},[0-9]{3}.{0,195}',a[:5500])[:2])
