import csv, sys, time, re, unicodedata, json
from pathlib import Path
from urllib.parse import quote
# Install requests and beautifulsoup4 in the project environment before running this script.
import requests
from bs4 import BeautifulSoup

BASE = Path(__file__).resolve().parent
STREAMS = BASE / 'artist_streams.csv'
OUTPUT = BASE / 'artist_locations_p3.csv'
MAIN = 'https://en.wikipedia.org/wiki/Main_Page'

# Some unqualified Wikipedia titles resolve to a different person.
ARTIST_ARTICLE_OVERRIDES = {
    '82': 'Jay-Z',
    '386': 'Jack_Johnson_(musician)',
}
USER_AGENT = 'PDS-Music-Streaming-Atlas/1.0 (course project; respectful low-rate requests)'
DELAY = 1.0
session = requests.Session()
session.headers.update({'User-Agent': USER_AGENT, 'Accept-Language': 'en'})
last_request = 0.0
cache = {}

def fetch(url):
    global last_request
    if url in cache:
        return cache[url]
    pause = DELAY - (time.monotonic() - last_request)
    if pause > 0:
        time.sleep(pause)
    response = session.get(url, timeout=25)
    last_request = time.monotonic()
    if response.status_code == 429:
        retry_after = response.headers.get('Retry-After', '10')
        try: wait = max(10, int(retry_after))
        except ValueError: wait = 10
        print(f'HTTP 429; waiting {wait}s before one retry', flush=True)
        time.sleep(wait)
        response = session.get(url, timeout=25)
        last_request = time.monotonic()
    response.raise_for_status()
    cache[url] = response
    return response

def norm(text):
    text = unicodedata.normalize('NFKD', text or '')
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip()

def title_url(name):
    return 'https://en.wikipedia.org/wiki/' + quote(name.replace(' ', '_'), safe='()_,')

def clean_text(node):
    if node is None:
        return ''
    for x in node.select('sup.reference, .mw-ref, .noprint, .plainlinks, .citation'):
        x.decompose()
    return re.sub(r'\s+', ' ', node.get_text(' ', strip=True)).strip()

def row_by_labels(infobox, wanted):
    for tr in infobox.select('tr'):
        th = tr.find('th', recursive=False)
        td = tr.find('td', recursive=False)
        if th and td and norm(th.get_text(' ', strip=True)).rstrip(':') in wanted:
            return th.get_text(' ', strip=True), td
    return None, None

def is_music_article(soup):
    infobox = soup.select_one('table.infobox')
    if infobox is None:
        return False
    _, genres = row_by_labels(infobox, {'genre', 'genres'})
    _, occupations = row_by_labels(infobox, {'occupation', 'occupations'})
    role_text = norm(occupations.get_text(' ', strip=True)) if occupations else ''
    music_roles = ('musician', 'singer', 'songwriter', 'rapper', 'record producer',
                   'composer', 'disc jockey', 'vocalist', 'instrumentalist')
    return genres is not None or any(role in role_text for role in music_roles)


def origin_from_page(soup, artist_type):
    infobox = soup.select_one('table.infobox')
    if infobox is None:
        return None, None, 'No recognized biographical infobox was found on the page.'
    if str(artist_type).strip().lower() == 'group':
        label, td = row_by_labels(infobox, {'origin', 'formed', 'formation', 'location', 'based in'})
        if td is None:
            return None, None, 'No Origin/Location field was found for the band.'
        anchors = [a for a in td.select('a[href]') if a.get('href','').startswith('/wiki/') and not a.get('href','').startswith('/wiki/File:')]
        if anchors:
            a = anchors[0]
            return clean_text(td), a.get('href'), f'{label} field; first linked place in the infobox.'
        text = clean_text(td)
        # Keep the first locality (city and, where present, state/region) for Wikipedia title resolution.
        parts = [p.strip() for p in text.split(',') if p.strip()]
        candidate = ', '.join(parts[:2]) if len(parts) >= 3 else (parts[0] if parts else text)
        return text, candidate, f'{label} field contains unlinked text; place needs confirmation.'
    label, td = row_by_labels(infobox, {'born', 'birthplace', 'place of birth'})
    if td is None:
        return None, None, 'No Born/Place of birth field was found for the solo artist.'
    place = td.select_one('.birthplace, .birth-place')
    if place is not None:
        anchor = place.select_one('a[href]')
        if anchor:
            return clean_text(place), anchor.get('href'), f'{label} field; linked birth place.'
        return clean_text(place), clean_text(place), f'{label} field contains an unlinked place; confirmation needed.'
    return None, None, f'{label} field has no recognized place markup.'

def absolute_wiki_url(href_or_title):
    if not href_or_title:
        return ''
    if str(href_or_title).startswith('https://en.wikipedia.org/wiki/'):
        return str(href_or_title)
    if str(href_or_title).startswith('/wiki/'):
        return 'https://en.wikipedia.org' + str(href_or_title)
    return title_url(str(href_or_title))

