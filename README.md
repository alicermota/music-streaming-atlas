# Music Streaming Atlas

Programming for Data Science project by Group 17. The notebook analyses 500 highly streamed artists and maps their verified places of origin. The standalone dashboard explores streaming, career profiles and awards.

## Open the project

| File | How to use it |
| --- | --- |
| [Group17_PDS_2627.ipynb](Group17_PDS_2627.ipynb) | Open in Jupyter with the three CSV files beside it. Choose **Run All**. The saved location data is used by default. |
| [Music_Streaming_Atlas.html](Music_Streaming_Atlas.html) | Download and open in a browser. The HTML embeds the data, charts and map outlines and works offline. |

Install the Python packages used by the notebook and build scripts:

```sh
python -m pip install pandas matplotlib seaborn plotly scikit-learn requests beautifulsoup4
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
