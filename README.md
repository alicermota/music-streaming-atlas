# Music Streaming Atlas dashboard

`Music_Streaming_Atlas.html` is a separate dashboard that goes with the notebook. Open it in a browser. The data, charts and map outlines are inside the file, so it runs without Python and without an internet connection.

Sections:

- **Overview**: how the top artists earn their streams (solo songs, collaborations they headline, guest features) and the four success archetypes.
- **Archetype map**: the archetypes on the origin map, the archetype mix by region or country, and career length against solo share.
- **Awards vs streams**: award counts against total streams, with a rank correlation that updates with the filters.
- **Artists**: a searchable, sortable directory with a profile for each artist.
- **Method and sources**.

The filters at the top apply to every section.

## Data

- `artist_streams.csv` and `artist_locations.csv`: the same files as the notebook, with the same fills for missing stream counts.
- `artist_awards.csv`: number of "award received" (P166) and "nominated for" (P1411) statements on each artist's Wikidata item, found through the artist's confirmed English Wikipedia article. Made by `collect_awards.py`. Wikidata is incomplete, so these are awards on record, not every award won.

The archetypes come from K-means with four groups on four standardised variables (solo share, headlining share, guest share, career years; random seed 42).

## Rebuild

Install pandas, plotly, scikit-learn and requests, then run from this folder:

    python collect_awards.py          # optional: refreshes ../artist_awards.csv from Wikidata
    python build_dashboard.py .. world_110m.json ../Music_Streaming_Atlas.html

The topology file comes from https://cdn.plot.ly/world_110m.json and is used only for the basemap. Artist origins come only from the confirmed Wikipedia locations in `artist_locations.csv`.
