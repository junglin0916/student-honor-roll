import json, re, time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urljoin, quote, urlsplit, parse_qs
import requests
from bs4 import BeautifulSoup

NEWS='https://school.tc.edu.tw/open-message/193525/'
HONOR='https://school.tc.edu.tw/open-honor/193525'
PUBLISHED='https://junglin0916.github.io/student-honor-roll/posts.json'
WORDS=['得獎','榮獲','獲獎','恭喜','冠軍','亞軍','季軍','佳作','特優','優等','第一名','第二名','第三名','金牌','銀牌','銅牌','表現優異']
AWARD=re.compile('得獎|榮獲|獲獎|冠軍|亞軍|季軍|佳作|特優|優等|第[一二三四五六七八九十1-9]+名|金牌|銀牌|銅牌|獲選|獲頒|表現優異|獲得.{0,15}(?:獎|名|牌)')
STUDENT=re.compile('學生|同學|本校|校內|國中|團隊|選手|代表隊|[0-9]{2,3}班')
SKIP=re.compile('報名|簡章|研習|講座|徵件|工作坊|轉知|招生|競賽辦法|教師組|優良教師')
DATE=re.compile(r'20\d{2}[-/]\d{1,2}[-/]\d{1,2}')
S=requests.Session();S.headers.update({'User-Agent':'SchoolHonorRoll/2.1 public school honor aggregation'})

def soup(url):
    r=S.get(url,timeout=25);r.raise_for_status();r.encoding=r.apparent_encoding or 'utf-8'
    return BeautifulSoup(r.text,'html.parser')

def identity(p):
    u=urlsplit(p['url']);query=parse_qs(u.query)
    if '/open-honor/' in u.path:
        return 'honor:'+query.get('id',[u.path])[0]
    m=re.search(r'/view-news/(\d+)',u.path)
    return 'news:'+(m.group(1) if m else u.path)

def extract(doc,kind):
    selector='a[href*="view-news/"]' if kind=='news' else 'a[href*="/open-honor/193525/view"]'
    output=[]
    for a in doc.select(selector):
        title=a.get_text(' ',strip=True)
        if not title:continue
        row=a.find_parent('tr');text=row.get_text(' ',strip=True) if row else ''
        m=DATE.search(text)
        output.append({'title':title,'url':urljoin(NEWS if kind=='news' else HONOR,a.get('href','')),'date':m.group().replace('/','-') if m else ''})
    return output

def previous():
    saved={}
    for source in (PUBLISHED,Path('posts.json')):
        try:
            if isinstance(source,Path):data=json.loads(source.read_text(encoding='utf-8'))
            else:
                r=S.get(source,timeout=15);r.raise_for_status();data=r.json()
            for p in data.get('posts',[]):
                if p.get('url') and p.get('title'):saved[identity(p)]=p
        except (OSError,ValueError,requests.RequestException) as e:print('Previous data unavailable:',e)
    return saved

def main():
    saved=previous();found={};errors=[];success=0;honor_count=0
    def scan(url,kind):
        nonlocal success
        try:
            entries=extract(soup(url),kind);success+=1
            for p in entries:found[identity(p)]=p
            return len(entries)
        except requests.RequestException as e:
            errors.append(f'{url}: {e}');return -1
    for n in range(1,13):
        url=NEWS if n==1 else urljoin(NEWS,f'page/{n}')
        if scan(url,'news')<=0:break
        time.sleep(.25)
    # All entries on the dedicated official honor page are eligible.
    honor_count=scan(HONOR,'honor')
    for word in WORDS:
        for n in range(1,6):
            path='page' if n==1 else f'page/{n}'
            if scan(urljoin(NEWS,path)+'?query_string='+quote(word),'news')<=0:break
            time.sleep(.25)
    if success==0 or not found:raise RuntimeError('No school listing data parsed; refusing to overwrite previous results')
    added=0
    for k,p in found.items():
        if k in saved:continue
        if k.startswith('honor:'):
            saved[k]=p;added+=1;continue
        if SKIP.search(p['title']):continue
        try:
            text=soup(p['url']).get_text(' ',strip=True)
            if (AWARD.search(p['title']) and (STUDENT.search(p['title']) or STUDENT.search(text[:1400]))) or (STUDENT.search(p['title']) and AWARD.search(text[:1400])):
                saved[k]=p;added+=1
        except requests.RequestException as e:errors.append(str(e))
        time.sleep(.15)
    # Deduplicate by source-specific ID and normalized title within each source.
    seen=set();posts=[]
    for p in sorted(saved.values(),key=lambda x:(x.get('date',''),x['url']),reverse=True):
        group='honor' if '/open-honor/' in p['url'] else 'news'
        name=(group,re.sub(r'\s+','',p['title']).casefold())
        if name in seen:continue
        seen.add(name);posts.append(p)
    if not posts:raise RuntimeError('No honor posts found; refusing empty deployment')
    Path('posts.json').write_text(json.dumps({'updated':datetime.now(timezone.utc).isoformat(),'posts':posts,'warnings':len(errors)},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Saved {len(posts)} announcements; {len(errors)} retrieval warnings')
    print(f'Official honor entries on listing: {max(honor_count,0)}; newly added: {added}; candidate entries: {len(found)}')
    for e in errors[:8]:print('WARNING:',e)

if __name__=='__main__':main()
