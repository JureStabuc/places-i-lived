"""
Places I've lived: download each city's roads and save them for the notebook.

- Each city is saved to cities/<name>.parquet as soon as it's downloaded.
- Running the script again skips cities that are already saved.
- If the server is busy, it waits and tries again; a city that keeps failing is skipped.
- At the end, all saved cities are combined into places.parquet.

Run:  python download_cities.py
"""
import time
from pathlib import Path

import osmnx as ox
import pyarrow as pa
import pyarrow.parquet as pq

# The cities, in the order I lived in them
PLACES = [
    ("Maribor", "Maribor, Slovenia"),
    ("Ljubljana", "Ljubljana, Slovenia"),
    ("Antwerp", "Antwerpen, Belgium"),
    ("Oslo", "Oslo, Norway"),
    ("Cardiff", "Cardiff, Wales"),
    ("Southampton", "Southampton, England"),
    ("London", "Greater London, England"),
]
NETWORK = "drive"     # "drive" = streets only, "all" = streets and footpaths
ATTEMPTS = 5          # how many times to try each city
FIRST_WAIT = 60       # seconds to wait after the first failure; doubles each time

CITY_FOLDER = Path("cities")          # one file per city
OUTPUT = Path("places.parquet")       # all cities together, for the notebook

# Save downloads on disk, so running the script again doesn't download them again
ox.settings.use_cache = True
ox.settings.requests_timeout = 600    # big cities need several minutes on the server

# The table layout: one row per street
SCHEMA = pa.schema([
    ("city", pa.string()),
    ("xs", pa.list_(pa.int32())),     # metres east of the city centre
    ("ys", pa.list_(pa.int32())),     # metres north of the city centre
])


def download_city(name, query):
    """Download every road in a city and return it as a table in metres."""
    # Download the road network inside the city's boundary.
    # osmnx keeps only the biggest connected network, so far-away islands are dropped.
    G = ox.graph_from_place(query, network_type=NETWORK)

    # One line per street, not one per direction of traffic
    G = ox.convert.to_undirected(G)

    # Turn the network into a table of street lines (longitude/latitude)
    streets = ox.graph_to_gdfs(G, nodes=False)

    # Find the middle of the city
    west, south, east, north = streets.total_bounds
    centre_lon = (west + east) / 2
    centre_lat = (south + north) / 2

    # Convert to metres around that middle point, so every city is measured the same way
    metres = f"+proj=aeqd +lat_0={centre_lat} +lon_0={centre_lon} +units=m"
    streets = streets.to_crs(metres)

    # Remove points that bend a line by less than 2 m (you'd never see them)
    streets = streets.simplify(2)

    # Collect every line as a list of x values and a list of y values
    all_xs, all_ys = [], []
    for street in streets:
        # A street can be one line or several pieces
        pieces = street.geoms if street.geom_type == "MultiLineString" else [street]
        for piece in pieces:
            all_xs.append([round(x) for x, y in piece.coords])
            all_ys.append([round(y) for x, y in piece.coords])

    return pa.table({
        "city": [name] * len(all_xs),
        "xs": all_xs,
        "ys": all_ys,
    }, schema=SCHEMA)


def download_with_retries(name, query):
    """Try a few times, waiting longer after each failure. Returns None if it never works."""
    wait = FIRST_WAIT
    for attempt in range(1, ATTEMPTS + 1):
        try:
            print(f"  attempt {attempt}/{ATTEMPTS}…")
            return download_city(name, query)
        except Exception as error:
            print(f"  failed: {type(error).__name__}")
            if attempt < ATTEMPTS:
                print(f"  waiting {wait} s before trying again")
                time.sleep(wait)
                wait *= 2
    return None


# 1. Download each city that isn't saved yet
CITY_FOLDER.mkdir(exist_ok=True)
missing = []

for name, query in PLACES:
    city_file = CITY_FOLDER / f"{name}.parquet"

    if city_file.exists():
        print(f"✓ {name}: already saved")
        continue

    print(f"↓ {name}: downloading…")
    table = download_with_retries(name, query)

    if table is None:
        print(f"✗ {name}: skipped, run the script again later")
        missing.append(name)
    else:
        pq.write_table(table, city_file, compression="zstd")   # save straight away
        print(f"✓ {name}: {table.num_rows:,} streets saved")

# 2. Combine every saved city into one file for the notebook, in the order of PLACES
saved = [CITY_FOLDER / f"{name}.parquet" for name, _ in PLACES]
saved = [path for path in saved if path.exists()]

if saved:
    combined = pa.concat_tables([pq.read_table(path) for path in saved])
    pq.write_table(combined, OUTPUT, compression="zstd")
    print(f"→ {OUTPUT}: {len(saved)} cities, {combined.num_rows:,} streets")
else:
    print("No cities saved yet: try again later")

if missing:
    print(f"Still missing: {', '.join(missing)}. Run the script again to fetch them.")
