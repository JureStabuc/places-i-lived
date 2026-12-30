# Places I've lived: street data

The Python script behind my Observable notebook *Places I've lived*. It downloads every street in the seven cities I've lived in (Maribor, Ljubljana, Antwerp, Oslo, Cardiff, Southampton and London) from OpenStreetMap and saves them in one file, `places.parquet`, which the notebook reads.

## What it does

For each city the script:

1. Downloads the street network inside the city's official boundary, using [OSMnx](https://github.com/gboeing/osmnx).
2. Keeps only the biggest connected network, so small islands far from the city (like Flat Holm off Cardiff) are left out.
3. Converts the streets to metres around the city centre, so every city is measured the same way.
4. Saves the city to `cities/<name>.parquet` as soon as it's done.

At the end it combines all saved cities into `places.parquet`, with one row per street: the city name and the street's points as metres east (`xs`) and north (`ys`) of the centre.

The data comes from OpenStreetMap's free public server, which is sometimes busy. If a download fails, the script waits and tries again, and skips a city that keeps failing. Run it again later and it only fetches the cities that are missing.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python download_cities.py
```

To change the cities, edit the `PLACES` list at the top of the script. To include footpaths as well as streets, set `NETWORK = "all"`.

## Credits

Street data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, available under the Open Database License (ODbL).
Downloaded with [OSMnx](https://github.com/gboeing/osmnx) by Geoff Boeing.
