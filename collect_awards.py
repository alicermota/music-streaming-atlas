# Award counts per artist from Wikidata (property P166 "award received", P1411 "nominated for"),
# reached through the English Wikipedia article already confirmed for each artist.
from pathlib import Path

import pandas as pd, requests, time

ROOT = Path(__file__).resolve().parent
loc = pd.read_csv(ROOT / 'artist_locations.csv', encoding='utf-8-sig')
loc = loc[loc['Wikipedia article'].notna()]
S = requests.Session(); S.headers['User-Agent'] = 'Group17-PDS-course-project/1.0 (university data science project)'
res = {}
urls = loc['Wikipedia article'].tolist()
for i in range(0, len(urls), 80):
    vals = ' '.join('<%s>' % u for u in urls[i:i+80])
    q = '''SELECT ?a ?i (COUNT(DISTINCT ?aw) AS ?wins) (COUNT(DISTINCT ?nm) AS ?noms) WHERE { VALUES ?a { %s }
      ?a schema:about ?i . OPTIONAL { ?i p:P166 ?aw } OPTIONAL { ?i p:P1411 ?nm } } GROUP BY ?a ?i''' % vals
    for attempt in range(4):
        r = S.post('https://query.wikidata.org/sparql', data={'query': q, 'format': 'json'}, timeout=90)
        if r.status_code == 200: break
        time.sleep(10)
    for b in r.json()['results']['bindings']:
        res[b['a']['value']] = (b['i']['value'].rsplit('/',1)[1], int(b['wins']['value']), int(b['noms']['value']))
    time.sleep(2)
loc['Wikidata item'] = loc['Wikipedia article'].map(lambda u: res.get(u, (None,))[0])
loc['Awards'] = loc['Wikipedia article'].map(lambda u: res.get(u, (None,None,None))[1])
loc['Nominations'] = loc['Wikipedia article'].map(lambda u: res.get(u, (None,None,None))[2])
out = loc[['Artist ID','Artist Name','Wikipedia article','Wikidata item','Awards','Nominations']].copy()
out['Collected on'] = pd.Timestamp.today().strftime('%Y-%m-%d')
out.to_csv(ROOT / 'artist_awards.csv', index=False)
print(out['Wikidata item'].isna().sum(), 'unmatched'); print(out.describe()); print((out.Awards==0).sum(), 'zero awards')
print(out.sort_values('Awards', ascending=False).head(15)[['Artist Name','Awards','Nominations']])
print(out[out['Wikidata item'].isna()]['Artist Name'].tolist())
