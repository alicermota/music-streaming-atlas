"""Shared profile and awards calculations for the notebook and dashboard."""
from itertools import combinations

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

FEATURES = ['Career Length', 'Collaborative (%)']
SEEDS = [42, 0, 7, 17, 29]
PROFILES = {
    'solo': {'label': 'Solo-led', 'color': '#62e1ac'},
    'mixed': {'label': 'Mixed catalogues', 'color': '#bd9aff'},
    'collab': {'label': 'Collaboration-led', 'color': '#6fb1ff'},
    'legend': {'label': 'Long-career catalogues', 'color': '#f2c14e'},
}
MIN_AWARD_SAMPLE = 10
MIN_COUNTRY_SAMPLE = 5


def fit_profiles(artists):
    """Compare k=3 and k=4 using the same two features, artists and starting seeds."""
    fit = artists.loc[artists['Career Length'].ge(0)
                      & artists['Collaborative (%)'].between(0, 100)].copy()
    fit = fit.sort_values('Artist ID')
    scaled = StandardScaler().fit_transform(fit[FEATURES])
    models = {}
    mappings = {}
    checks = []
    summaries = []
    for k in (3, 4):
        runs = [KMeans(n_clusters=k, n_init=10, random_state=seed).fit(scaled) for seed in SEEDS]
        model = runs[0]
        models[k] = model
        agreement = [adjusted_rand_score(a.labels_, b.labels_) for a, b in combinations(runs, 2)]
        scores = [silhouette_score(scaled, run.labels_) for run in runs]
        checks.append({
            'Profiles': k, 'Mean silhouette': sum(scores) / len(scores),
            'Mean seed agreement (ARI)': sum(agreement) / len(agreement),
            'Minimum seed agreement (ARI)': min(agreement),
        })

        described = fit.assign(Cluster=model.labels_)
        medians = described.groupby('Cluster')[FEATURES].median()
        longest = medians['Career Length'].idxmax()
        remaining = medians.drop(longest)['Collaborative (%)'].sort_values().index
        names = {longest: 'legend', **dict(zip(remaining, ['solo', 'collab'] if k == 3 else ['solo', 'mixed', 'collab']))}
        mappings[k] = names
        described['Archetype'] = described['Cluster'].map(names)
        distances = model.transform(scaled)
        described['Centre distance'] = distances[range(len(described)), model.labels_]
        for key in PROFILES:
            group = described[described['Archetype'] == key]
            if group.empty:
                continue
            collaborative = group['Collaborative (%)'].median()
            summaries.append({
                'Profiles': k, 'Key': key, 'Profile': PROFILES[key]['label'], 'Artists': len(group),
                'Median career years': group['Career Length'].median(),
                'Median solo (%)': 100 - collaborative, 'Median collaborative (%)': collaborative,
                'Median streams (billions)': group['Total Streams (billions)'].median(),
                'Examples': ', '.join(group.nsmallest(2, 'Centre distance')['Artist Name']),
            })
    comparison = pd.DataFrame(checks)
    # Choose the better mean silhouette, with the smaller model winning exact ties.
    chosen = int(comparison.sort_values(['Mean silhouette', 'Profiles'], ascending=[False, True]).iloc[0]['Profiles'])
    model = models[chosen]
    fit['Archetype'] = pd.Series(model.labels_, index=fit.index).map(mappings[chosen])
    fit['Profile'] = fit['Archetype'].map({k: v['label'] for k, v in PROFILES.items()})
    return fit, comparison, pd.DataFrame(summaries), chosen


def merge_awards(artists, awards):
    # Use verified profile counts and explicit zero matches from the reviewed archive.
    # Select unique official profile records and reviewed archive estimates.
    has_profile = awards['Grammy artist URL'].str.startswith(
        'https://www.grammy.com/artists/', na=False)
    duplicate = awards['Grammy artist URL'].duplicated(keep=False)
    verified = has_profile & awards['Match status'].eq('Verified')
    archive_zero = awards['Match status'].eq('Archive no matched win') & awards['Grammy wins'].eq(0)
    records = awards.loc[(verified | archive_zero) & ~(has_profile & duplicate)].copy()
    records = records.rename(columns={'Grammy wins': 'Awards'})
    joined = artists.merge(
        records[['Artist ID', 'Grammy artist URL', 'Awards', 'Match status', 'Archive review']],
        on='Artist ID', how='left', validate='one_to_one'
    )
    joined['Awards'] = joined['Awards'].where(joined['Awards'].ge(0))
    joined['Awards status'] = 'Unavailable'
    joined.loc[joined['Awards'].eq(0), 'Awards status'] = 'Zero on record'
    joined.loc[joined['Awards'].eq(0) & joined['Match status'].eq('Archive no matched win'),
               'Awards status'] = 'No matched win (archive)'
    joined.loc[joined['Awards'].gt(0), 'Awards status'] = 'At least one on record'
    years = joined['Career Length'].where(joined['Career Length'].gt(0))
    joined['Awards per year'] = joined['Awards'] / years
    joined['Streams per year (billions)'] = joined['Total Streams (billions)'] / years
    joined['Debut era'] = pd.cut(joined['Debut Year'], [-float('inf'), 1999, 2009, 2014, float('inf')],
                                labels=['Before 2000', '2000–09', '2010–14', '2015 onwards'])
    return joined


def award_correlations(artists):
    comparisons = []
    groups = [('Overall', artists)]
    groups += list(artists.groupby('Debut era', observed=True))
    for label, group in groups:
        rows = group.dropna(subset=['Awards', 'Total Streams (billions)'])
        rates = rows.dropna(subset=['Awards per year', 'Streams per year (billions)'])
        # Spearman is the Pearson correlation of the ranks of the two variables.
        lifetime = None
        annual = None
        if len(rows) >= MIN_AWARD_SAMPLE:
            lifetime = rows['Awards'].rank().corr(rows['Total Streams (billions)'].rank())
        if len(rates) >= MIN_AWARD_SAMPLE:
            annual = rates['Awards per year'].rank().corr(rates['Streams per year (billions)'].rank())
        comparisons.append({'Debut era': label, 'Lifetime N': len(rows), 'Lifetime Spearman': lifetime,
                            'Annual-rate N': len(rates), 'Annual-rate Spearman': annual})
    return pd.DataFrame(comparisons)
