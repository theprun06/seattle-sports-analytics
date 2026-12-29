# Game Day Pricing

How Seattle sports move hotel and housing prices. An Applied Analytics Club project.

**View the slides:** https://theprun06.github.io/seattle-sports-analytics/

Use the arrow keys to change slides and `f` for full screen.

## What we found

- **Hotels:** prices near Lumen Field are typically 19% higher the night before a Seahawks home game and 11% higher on game night.
- **Housing:** no sign of a stadium premium. Since October 2016, home values rose 9% in Pioneer Square and 43% across Seattle. This is correlation, not proof of cause.

## Run the code

```bash
pip3 install matplotlib numpy
python3 fetch_data.py
python3 seattle_sports_lodging.py
```

`fetch_data.py` downloads Zillow and US Census data into `data/`. The second script saves the charts in `charts/`. Zillow updates its data monthly, so results can change slightly.

## Sources

Engine, CoStar/STR, Visit Seattle, Washington Research Council, KIRO 7, Zillow Research, and the US Census Bureau. Links are on the last slide.
