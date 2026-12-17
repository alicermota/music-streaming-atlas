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
- [artist_awards.csv](artist_awards.csv) contains awards and nominations recorded in Wikidata. Coverage varies by artist.

From the repository root, rebuild the HTML from its template and the saved CSVs:

```sh
python build_dashboard.py . world_110m.json Music_Streaming_Atlas.html
```

To refresh the awards CSV from Wikidata, run `python collect_awards.py` before rebuilding. This step requires internet access. The [Plotly topology](https://cdn.plot.ly/world_110m.json) provides the map outlines. Artist locations come from the Wikipedia pages linked in the location CSV.

## How to read the analysis

The notebook and dashboard use [the same model](atlas_analysis.py). It compares three and four K-means profiles on career length and collaborative share. The score table uses the same five seeds for both. Adjusted Rand index (ARI) measures how consistently seeds assign artists to groups. Streams describe the resulting groups and are excluded from the fit.

The awards comparison keeps unmatched artists separate from matched records with zero P166 statements. The solo artist Zion is excluded from the awards analysis because its source item refers to the duo Zion & Lennox. The annual view requires positive career length. Its two rates share a denominator, which can create or strengthen a correlation.

Country proportions describe the mapped artists with assigned profiles, grouped by the dataset’s country label. A map point represents the verified place on Wikipedia. Smaller groups are omitted when fewer than five mapped artists qualify.

| Field | Definition |
| --- | --- |
| Artist ID | Identifier used to join the three CSVs. |
| Total Streams | Millions of streams in the supplied dataset. Missing totals are reconstructed when both solo and collaborative counts are available. |
| Collaborative share | Collaborative streams divided by positive total streams, shown as a percent. |
| Career length | Dataset reference year minus debut year. |
| Awards and nominations | P166 and P1411 statement counts from the matched Wikidata item. A zero is a zero count in the snapshot. |
| Awards or streams per career year | Recorded count divided by positive career length. |
| Place and coordinates | Verified birthplace or group origin from the linked Wikipedia article and place article. |
| Collected on | Date recorded in the location or award CSV. The dashboard’s **Method and sources** view reports the dates and unresolved counts. |

Check the shared analysis and scraper with offline fixtures:

```sh
python -m unittest test_atlas
```
