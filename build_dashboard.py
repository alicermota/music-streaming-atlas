"""Build the standalone Music Streaming Atlas dashboard (one HTML file, works offline).

Usage:  python build_dashboard.py <folder with the CSVs> world_110m.json <output.html>
"""
import argparse, json, re
from pathlib import Path

import pandas as pd
import plotly
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).parent
WIKI = 'https://en.wikipedia.org/wiki/'
T, S, C, L, F = 'Total Streams', 'Solo Streams', 'Collaborative Streams', 'Lead Streams', 'Feature Streams'

# Archetype keys, display names and colours (names describe the cluster medians, see name_clusters).
ARCHETYPES = {
    'legend':  {'label': 'Long-Running Legends', 'color': '#f2c14e'},
    'solo':    {'label': 'Solo Icons',           'color': '#62e1ac'},
    'host':    {'label': 'Collab Headliners',    'color': '#6fb1ff'},
    'feature': {'label': 'Feature Kings',        'color': '#ff7a90'},
}

# Grouping of the dataset's country column into world regions (only used to compare regions).
REGIONS = {
    'North America': ['United States', 'Canada'],
    'Latin America & Caribbean': ['Argentina', 'Barbados', 'Brazil', 'Chile', 'Colombia', 'Cuba', 'Dominican Republic',
                                  'Guatemala', 'Jamaica', 'Mexico', 'Panama', 'Trinidad and Tobago', 'Venezuela'],
    'UK & Ireland': ['United Kingdom', 'Ireland'],
    'Continental Europe': ['Austria', 'Belgium', 'Denmark', 'France', 'Germany', 'Iceland', 'Italy', 'Netherlands',
                           'Norway', 'Russia', 'Spain', 'Sweden'],
    'Asia': ['India', 'Japan', 'Nepal', 'Pakistan', 'Philippines', 'South Korea'],
    'Africa': ['DR Congo', 'Morocco', 'Nigeria', 'Senegal', 'South Africa'],
    'Oceania': ['Australia', 'New Zealand'],
}
COUNTRY_REGION = {country: region for region, countries in REGIONS.items() for country in countries}


def load_artists(folder):
    a = pd.read_csv(folder / 'artist_streams.csv')
    a = a.drop_duplicates().dropna(subset=['Artist ID', 'Artist Name']).copy()
    a['Artist ID'] = a['Artist ID'].astype(int)
    a['Artist Name'] = a['Artist Name'].str.strip()
    a['Primary Genre'] = a['Primary Genre'].replace('Sertanjeo', 'Sertanejo')
    a['Country'] = a['Country of Origin'].replace('Scotland', 'United Kingdom')
    a['Region'] = a['Country'].map(COUNTRY_REGION).fillna('Other')
    a['Career years'] = a['Year'] - a['Debut Year']
    # Same fills as the notebook: total = solo + collaborative.
    gap = a[T].isna()
    a.loc[gap, T] = (a.loc[gap, S] + a.loc[gap, C]).round(1)
    for missing, other in [(S, C), (C, S)]:
        gap = a[missing].isna() & a[other].between(0, a[T])
        a.loc[gap, missing] = (a.loc[gap, T] - a.loc[gap, other]).round(1)
    # Feature streams missing: total = lead + feature.
    gap = a[F].isna() & a[L].between(0, a[T] * 1.01)
    a.loc[gap, F] = (a.loc[gap, T] - a.loc[gap, L]).clip(lower=0).round(1)

    # Three ways an artist's streams are earned. They add up to 100%:
    #   solo     = own songs with nobody else
    #   feature  = guest on someone else's song
    #   host     = lead artist on a collaboration (what is left: collaborative minus feature)
    a['Solo %'] = (100 * a[S] / a[T]).clip(0, 100)
    a['Feature %'] = (100 * a[F] / a[T]).clip(0, 100)
    a['Host %'] = (100 - a['Solo %'] - a['Feature %']).clip(0, 100)
    # Rows where the two splits in the CSV disagree by more than 1% of the total.
    a['Split mismatch'] = ((a[S] + a[F]) > a[T] * 1.01) | ((a[L] + a[F] - a[T]).abs() > a[T] * 0.01)
    a['Total billions'] = a[T] / 1000
    a['Billions per year'] = a['Total billions'] / a['Career years'].where(a['Career years'] > 0)
    return a


