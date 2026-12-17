import argparse
import csv
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote
# Install requests and beautifulsoup4 in the project environment before running this script.
import requests
from bs4 import BeautifulSoup

BASE = Path(__file__).resolve().parent
STREAMS = BASE / 'artist_streams.csv'
LOCATIONS = BASE / 'artist_locations.csv'
OUTPUT = BASE / 'artist_locations_review.csv'
FIELDS = ['Artist ID', 'Artist Name', 'Local', 'Latitude', 'Longitude',
          'Artigo Wikipédia', 'Local Wikipédia', 'Estado', 'Nota', 'Data recolha']
WIKI_PREFIX = 'https://en.wikipedia.org/wiki/'
MAIN = 'https://en.wikipedia.org/wiki/Main_Page'

# Some unqualified Wikipedia titles resolve to a different person.
ARTIST_ARTICLE_OVERRIDES = {
    '0': 'Drake_(musician)',
    '16': 'Future_(rapper)',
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
        try:
            wait = max(10, int(retry_after))
        except ValueError:
            # An HTTP-date may also be sent. Stop and keep the checkpoint.
            response.raise_for_status()
        if wait > 60:
            response.raise_for_status()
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
    return WIKI_PREFIX + quote(name.replace(' ', '_'), safe='()_,')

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
        label, td = row_by_labels(infobox, {'origin', 'formed', 'formation'})
        if td is None:
            return None, None, 'No Origin or Formation field was found for the group.'
        anchors = [a for a in td.select('a[href]') if a.get('href','').startswith('/wiki/') and ':' not in a['href'].removeprefix('/wiki/')]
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
    if place is None and norm(label) in {'birthplace', 'place of birth'}:
        place = td
    if place is not None:
        anchor = place.select_one('a[href^="/wiki/"]')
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
    except requests.HTTPError as error:
        if error.response.status_code != 404:
            raise
        row['Artigo Wikipédia'] = artist_url
        row['Nota'] = 'Direct article title not found; verify the article manually.'
        return row
    article = BeautifulSoup(article_response.text, 'html.parser')
    heading = article.select_one('#firstHeading')
    page_title = clean_text(heading)
    title_identity = norm(re.sub(r'\s*\([^)]*\)\s*$', '', page_title))
    expected_title = ARTIST_ARTICLE_OVERRIDES.get(artist_id, name).replace('_', ' ')
    expected_identity = norm(re.sub(r'\s*\([^)]*\)\s*$', '', expected_title))
    if (not article_response.url.startswith(WIKI_PREFIX)
            or not title_identity or title_identity != expected_identity
            or not is_music_article(article)):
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
    except requests.HTTPError as error:
        if error.response.status_code != 404:
            raise
        row['Nota'] = f'{note} The linked place page was not found.'
        return row
    if not place_response.url.startswith(WIKI_PREFIX):
        row['Nota'] = f'{note} The place link redirected outside English Wikipedia.'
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


def read_rows(path):
    if not path.exists():
        return []
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def write_rows(path, rows):
    # Write a complete replacement so an interrupted run leaves the last checkpoint intact.
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def source_artists():
    artists = {}
    for row in read_rows(STREAMS):
        row['Artist Name'] = row['Artist Name'].strip()
        if row['Artist ID'].strip() and row['Artist Name']:
            artist_id = str(int(row['Artist ID']))
            if artist_id in artists and row != artists[artist_id]:
                raise ValueError(f'Conflicting source records for artist ID {artist_id}.')
            artists[artist_id] = row
    return artists


def ranked_candidates(artists, existing, reviewed):
    recorded = {row['Artist ID'] for row in existing}
    confirmed = {row['Artist ID'] for row in existing if row['Estado'] == 'confirmado'}
    attempted = {row['Artist ID'] for row in reviewed}
    candidates = [row for artist_id, row in artists.items()
                  if artist_id not in confirmed and artist_id not in attempted]
    # New IDs first, then previously pending IDs. Highest stream count first within each group.
    return sorted(candidates, key=lambda row: (
        row['Artist ID'] in recorded, -float(row['Total Streams'] or -1)
    ))


def merge_confirmed(artists, existing, reviewed):
    if len({row['Artist ID'] for row in existing}) != len(existing):
        raise ValueError('Resolve duplicate IDs in artist_locations.csv before merging.')
    merged = {row['Artist ID']: row for row in existing}
    changed = 0
    for row in reviewed:
        artist_id = row['Artist ID']
        if row['Estado'] != 'confirmado':
            continue
        if merged.get(artist_id, {}).get('Estado') == 'confirmado':
            continue
        lat, lon = float(row['Latitude']), float(row['Longitude'])
        if (artist_id not in artists
                or row['Artist Name'] != artists[artist_id]['Artist Name']
                or not row['Local'].strip()
                or not (-90 <= lat <= 90 and -180 <= lon <= 180)
                or not row['Artigo Wikipédia'].startswith(WIKI_PREFIX)
                or not row['Local Wikipédia'].startswith(WIKI_PREFIX)):
            raise ValueError(f'Check the confirmed review row for artist ID {artist_id}.')
        merged[artist_id] = row
        changed += 1
    if changed:
        write_rows(LOCATIONS, merged.values())
    print(f'Added or updated {changed} confirmed locations.')


def main():
    parser = argparse.ArgumentParser(description='Collect more artist origins from English Wikipedia.')
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument('--dry-run', action='store_true', help='Show the collection queue without requesting pages.')
    commands.add_argument('--merge-confirmed', action='store_true', help='Add reviewed confirmations to the map data.')
    parser.add_argument('--limit', type=int, help='Maximum number of artists to process in this run.')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be at least one.')

    artists = source_artists()
    existing = read_rows(LOCATIONS)
    reviewed = read_rows(OUTPUT)
    if args.merge_confirmed:
        merge_confirmed(artists, existing, reviewed)
        return 0

    candidates = ranked_candidates(artists, existing, reviewed)[:args.limit]
    print(f'{len(candidates)} artists queued; {len(reviewed)} already attempted in the review file.', flush=True)
    if args.dry_run:
        for artist in candidates[:10]:
            print(artist['Artist ID'], artist['Artist Name'], artist['Total Streams'])
        return 0
    if not candidates:
        return 0

    try:
        fetch(MAIN)
        for number, artist in enumerate(candidates, start=1):
            record = get_artist_record(artist)
            reviewed.append(record)
            write_rows(OUTPUT, reviewed)
            print(f'{number}/{len(candidates)} {record["Artist Name"]}: {record["Estado"]}', flush=True)
    except requests.RequestException as error:
        print(f'Wikipedia lookup stopped: {error}', file=sys.stderr)
        print('Run the same command again to resume. Completed rows are retained.', file=sys.stderr)
        return 1
    print(f'Review file: {OUTPUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
