"""Collect Grammy wins from official profiles and review the winners archive."""
from pathlib import Path
import argparse
import re
import time
import unicodedata

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
FILE = ROOT / 'artist_awards.csv'
ARCHIVE_FILE = ROOT / 'grammy_winner_credits.csv'
ARCHIVE_URL = 'https://www.grammy.com/awards/'
PREFIX = 'https://www.grammy.com/artists/'


def read_grammy_profile(html):
    """Read the artist heading and the official Wins counter."""
    soup = BeautifulSoup(html, 'html.parser')
    heading = soup.find('h1')
    if heading is None:
        return None
    for paragraph in soup.find_all('p'):
        if paragraph.string and paragraph.string.strip() == 'Wins':
            count = paragraph.find_next_sibling('p')
            if count is not None and count.get_text(strip=True).isdigit():
                return heading.get_text(' ', strip=True), int(count.get_text(strip=True))
            break
    return None


def refresh():
    # The CSV preserves the reviewed Academy profile links, including stage-name variants.
    # Archive-derived estimates are reviewed separately.
    records = pd.read_csv(FILE)
    for index, row in records.iterrows():
        url = row['Grammy artist URL']
        if pd.isna(url) or not url.startswith(PREFIX):
            continue
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            response.encoding = 'utf-8'
            profile = read_grammy_profile(response.text)
            if profile is not None and profile[0] == row['Grammy artist name']:
                records.loc[index, 'Grammy wins'] = profile[1]
                records.loc[index, 'Collected on'] = pd.Timestamp.today().strftime('%Y-%m-%d')
            else:
                print('Profile changed:', row['Artist Name'])
        except requests.RequestException:
            print('Could not refresh:', row['Artist Name'])
        time.sleep(1)
    records.to_csv(FILE, index=False)


def archive_rows(html, year, url):
    """Read the entire winner table, including rows hidden by Show more."""
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table', id='nominations-table')
    rows = []
    if table is None:
        return rows
    for tr in table.find_all('tr', attrs={'data-nomination-id': True}):
        cells = tr.find_all('td', recursive=False)
        if len(cells) >= 3:
            rows.append({'Year': year, 'Category': cells[0].get_text(' ', strip=True),
                         'Winner credit': cells[1].get_text(' ', strip=True),
                         'Work': cells[2].get_text(' ', strip=True),
                         'Archive URL': url, 'Nomination ID': tr['data-nomination-id']})
    return rows


def collect_archive():
    response = requests.get(ARCHIVE_URL, timeout=40)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, 'html.parser')
    links = {}
    for link in soup.find_all('a', href=True):
        match = re.search(r'Annual Grammy Awards\s*\|\s*(\d{4})', link.get_text(' ', strip=True), re.I)
        if match:
            year = int(match.group(1))
            if 1959 <= year <= 2026:
                links[year] = link['href']
    if sorted(links) != list(range(1959, 2027)):
        raise ValueError('The archive index does not contain all 68 ceremonies.')
    rows = []
    for year, url in sorted(links.items()):
        response = requests.get(url, timeout=40)
        response.raise_for_status()
        winners = archive_rows(response.content, year, url)
        winner_table = pd.DataFrame(winners)
        if len(winners) < 20 or winner_table['Nomination ID'].duplicated().any():
            raise ValueError(f'Incomplete or repeated winner records for {year}')
        rows.extend(winners)
        print(year, len(winners))
        time.sleep(1)
    pd.DataFrame(rows).to_csv(ARCHIVE_FILE, index=False)


def normalise_name(text):
    text = unicodedata.normalize('NFKD', text.casefold()).replace('&', ' and ').replace('$', 's')
    # Remove accents and punctuation before searching whole names.
    letters = []
    for character in text:
        if not unicodedata.combining(character):
            letters.append(character)
    text = ''.join(letters)
    return re.sub(r'[^\w]+', ' ', text).strip()


def review_archive_matches():
    """Report candidates to review. A text mention is not necessarily a win."""
    records = pd.read_csv(FILE)
    archive = pd.read_csv(ARCHIVE_FILE)
    if set(archive['Year']) != set(range(1959, 2027)):
        raise ValueError('All 68 years are required for an archive comparison.')
    credits = ' ' + archive['Winner credit'].fillna('').map(normalise_name) + ' '
    archive_artists = records[records['Match status'] == 'Archive no matched win']
    for _, row in archive_artists.iterrows():
        matches = pd.Series(False, index=archive.index)
        names = row['Archive searched names'].split(' | ')
        for name in names:
            term = normalise_name(name)
            if term:
                name_matches = credits.str.contains(' ' + term + ' ', regex=False)
                matches = matches | name_matches
        winner_matches = archive.loc[matches, ['Year', 'Category', 'Winner credit']]
        if not winner_matches.empty:
            print(row['Artist Name'])
            print(winner_matches.to_string(index=False))
            print('Saved review:', row['Archive review'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', action='store_true', help='Download all 68 competitive winner tables.')
    parser.add_argument('--review', action='store_true', help='Review name matches in the saved winner archive.')
    args = parser.parse_args()
    if args.archive:
        collect_archive()
    elif args.review:
        review_archive_matches()
    else:
        refresh()
