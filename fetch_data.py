"""
Step 1 of 2: download public data and save clean CSVs in ./data/

Run:   python3 fetch_data.py      (then: python3 seattle_sports_lodging.py)

Downloads (only the Washington-state rows are kept, so files stay small):
  - Zillow Home Value Index (ZHVI), by ZIP and by city, monthly 2000-today
  - Zillow Observed Rent Index (ZORI), by ZIP and by city, monthly 2015-today
  - US Census 2023 ZCTA Gazetteer (ZIP code center points, for distances)
Raw downloads are cached in ./data/raw/ - delete that folder to re-download.

Outputs:
  data/seattle_home_values_monthly.csv   date, region, value   (region = ZIP or "Seattle")
  data/seattle_rents_monthly.csv         date, region, value
  data/seattle_zip_locations.csv         zip, lat, lon, miles_to_lumen_field, miles_to_climate_pledge
"""

import csv
import io
import math
import os
import urllib.request
import zipfile

RAW = os.path.join("data", "raw")
OUT = "data"
os.makedirs(RAW, exist_ok=True)

Z = "https://files.zillowstatic.com/research/public_csvs"
ZILLOW = {
    "zillow_zhvi_zip_WA.csv":  f"{Z}/zhvi/Zip_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "zillow_zori_zip_WA.csv":  f"{Z}/zori/Zip_zori_uc_sfrcondomfr_sm_month.csv",
    "zillow_zhvi_city_WA.csv": f"{Z}/zhvi/City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "zillow_zori_city_WA.csv": f"{Z}/zori/City_zori_uc_sfrcondomfr_sm_month.csv",
}
CENSUS_URL = ("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
              "2023_Gazetteer/2023_Gaz_zcta_national.zip")

LUMEN_FIELD = (47.5952, -122.3316)      # Seahawks, Sounders (T-Mobile Park is ~0.3 mi south)
CLIMATE_PLEDGE = (47.6221, -122.3540)   # Kraken, Storm


def download_wa_rows(name, url):
    """Stream a big Zillow CSV and keep the header + Washington rows."""
    path = os.path.join(RAW, name)
    if os.path.exists(path):
        print(f"  cached  {name}")
        return path
    print(f"  downloading {url.rsplit('/', 1)[-1]} ...")
    with urllib.request.urlopen(url) as resp, open(path, "w", newline="") as out:
        lines = io.TextIOWrapper(resp, encoding="utf-8")
        out.write(next(lines))
        for line in lines:
            if ",WA," in line:
                out.write(line)
    return path


def download_census():
    path = os.path.join(RAW, "census_zcta_981xx.tsv")
    if os.path.exists(path):
        print("  cached  census_zcta_981xx.tsv")
        return path
    print("  downloading Census ZCTA gazetteer ...")
    data = urllib.request.urlopen(CENSUS_URL).read()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        txt = zf.read(zf.namelist()[0]).decode("utf-8").splitlines()
    with open(path, "w") as out:
        out.write(txt[0] + "\n")
        out.writelines(l + "\n" for l in txt[1:] if l.startswith("981"))
    return path


def miles(a, b):
    """Great-circle distance in miles."""
    (lat1, lon1), (lat2, lon2) = [(math.radians(x), math.radians(y)) for x, y in (a, b)]
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def tidy(zip_path, city_path, out_name):
    """Wide Zillow table -> long table (date, region, value) for Seattle only."""
    rows_out = []
    seattle_zips = set()
    for path, is_city in ((zip_path, False), (city_path, True)):
        with open(path, newline="") as f:
            reader = csv.reader(f)
            header = next(reader)
            dates = header[9:]
            for row in reader:
                if is_city and not (row[2] == "Seattle" and row[5] == "WA"):
                    continue
                if not is_city and row[6] != "Seattle":
                    continue
                region = "Seattle" if is_city else row[2]
                if not is_city:
                    seattle_zips.add(region)
                for d, v in zip(dates, row[9:]):
                    if v:
                        rows_out.append((d, region, round(float(v), 2)))
    with open(os.path.join(OUT, out_name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "region", "value"])
        w.writerows(sorted(rows_out))
    print(f"  wrote   data/{out_name}  ({len(rows_out):,} rows, {len(seattle_zips)} ZIPs + city)")
    return seattle_zips


def main():
    print("Downloading ...")
    p = {name: download_wa_rows(name, url) for name, url in ZILLOW.items()}
    gaz = download_census()

    print("Cleaning ...")
    zips = tidy(p["zillow_zhvi_zip_WA.csv"], p["zillow_zhvi_city_WA.csv"],
                "seattle_home_values_monthly.csv")
    zips |= tidy(p["zillow_zori_zip_WA.csv"], p["zillow_zori_city_WA.csv"],
                 "seattle_rents_monthly.csv")

    with open(gaz) as f, open(os.path.join(OUT, "seattle_zip_locations.csv"), "w", newline="") as out:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        w = csv.writer(out)
        w.writerow(["zip", "lat", "lon", "miles_to_lumen_field", "miles_to_climate_pledge"])
        n = 0
        for row in reader:
            z = row[0].strip()
            if z in zips:
                lat, lon = float(row[5]), float(row[6])
                w.writerow([z, lat, lon, round(miles((lat, lon), LUMEN_FIELD), 2),
                            round(miles((lat, lon), CLIMATE_PLEDGE), 2)])
                n += 1
    print(f"  wrote   data/seattle_zip_locations.csv  ({n} ZIPs)")
    print("Done.")


if __name__ == "__main__":
    main()
