"""Student honor roll collector for public school announcements.
Runs in GitHub Actions. Requires requests and beautifulsoup4.
"""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

BASE = 'https://school.tc.edu.tw/open-message/193525/'
PUBLISHED_JSON = 'https://junglin0916.github.io/student-honor-roll/posts.json'
OUTPUT = Path('posts.json')
RECENT_PAGES = 12
SEARCH_PAGES = 5
KEYWORDS = ['得獎', '榮獲', '獲獎', '恭喜', '冠軍', '亞軍', '季軍', '佳作', '特優', '優等', '金牌', '銀牌', '銅牌', '第一名', '第二名', '第三名', '表現優異', '獲得']
AWARD = re.compile(r'得獎|榮獲|獲獎|獲得.{0,18}(?:獎|名|牌)|冠軍|亞軍|季軍|第[一二三四五六七八九十1-9]+名|佳作|特優|優等|金牌|銀牌|銅牌|得名|獲選|獲頒|表現優異|競賽成績|競賽成果')
STUDENT = re.compile(r'學生|同學|本校|校內|國中|[一二三四五六七八九0-9]{1,3}班|團隊|選手|代表隊|犁中')
NEGATIVE = re.compile(r'報名|簡章|徵件|研習|講座|工作坊|徵選辦法|招生|甄選|轉知|辦理.*競賽|競賽辦法|比賽資訊|參賽辦法|教師組|優良教師|教師獎')
DATE = re.compile(r'20\d{2}[-/]\d{1,2}[-/]\d{1,2}')
ID = re.compile(r'/view-news/(\d+)')
SESSION = requests.Session()
SESSION.headers.update({'User-Agent': 'SchoolHonorRoll/2.0 (public announcements; scheduled daily)'})


def fetch(url):
    response = SESSION.get(url, timeout=25)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or 'utf-8'
    return BeautifulSoup(response.text, 'html.parser')


def key(item):
    match = ID.search(item['url'])
    if match:
        return 'id:' + match.group(1)
    return 'url:' + urlsplit(item['url']).path.rstrip('/')


def extract(soup):
    items = []
    for a in soup.select('a[href*="view-news/"]'):
        title = a.get_text(' ', strip=True)
        if not title:
            continue
        url = urljoin(BASE, a.get('href', ''))
        row = a.find_parent('tr')
        text = row.get_text(' ', strip=True) if row else ''
        match = DATE.search(text)
        items.append({'title': title, 'url': url, 'date': match.group().replace('/', '-') if match else ''})
    return items


def is_award(item, detail):
    title = item['title']
    if NEGATIVE.search(title):
        return False
    # Strongest signal: an award described in the title.
    if AWARD.search(title) and (STUDENT.search(title) or STUDENT.search(detail[:1400])):
        return True
    # Some award posts have generic titles, but clearly describe students winning.
    if STUDENT.search(title) and AWARD.search(detail[:1400]):
        return True
    return False


def load_previous():
    previous = {}
    # The workflow deploys without committing posts.json, so the published
    # JSON is needed to preserve earlier announcements across daily runs.
    for source in (PUBLISHED_JSON, OUTPUT):
        try:
            if str(source).startswith('http'):
                r = SESSION.get(source, timeout=15)
                r.raise_for_status()
                data = r.json()
            else:
                data = json.loads(Path(source).read_text(encoding='utf-8'))
            for item in data.get('posts', []):
                if isinstance(item, dict) and all(item.get(k) for k in ('title', 'url')):
                    previous[key(item)] = {k: item.get(k, '') for k in ('title', 'url', 'date')}
        except (OSError, ValueError, requests.RequestException) as exc:
            print(f'Previous data unavailable from {source}: {exc}')
    return previous


def main():
    previous = load_previous()
    candidates = {}
    successful_pages = 0
    errors = []

    def collect(url):
        nonlocal successful_pages
        try:
            items = extract(fetch(url))
            successful_pages += 1
            for item in items:
                candidates[key(item)] = item
            return len(items)
        except requests.RequestException as exc:
            errors.append(f'{url}: {exc}')
            return -1

    # Scan newest announcement pages, regardless of keywords.
    for page in range(1, RECENT_PAGES + 1):
        url = BASE if page == 1 else urljoin(BASE, f'page/{page}')
        count = collect(url)
        if count <= 0:
            break
        time.sleep(0.3)

    # Supplement with keyword searches for historical posts.
    for word in KEYWORDS:
        for page in range(1, SEARCH_PAGES + 1):
            path = 'page' if page == 1 else f'page/{page}'
            url = urljoin(BASE, path) + '?query_string=' + quote(word)
            count = collect(url)
            if count <= 0:
                break
            time.sleep(0.3)

    if successful_pages == 0:
        raise RuntimeError('Could not retrieve any school listing pages; refusing to overwrite data')
    if not candidates:
        raise RuntimeError('No announcements parsed; check site HTML before deploying')

    results = dict(previous)
    checked = 0
    newly_added = 0
    for item_id, item in candidates.items():
        if item_id in results:
            continue
        try:
            soup = fetch(item['url'])
            detail = soup.get_text(' ', strip=True)
            checked += 1
            if is_award(item, detail):
                results[item_id] = item
                newly_added += 1
        except requests.RequestException as exc:
            errors.append(f"{item['url']}: {exc}")
        time.sleep(0.2)

    # Additional normalized-title safeguard against duplicate posts.
    unique = {}
    for item in sorted(results.values(), key=lambda x: (x.get('date', ''), x['url']), reverse=True):
        title_key = re.sub(r'\s+', '', item['title']).casefold()
        unique.setdefault(title_key, item)
    posts = list(unique.values())
    if not posts:
        raise RuntimeError('No achievement announcements found; refusing to publish empty data')
    OUTPUT.write_text(json.dumps({'updated': datetime.now(timezone.utc).isoformat(), 'posts': posts, 'warnings': len(errors)}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Saved {len(posts)} announcements; {len(errors)} retrieval warnings')
    print(f'Listing pages fetched: {successful_pages}; candidate announcements: {len(candidates)}; details checked: {checked}; new achievements: {newly_added}; previous retained: {len(previous)}')
    for error in errors[:8]:
        print('WARNING:', error)


if __name__ == '__main__':
    main()
