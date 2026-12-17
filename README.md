# Music Streaming Atlas

A Programming for Data Science group project about genre, career length, collaborations and the geographic origins of highly streamed artists.

Open `GroupXX_PDS_2627.ipynb` in Jupyter with both CSV files next to it. Run the cells in order using Python with pandas, Matplotlib, Seaborn and Plotly 5.24 or newer. Rendering map backgrounds requires internet access.

- `artist_streams.csv` is the supplied dataset.
- `artist_locations.csv` holds the verified and pending Wikipedia records collected so far.
- In the repository, `main.py` contains the team’s earlier exploratory script. Use the notebook to reproduce the current results.

## Collect more locations

The script requires Requests and Beautiful Soup. The filename comes from Pessoa 3’s original implementation. It now queues artists without a record first, then revisits pending records. Within each set, artists with more reported streams are processed first.

```sh
python3 scrape_artist_locations_p3.py --dry-run
python3 scrape_artist_locations_p3.py
```

Use `--limit 20` to collect a smaller batch. Requests are spaced at least one second apart. Completed attempts are saved to `artist_locations_review.csv`. If Wikipedia is unavailable, the run stops and the next run resumes from the remaining artists. A complete run can take several minutes.

Review rows marked `pendente` for ambiguity or missing coordinates. When both Wikipedia pages verify the location, fill in the coordinates and mark that row `confirmado`. Apply confirmed rows and rerun the notebook.

```sh
python3 scrape_artist_locations_p3.py --merge-confirmed
```

Merging skips existing confirmations and keeps pending review rows in the review file.
