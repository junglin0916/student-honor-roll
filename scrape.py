import json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin
import requests
from bs4 import BeautifulSoup

BASE='https://school.tc.edu.tw/open-message/193525/'
KEYWORDS=['得獎','榮獲','獲獎','恭喜','賀','冠軍','亞軍','季軍','第一名','第二名','第三名','佳作','特優','優等','金牌','銀牌','銅牌','頒獎']
POSITIVE=re.compile(r'得獎|榮獲|獲獎|獲得.{0,12}(?:名|獎|牌)|冠軍|亞軍|季軍|第[一二三四五六七八九十123456789]名|佳作|特優|優等|金牌|銀牌|銅牌|頒獎|競賽成果|恭喜|賀[!！~～]')
EXCLUDE=re.compile(r'教師組|老師.{0,18}(?:榮獲|得獎)|教師.{0,18}(?:榮獲|得獎)|徵件|徵選辦法|報名|研習|工作坊|招生|甄選|簡章|轉知|培訓')
STUDENT=re.compile(r'學生|同學|本校|校內|國中|班|團隊|犁中|資賽|語文競賽|貓咪盃|貓咪杯')
HEADERS={'User-Agent':'SchoolHonorRoll/1.0 (public school announcement index; once daily)'}
s=requests.Session();s.headers.update(HEADERS)

def get(url):
    r=s.get(url,timeout=25);r.raise_for_status();r.encoding=r.apparent_encoding or 'utf-8';return BeautifulSoup(r.text,'html.parser')

def parse_page(soup):
    out=[]
    for a in soup.select('a[href*="view-news/"]'):
        title=a.get_text(' ',strip=True)
        if not title:continue
        url=urljoin(BASE,a.get('href',''))
        parent=a.find_parent('tr')
        text=parent.get_text(' ',strip=True) if parent else ''
        match=re.search(r'20\d{2}-\d{2}-\d{2}',text)
        out.append({'title':title,'url':url,'date':match.group(0) if match else ''})
    return out

def relevant(title,detail,category):
    # A verified school honor category can include titles that omit award words.
    if EXCLUDE.search(title) and '榮譽榜' not in category:return False
    if '榮譽榜' in category:return True
    return bool(POSITIVE.search(title) and STUDENT.search(title) and not EXCLUDE.search(title)) or bool(POSITIVE.search(title) and STUDENT.search(detail[:1100]) and not EXCLUDE.search(title))

def main():
    found={}; errors=[]; success=0
    # Search terms separately: source search supports one query at a time.
    for word in KEYWORDS:
        url=BASE+'page?query_string='+quote(word)
        try:
            soup=get(url); success+=1
            for p in parse_page(soup):found[p['url']]=p
            # Some search results may have multiple pages.
            for page in range(2,6):
                next_url=BASE+f'page/{page}?query_string='+quote(word)
                try: extra=parse_page(get(next_url));success+=1
                except requests.RequestException as e:errors.append(str(e));break
                new=[p for p in extra if p['url'] not in found]
                for p in new:found[p['url']]=p
                if len(extra)<10 or not new:break
                time.sleep(.3)
        except requests.RequestException as e:errors.append(f'{word}: {e}')
        time.sleep(.3)
    if success==0:raise RuntimeError('School site unreachable: refusing to overwrite previous data')
    output=[]
    for p in found.values():
        try:
            soup=get(p['url'])
            text=soup.get_text(' ',strip=True)
            category='榮譽榜' if re.search(r'訊息分類\s*榮譽榜',text) else ''
            if relevant(p['title'],text,category):output.append(p)
        except requests.RequestException as e:errors.append(str(e))
        time.sleep(.2)
    output.sort(key=lambda p:(p['date'],p['url']),reverse=True)
    target=Path('posts.json')
    if not output and target.exists():raise RuntimeError('No matching posts found; keeping previous data')
    target.write_text(json.dumps({'updated':datetime.now(timezone.utc).isoformat(),'posts':output,'warnings':len(errors)},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Saved {len(output)} announcements; {len(errors)} retrieval warnings')
if __name__=='__main__':main()
