# travel_time_estimator

A fast, offline Python library and command-line tool that estimates how long it takes to travel between two German municipalities (*Gemeinden*) using only public transport.

It is built with **100% pure Python (standard library only)** — **zero third-party dependencies**, **no `pip install` of extra packages**, **no API keys**, and **no internet connection** required. A compact dataset (~1.1 MB) of 10,751 municipalities and 6,605 train stations is built right in. Estimates are rough by design (typically within ±30–50% of real timetables), built for quick comparisons and filtering rather than catching a specific train.

## How to Run

Requires **Python 3.12+**.

```bash
git clone https://github.com/RomanPlusPlus/travel_time_estimator_germany.git
cd travel_time_estimator_germany
```

### From the command line

```bash
python3 -m travel_time_estimator.cli estimate "Berlin" "Munich"
python3 -m travel_time_estimator.cli estimate "Nürnberg" "Erlangen"
python3 -m travel_time_estimator.cli estimate "Neustadt" "Berlin" --origin-state BY --json
```

If you install it with `pip install .`, you can run `travel-time-estimator` directly.

Sample output:

```text
$ python3 -m travel_time_estimator.cli estimate "Berlin" "München"
Berlin (BE) -> München (BY)
Mode: rail
Estimated time: 5h 30m (330.1 min)
Direct distance: 505.2 km
Origin station: Berlin Ostbahnhof [long_distance, 2.0 km]
Destination station: München Hbf [long_distance, 1.1 km]
Breakdown (min): access_in=32.7, wait=15.0, rail=263.5, transfer=0.0, access_out=18.9, direct_bus=0.0
Reason: Selected rail (direct distance 505.2 km exceeds 25.0 km direct-bus threshold).
```

The estimate is from the center of Berlin to the center of Munich, including getting to and from the stations and waiting for the train.

It does not account for the weekday, hour of the day, delays, etc. 
But that's good enough for many purposes.

### From Python

```python
from travel_time_estimator import load_default_estimator

estimator = load_default_estimator()
estimate = estimator.estimate_by_name("Wörnitz", "Berlin")

print(f"{estimate.total_minutes:.0f} min via {estimate.origin_station.name}")
print(estimate.selection_reason)
```

If a name matches several places (like `Neustadt`), you will be asked to pick a state instead of silently getting the wrong town. If you drop an umlaut or make a small typo (like `Nurnberg`), it suggests close matches.

## How It Works

Instead of searching full train and bus timetables, the estimator makes an educated guess in four simple steps:

1. **Locate both places:** Each municipality is placed at its geographic center, using the bundled GeoNames list.
2. **Find the best nearby station:** For each end of the trip, it picks the nearest railway station — unless the trip is longer and a major long-distance station sits just a few kilometers away, in which case it uses the main hub instead of a tiny local S-Bahn stop.
3. **Add up the trip legs:**
   - Getting to and from the station (walking when close, a local bus when farther away)
   - Waiting time at the station (shorter at major hubs, longer at small rural stops)
   - The train ride itself, scaled up from straight-line distance to account for winding tracks, with faster speeds for long-distance rail and extra transfer time when starting or ending at a regional stop
4. **Check for a short bus shortcut:** For short trips under 25 km, it also estimates a direct local bus ride and picks whichever option comes out faster — explaining its choice in the output.

## More Documentation

- [Usage, Data, and Development Guide](docs/usage_and_data.md) — tuning parameters, rebuilding the bundled data, known limitations, tests, and project layout.
- [Design Decisions](docs/design_decisions.md) — a record of why the project is built this way.

## License

The source code is released under the [MIT License](LICENSE). The bundled data files are **not** covered by the MIT License; they keep their original CC BY 4.0 license (see below).

## Data Sources & Attribution

The files in `travel_time_estimator/bundled_data/` are derived from the following open datasets, both licensed under [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/):

- **Municipalities** (`settlements.csv`): from [GeoNames](https://www.geonames.org/), country dump `DE.zip`.
  *Changes made:* kept only German municipalities (feature code `ADM4`), dropped unused columns, shortened official names (for example `München, Landeshauptstadt` → `München`), converted state codes to two-letter abbreviations, and removed alternate names in non-Latin scripts.
- **Railway stations** (`stations.csv`): © Deutsche Bahn AG (DB Station&Service AG, now DB InfraGO AG), *Haltestellendaten*, September 2017 snapshot (`D_Bahnhof_2017_09.csv`). Deutsche Bahn has since retired its original open-data portal, so the file was obtained from the community mirror [ratopi/haltestellendaten](https://github.com/ratopi/haltestellendaten).
  *Changes made:* dropped unused columns, converted decimal commas to points, and added a derived service tier (`long_distance` / `regional` / `local`) based on the original `VERKEHR` field.

The data providers do not endorse this project. The data is provided as is, without warranty of accuracy or completeness.
