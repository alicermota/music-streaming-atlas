"""Refresh verified artist profiles using the Recording Academy's public pages."""
from pathlib import Path
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
FILE = ROOT / 'artist_awards.csv'
PREFIX = 'https://www.grammy.com/artists/'


def read_grammy_profile(html):
    """Read the artist heading and the official Wins counter."""
    soup = BeautifulSoup(html, 'html.parser')
    heading = soup.find('h1')
    label = soup.find('p', string=lambda value: value and value.strip() == 'Wins')
    if heading is None or label is None:
        return None
    count = label.find_next_sibling('p')
    if count is None or not count.get_text(strip=True).isdigit():
        return None
    return heading.get_text(' ', strip=True), int(count.get_text(strip=True))


def refresh():
    # The CSV preserves the reviewed Academy profile links, including stage-name variants.
    # An artist without a verified profile stays unavailable.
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


if __name__ == '__main__':
    refresh()
