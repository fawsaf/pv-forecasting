# Solar PV Expansion Forecasting (ENERVIE)

## Regional Aggregation and Monthly Time Series

The supported API in `src/forecasting/solar_aggregation.py` expects an in-memory
**cleaned pandas DataFrame** of MaStR solar PV records conforming to the output
contract of the `add-data-import-validation` pipeline (it does not run the import
pipeline or generate cleaned input) and returns DataFrames only (no CSV/file output,
no input mutation):

- `filter_enervie_records(df, *, municipality_column="Gemeinde")` — selects rows whose
  `Gemeinde` matches one of 13 approved ENERVIE municipalities (trimmed,
  case-insensitive exact match).
- `filter_nrw_records(df, *, state_column="Bundesland")` — selects rows whose
  `Bundesland` equals `Nordrhein-Westfalen` (trimmed, case-insensitive exact match).
- `build_monthly_installation_timeseries(df, *, region, date_column="Inbetriebnahmedatum der Einheit", capacity_column="Nettonennleistung der Einheit")` — builds a
  monthly commissioning series for `region="enervie"` or `region="nrw"` with columns
  `region` (`str`), `month_start` (`datetime64[ns]`, first of month),
  `newly_commissioned_installations` (`int64`), and
  `newly_commissioned_capacity_kw` (`float64`, kW). Grouping uses commissioning date,
  **not** registration date; missing months are zero-filled within each region's own
  observed date range.

For the full input contract, accepted `M/D/YYYY` date and positive kW capacity
formats, invalid-input `ValueError` behaviour, validation-owner coordination note,
and usage example, see
[docs/regional_aggregation_timeseries.md](docs/regional_aggregation_timeseries.md).
The documented example is verified by `tests/test_regional_aggregation_docs.py`.

## Scope Limits

- **Germany-wide aggregation is not implemented yet** (deferred until nationwide data
  is available); `region="germany"` raises `ValueError`.
- The current **~100,000-record dataset is a development subset**, not a representative
  sample and not a complete NRW dataset. All outputs cover available cleaned records
  only.
- The **13 ENERVIE municipalities are an allow-list for this development stage** and
  do not represent all ENERVIE customers or the complete supply area.
