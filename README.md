# USAID Files Explorer

A local Streamlit dashboard for browsing published USAID activity records and searching source quotations.

[Launch code](run.py) · [Streamlit app](app.py) · [Analysis view](analysis_view.py) · [Data credit](#data-credit)

## Run the dashboard

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git, then clone this dashboard repository. Run the following command from its folder.

```sh
uv run --locked python run.py
```

Open the local URL printed by Streamlit. Press Control-C to stop the app.

### Data updates and local copies

On each launch, the dashboard checks both upstream repositories for updates. It downloads two activity tables, the quotation database and the files needed to verify their checksums. The first download requires internet access. Later launches reuse a verified snapshot if GitHub is unreachable or if the latest analysis and data revisions do not match. A newly published pair is used automatically once the revisions match. Snapshots are cached under `.usaid-cache/`, and the checkout can be shared without the cached data or the virtual environment.

For an existing local copy of both upstream repositories, set `USAID_ROOT` to their parent folder before launching. This bypasses the updater. Set `USAID_CACHE` to put the update cache in another directory.

## Trace a result to its source

Start with a bar segment in **Test and grade analysis**. Select an activity to read its supporting quotations, then search for a phrase in **Quotation search** to see where else it appears. Use **Activity catalogue** to narrow the results by place or grade.

## Explore

- **Test and grade analysis** compares paid for, done, proposed and discussed activities across the six published tests. Toggle plain fits, click a bar segment, then select an activity to read its supporting quotations. The exact counts and the done-minus-proposed comparison are available as CSV.
- **Activity catalogue** filters by place, grade, test and quotation, shows counts, and links to source passages.
- **Quotation search** finds literal text in the companion database and groups matching passages by grade.
- The catalogue and quotation search both export results to CSV.

## Data credit

The [analysis](https://github.com/kevinnbass/usaid-files-analysis) and [structured data](https://github.com/kevinnbass/usaid-files-data) are by Kevin Bass (@kevinnbass). The upstream tables and catalogue are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This dashboard adds filtering, summaries and exports. Original documents are covered by the terms described in the [data repository’s licence](https://github.com/kevinnbass/usaid-files-data/blob/main/LICENSE.md).
