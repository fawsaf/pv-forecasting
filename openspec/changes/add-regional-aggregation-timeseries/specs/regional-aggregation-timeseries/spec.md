# Spec Delta (Draft)

## Purpose

Provides deterministic regional filtering and monthly time-series preparation for cleaned MaStR solar PV datasets. The change supports ENERVIE-municipality and NRW aggregation on the currently available NRW development dataset and prepares monthly installation-count and installed-capacity metrics for downstream forecasting.

## ADDED Requirements

### Requirement: Filter ENERVIE Municipality Records

The system SHALL filter cleaned MaStR solar PV records to the approved ENERVIE supply-area municipalities using the `Gemeinde` column and an explicit allow-list. The approved municipality names for this change are: Hagen, Lüdenscheid, Altena, Plettenberg, Halver, Kierspe, Schalksmühle, Herscheid, Meinerzhagen, Hemer, Werdohl, Herdecke, and Schwerte.

#### Scenario: ENERVIE municipality records are selected
- **WHEN** the input contains cleaned records whose `Gemeinde` value matches one of the 13 approved ENERVIE municipalities
- **THEN** the system SHALL return only those matching records
- **AND** SHALL preserve the original matching rows and their original column values without mutation

#### Scenario: Municipality matching trims whitespace and ignores case
- **WHEN** a `Gemeinde` value contains surrounding whitespace or different letter casing but is otherwise an exact approved municipality name
- **THEN** the system SHALL treat the record as an ENERVIE match
- **AND** SHALL NOT rewrite the stored `Gemeinde` value

#### Scenario: Non-ENERVIE municipalities are excluded
- **WHEN** the input contains cleaned records from municipalities outside the approved ENERVIE allow-list
- **THEN** the system SHALL exclude those records from the ENERVIE result

#### Scenario: ENERVIE identifier column is missing
- **WHEN** ENERVIE filtering is requested and `Gemeinde` is not present
- **THEN** the system SHALL raise a ValueError naming the missing column
- **AND** SHALL NOT return a partial filtered result

### Requirement: Filter NRW Records

The system SHALL filter cleaned MaStR solar PV records to the NRW development scope using the `Bundesland` column.

#### Scenario: NRW records are selected
- **WHEN** the input contains cleaned records whose `Bundesland` value is `Nordrhein-Westfalen` after trimming surrounding whitespace for comparison
- **THEN** the system SHALL return only those NRW records

#### Scenario: Non-NRW records are excluded
- **WHEN** the input contains records whose `Bundesland` value is not `Nordrhein-Westfalen`
- **THEN** the system SHALL exclude those records from the NRW result

#### Scenario: Bundesland column is missing
- **WHEN** NRW filtering is requested and `Bundesland` is not present
- **THEN** the system SHALL raise a ValueError naming the missing column

### Requirement: Build Monthly Commissioning Time Series

The system SHALL aggregate cleaned solar PV records into a deterministic monthly time series using `Inbetriebnahmedatum der Einheit` as the commissioning date and `Nettonennleistung der Einheit` as installed capacity in kW. Date and capacity validity rules SHALL be the same rules established by the `add-data-import-validation` specification. Registration dates SHALL NOT be used.

#### Scenario: Parsing contract for aggregation
- **WHEN** commissioning dates or capacities are parsed for monthly aggregation
- **THEN** the aggregation module SHALL apply rule-identical local parsing (no private cross-module helper imports and no shared/public parsing helper dependency in this change)
- **AND** parsing SHALL be used only for aggregation calculations
- **AND** original source values SHALL be preserved

#### Scenario: Monthly installation count is aggregated
- **WHEN** cleaned records are aggregated for a supported region
- **THEN** `newly_commissioned_installations` SHALL equal the number of input records whose commissioning date falls in that calendar month

#### Scenario: Monthly installed capacity is aggregated
- **WHEN** cleaned records are aggregated for a supported region
- **THEN** `newly_commissioned_capacity_kw` SHALL equal the sum of `Nettonennleistung der Einheit` values for records commissioned in that calendar month
- **AND** capacity parsing/validity SHALL follow the same rule established by the data-import validation specification and SHALL treat the unit as kW

#### Scenario: Commissioning date defines the month
- **WHEN** a record has a valid commissioning date
- **THEN** the system SHALL assign it to `month_start` equal to the first day of that commissioning month
- **AND** SHALL ignore any registration-date field for time grouping

#### Scenario: Output schema and data types are deterministic
- **WHEN** a monthly time series is produced
- **THEN** the returned DataFrame SHALL contain exactly the columns `region`, `month_start`, `newly_commissioned_installations`, and `newly_commissioned_capacity_kw` in that order
- **AND** `region` SHALL be a string
- **AND** `month_start` SHALL be a datetime representing the first day of the month
- **AND** `newly_commissioned_installations` SHALL be an integer
- **AND** `newly_commissioned_capacity_kw` SHALL be a numeric float
- **AND** rows SHALL be sorted by `region` ascending then `month_start` ascending

#### Scenario: Missing required time-series columns
- **WHEN** monthly aggregation is requested and `Inbetriebnahmedatum der Einheit` or `Nettonennleistung der Einheit` is missing
- **THEN** the system SHALL raise a ValueError naming the missing required column(s)

#### Scenario: Invalid commissioning date or capacity value
- **WHEN** monthly aggregation encounters a commissioning date or capacity value that cannot be parsed using the same validity rules established by the data-import validation specification
- **THEN** the system SHALL raise a ValueError that identifies the affected column and row context
- **AND** SHALL NOT silently drop or coerce the invalid record

### Requirement: Handle Missing Months and Empty Results Deterministically

The system SHALL produce regular monthly time series for forecasting.

#### Scenario: Missing months are filled with zeros
- **WHEN** a supported region has records in non-contiguous months
- **THEN** the output SHALL include every calendar month from the region's minimum `month_start` to maximum `month_start` inclusive
- **AND** months with no commissioned installations SHALL have `newly_commissioned_installations` equal to 0 and `newly_commissioned_capacity_kw` equal to 0.0

#### Scenario: Empty region result
- **WHEN** a supported region filter produces no matching rows
- **THEN** the system SHALL return an empty DataFrame with the exact monthly output columns and specified data types
- **AND** SHALL NOT raise an error solely because the region has no rows

### Requirement: Limit Scope to ENERVIE and NRW for the NRW Development Dataset

The system SHALL support `enervie` and `nrw` aggregation for the current NRW-only development dataset and SHALL keep Germany-wide aggregation out of scope.

#### Scenario: NRW development dataset is processed
- **WHEN** the current available NRW cleaned dataset is used
- **THEN** the system SHALL produce ENERVIE and NRW monthly time series without requiring nationwide data

#### Scenario: Germany aggregation is not part of this change
- **WHEN** this capability is implemented
- **THEN** it SHALL expose only ENERVIE and NRW regional aggregation/time-series behavior
- **AND** SHALL NOT add a Germany aggregation function or special-case Germany handling

#### Scenario: Coverage is not overstated
- **WHEN** NRW or ENERVIE aggregates are produced from the current development dataset
- **THEN** project documentation/tests SHALL treat results as aggregates of available cleaned records
- **AND** SHALL NOT claim complete NRW coverage
