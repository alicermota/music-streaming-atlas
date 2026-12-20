# Music Streaming Atlas

Programming for Data Science project by Group 17. The notebook analyses 500 highly streamed artists and maps their verified places of origin. The standalone dashboard explores streaming, career profiles and awards.

## Open the project

| File | How to use it |
| --- | --- |
| [Group17_PDS_2627.ipynb](Group17_PDS_2627.ipynb) | Open in Jupyter with the three CSVs and `atlas_analysis.py` beside it. Choose **Run All**. The saved location data is used by default. |
| [Music_Streaming_Atlas.html](Music_Streaming_Atlas.html) | Download and open in a browser. The HTML embeds the data, charts and map outlines and works offline. |

Install the Python packages used by the notebook and build scripts:

```sh
python -m pip install -r requirements.txt
```

## Data and rebuild

- [artist_streams.csv](artist_streams.csv) contains the supplied streaming data.
- [artist_locations.csv](artist_locations.csv) records English Wikipedia locations, coordinates and verification notes. The location scraper is in the notebook.
- [artist_awards.csv](artist_awards.csv) contains competitive GRAMMY wins from Recording Academy artist profiles and estimated zeros from a full archive search. Match status, links, searched names and review notes distinguish the two sources.

From the repository root, rebuild the HTML from its template and the saved CSVs:

```sh
python build_dashboard.py . world_110m.json Music_Streaming_Atlas.html
```

To refresh the verified Grammy profiles, run `python collect_awards.py` before rebuilding. To download the complete 1959–2026 winners archive, run `python collect_awards.py --archive`. Run `python collect_awards.py --review` to print the name matches for review. The saved `grammy_winner_credits.csv` includes the credited name, year, category and official ceremony URL. This step requires internet access. The [Plotly topology](https://cdn.plot.ly/world_110m.json) provides the map outlines. Artist locations come from the Wikipedia pages linked in the location CSV.

## How to read the analysis

The notebook and dashboard use [the same model](atlas_analysis.py). It compares three and four K-means profiles on career length and collaborative share. The score table uses the same five seeds for both. Adjusted Rand index (ARI) measures how consistently seeds assign artists to groups. Streams describe the resulting groups and are excluded from the fit.

The Grammy comparison uses the Recording Academy’s published Wins counter through the 2026 ceremony. Artist profile links were found using the Academy’s public sitemap and artist search, with reviewed name variants. For the 170 artists without verified profiles, we searched all 5,011 competitive winning records across 68 ceremonies by stage name and known aliases (Wikidata was used for identity aliases only). No recipient matching these artists was found after reviewing false-positive mentions. We record an estimated zero for these artists, separately from the 155 verified zero counts. The primary comparison includes all 500 artists. A profile-only sensitivity comparison uses the 330 verified artists. An archive-derived zero can miss a credit under another name. The annual view requires positive career length. Its two rates share a denominator, which can create or strengthen a correlation.

Country proportions describe the mapped artists with assigned profiles, grouped by the dataset’s country label. A map point represents the verified place on Wikipedia. Smaller groups are omitted when fewer than five mapped artists qualify.

| Field | Definition |
| --- | --- |
| Artist ID | Identifier used to join the three CSVs. |
| Total Streams | Millions of streams in the supplied dataset. Missing totals are reconstructed when both solo and collaborative counts are available. |
| Collaborative share | Collaborative streams divided by positive total streams, shown as a percent. |
| Career length | Dataset reference year minus debut year. |
| Grammy wins | Recording Academy profile Wins counter or estimated zero after archive search. Match status distinguishes verified and archive-derived records. Each record preserves its source evidence. |
| Grammy wins or streams per career year | Recorded count divided by positive career length. |
| Place and coordinates | Verified birthplace or group origin from the linked Wikipedia article and place article. |
| Collected on | Date recorded in the location or award CSV. The dashboard’s **Method and sources** view reports the dates and unresolved counts. |

Check the shared analysis and scraper with offline fixtures:

```sh
python -m unittest test_atlas
```