def add_archetypes(a):
    features = ['Solo %', 'Host %', 'Feature %', 'Career years']
    fit = a.loc[a['Career years'].ge(0)].dropna(subset=features).copy()
    X = StandardScaler().fit_transform(fit[features])
    scores = {k: round(float(silhouette_score(X, KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X))), 3)
              for k in range(2, 8)}
    fit['Cluster'] = KMeans(n_clusters=4, n_init=10, random_state=42).fit_predict(X)
    med = fit.groupby('Cluster')[features].median()
    # Name each cluster after what stands out in its medians.
    legend = med['Career years'].idxmax()
    rest = med.drop(legend)
    solo = rest['Solo %'].idxmax()
    rest = rest.drop(solo)
    feature = rest['Feature %'].idxmax()
    host = rest.drop(feature).index[0]
    names = {legend: 'legend', solo: 'solo', feature: 'feature', host: 'host'}
    a['Archetype'] = fit['Cluster'].map(names).reindex(a.index)
    # "Fast riser": at most 10 career years and in the top quarter for streams per career year.
    cut = a['Billions per year'].quantile(0.75)
    a['Fast riser'] = a['Career years'].between(1, 10) & a['Billions per year'].ge(cut)
    return a, scores


def coastline(topology_file):
    topo = json.loads(topology_file.read_text())
    sx, sy = topo['transform']['scale']
    tx, ty = topo['transform']['translate']
    outline, indices = [[], []], set()

    def collect(item):
        if isinstance(item, int):
            indices.add(item if item >= 0 else ~item)
        else:
            for child in item:
                collect(child)

    coast = topo['objects']['coastlines']
    for geometry in coast.get('geometries', [coast]):
        collect(geometry.get('arcs', []))
    for index in sorted(indices):
        x = y = 0
        for dx, dy in topo['arcs'][index]:
            x += dx
            y += dy
            outline[0].append(round(x * sx + tx, 3))
            outline[1].append(round(y * sy + ty, 3))
        outline[0].append(None)
        outline[1].append(None)
    return outline


def build(folder, topology_file, output_file):
    artists, scores = add_archetypes(load_artists(folder))

    locations = pd.read_csv(folder / 'artist_locations.csv', encoding='utf-8-sig')
    ok = (locations['Status'].eq('confirmed') & locations['Latitude'].between(-90, 90)
          & locations['Longitude'].between(-180, 180)
          & locations['Wikipedia article'].str.startswith(WIKI, na=False)
          & locations['Wikipedia place'].str.startswith(WIKI, na=False))
    places = locations.loc[ok, ['Artist ID', 'Place', 'Latitude', 'Longitude', 'Wikipedia article', 'Wikipedia place']]
    awards = pd.read_csv(folder / 'artist_awards.csv')
    awards = awards.loc[awards['Wikidata item'].notna(), ['Artist ID', 'Wikidata item', 'Awards', 'Nominations']]

    table = (artists.merge(places, on='Artist ID', how='left', validate='one_to_one')
                    .merge(awards, on='Artist ID', how='left', validate='one_to_one'))
    columns = {
        'Artist ID': 'id', 'Artist Name': 'name', 'Primary Genre': 'genre', 'Primary Language': 'language',
        'Country': 'country', 'Region': 'region', 'Artist Type': 'type', 'Debut Year': 'debut',
        'Career years': 'years', 'Total billions': 'total', 'Billions per year': 'perYear',
        'Solo %': 'solo', 'Host %': 'host', 'Feature %': 'feat', 'Split mismatch': 'mismatch',
        'Archetype': 'arch', 'Fast riser': 'fast', 'Awards': 'awards', 'Nominations': 'noms',
        'Wikidata item': 'wikidata', 'Place': 'place', 'Latitude': 'lat', 'Longitude': 'lon',
        'Wikipedia article': 'artistUrl', 'Wikipedia place': 'placeUrl',
    }
    table = table[list(columns)].rename(columns=columns).round({'total': 3, 'perYear': 3, 'solo': 1, 'host': 1, 'feat': 1})
    data = json.dumps({
        'artists': json.loads(table.to_json(orient='records')),
        'archetypes': ARCHETYPES,
        'silhouette': scores,
        'outline': coastline(topology_file),
    }, ensure_ascii=False).replace('<', '\\u003c')

    plotly_js = (Path(plotly.__file__).parent / 'package_data' / 'plotly.min.js').read_text()
    html = (ROOT / 'dashboard_template.html').read_text()
    html = html.replace('<!-- PLOTLY_JS -->', re.sub(r'</script', lambda _: '<\\/script', plotly_js, flags=re.IGNORECASE))
    html = html.replace('<!-- PROJECT_DATA -->', data)
    output_file.write_text(html)
    return table, scores


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('topology_file', type=Path)
    parser.add_argument('output_file', type=Path)
    args = parser.parse_args()
    table, scores = build(args.folder, args.topology_file, args.output_file)
    print(table['arch'].value_counts().to_dict(), scores)
