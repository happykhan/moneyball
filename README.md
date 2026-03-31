# moneyball

England Hockey stats scraper and visualiser for the South Central Women's Premier Division 1.

## Setup

```
uv sync
```

## Usage

Scrape fixtures and results from the England Hockey API:

```
EH_API_KEY=<key> uv run python scrape.py --output fixtures.csv
```

Generate season summary visualisations (written to `output/`):

```
uv run python visualise.py
```