def coordinates_from_page(soup):
    geo = soup.select_one('#coordinates .geo, .infobox .geo')
    if geo is None:
        return None, None
    parts = [x.strip() for x in geo.get_text(' ', strip=True).replace(',', ';').split(';')]
    if len(parts) < 2:
        return None, None
    try:
        lat, lon = float(parts[0]), float(parts[1])
    except ValueError:
        return None, None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, None
    return lat, lon

def get_artist_record(artist):
    artist_id = str(int(float(artist['Artist ID'])))
    name = artist['Artist Name'].strip()
    artist_url = title_url(ARTIST_ARTICLE_OVERRIDES.get(artist_id, name))
    row = {
        'Artist ID': artist_id, 'Artist Name': name, 'Local': '', 'Data recolha': time.strftime('%Y-%m-%d'),
        'Latitude': '', 'Longitude': '', 'Artigo Wikipédia': '',
        'Local Wikipédia': '', 'Estado': 'pendente', 'Nota': ''
    }
    if '\ufffd' in name:
        row['Nota'] = 'The CSV name contains a replacement character; verify its spelling before searching.'
        return row
    try:
        article_response = fetch(artist_url)
    except Exception as e:
        row['Artigo Wikipédia'] = artist_url
        row['Nota'] = f'Direct article page failed to load ({type(e).__name__}); verify the article manually.'
        return row
    article = BeautifulSoup(article_response.text, 'html.parser')
    heading = article.select_one('#firstHeading')
    page_title = clean_text(heading)
    title_identity = norm(re.sub(r'\s*\([^)]*\)\s*$', '', page_title))
    expected_identity = norm(ARTIST_ARTICLE_OVERRIDES.get(artist_id, name).split('_(musician)')[0])
    if not title_identity or title_identity != expected_identity or not is_music_article(article):
        row['Artigo Wikipédia'] = article_response.url
        row['Nota'] = f'Resolved page "{page_title}" needs manual artist identity verification.'
        return row
    location, place_ref, note = origin_from_page(article, artist.get('Artist Type',''))
    row['Artigo Wikipédia'] = article_response.url
    if not location or not place_ref:
        row['Nota'] = note
        return row
    place_url = absolute_wiki_url(place_ref)
    row['Local'] = location
    row['Local Wikipédia'] = place_url
    if not place_ref.startswith('/wiki/'):
        row['Nota'] = note
        return row
    try:
        place_response = fetch(place_url)
    except Exception as e:
        row['Nota'] = f'{note} Place page failed to load ({type(e).__name__}).'
        return row
    place_soup = BeautifulSoup(place_response.text, 'html.parser')
    place_title = clean_text(place_soup.select_one('#firstHeading'))
    lat, lon = coordinates_from_page(place_soup)
    if lat is None:
        row['Nota'] = f'{note} The {place_title} article did not expose decimal coordinates; verify manually.'
        return row
    row['Local Wikipédia'] = place_response.url
    row['Latitude'], row['Longitude'] = f'{lat:.6f}', f'{lon:.6f}'
    row['Estado'] = 'confirmado'
    row['Nota'] = f'{note} Coordinates taken from the Wikipedia page for {place_title}.'
    return row

# The existing location file contains the batch with IDs % 4 == 3, so the adjacent batch is assigned to Person 3.
with open(STREAMS, encoding='utf-8-sig', newline='') as f:
    source_rows = list(csv.DictReader(f))
deduped = []
seen = set()
for r in source_rows:
    tup = tuple(r.items())
    if tup in seen:
        continue
    seen.add(tup)
    if not r.get('Artist ID','').strip() or not r.get('Artist Name','').strip():
        continue
    try:
        aid = int(float(r['Artist ID']))
    except ValueError:
        continue
    if aid % 4 == 2:
        deduped.append(r)

print(f'Person 3: {len(deduped)} artists in the ID % 4 == 2 batch.', flush=True)
print('Starting from Wikipedia Main Page.', flush=True)
home = fetch(MAIN)
if home.status_code != 200:
    raise RuntimeError(f'Wikipedia Main Page returned {home.status_code}')
print('Main Page loaded. Fetching artist and place articles at one request per second.', flush=True)

fields = ['Artist ID','Artist Name','Local','Latitude','Longitude','Artigo Wikipédia','Local Wikipédia','Estado','Nota','Data recolha']
results = []
for i, artist in enumerate(deduped, start=1):
    try:
        row = get_artist_record(artist)
    except Exception as e:
        row = {'Artist ID':str(int(float(artist['Artist ID']))),'Artist Name':artist['Artist Name'],'Data recolha':time.strftime('%Y-%m-%d'),
               'Local':'','Latitude':'','Longitude':'','Artigo Wikipédia':'','Local Wikipédia':'',
               'Estado':'pendente','Nota':f'Unexpected extraction error: {type(e).__name__}.'}
    results.append(row)
    if i % 10 == 0 or i == len(deduped):
        with open(OUTPUT,'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(results)
        confirmed=sum(x['Estado']=='confirmado' for x in results)
        print(f'Progress {i}/{len(deduped)}; confirmed locations {confirmed}; pending {i-confirmed}. Last: {row["Artist Name"]} -> {row["Local"] or row["Nota"]}',flush=True)
print(f'Saved to: {OUTPUT}',flush=True)

