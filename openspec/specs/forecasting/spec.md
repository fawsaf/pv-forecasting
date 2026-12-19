# forecasting Specification

## Purpose

Provides simple moving average (SMA) forecasting capabilities for time-series data to serve as a baseline smoothing model in solar PV forecasting.

## Requirements

### Requirement: Simple Moving Average Calculation
The system SHALL provide a simple moving average forecasting function that calculates the mean of the last `window` observations and repeats it for `h` forecast steps.

#### Scenario: Forecast valid series with window
- **WHEN** `moving_average` is called with a pandas Series of values, a valid window size, and forecast horizon h
- **THEN** it returns a pandas Series of length h containing the moving average forecast values

### Requirement: Input Validation and Error Handling
The system SHALL validate parameters and raise a ValueError if the window size or forecast horizon is invalid.

#### Scenario: Window less than or equal to zero
- **WHEN** `moving_average` is called with window <= 0
- **THEN** a ValueError is raised

#### Scenario: Window greater than series length
- **WHEN** `moving_average` is called with window > len(series)
- **THEN** a ValueError is raised

#### Scenario: Forecast horizon less than or equal to zero
- **WHEN** `moving_average` is called with h <= 0
- **THEN** a ValueError is raised
