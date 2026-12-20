# Spec Delta

## ADDED Requirements

### Requirement: Mean Absolute Error Calculation
The system SHALL provide an MAE evaluation function (`mae`) taking true and predicted pandas Series and returning the mean absolute error.

#### Scenario: Calculate MAE for valid series
- **WHEN** `mae` is called with two valid pandas Series of equal length
- **THEN** it returns the float mean absolute error

#### Scenario: Validate inputs for MAE
- **WHEN** `mae` is called with empty Series or series of different lengths
- **THEN** a ValueError is raised

### Requirement: Root Mean Squared Error Calculation
The system SHALL provide an RMSE evaluation function (`rmse`) taking true and predicted pandas Series and returning the root mean squared error.

#### Scenario: Calculate RMSE for valid series
- **WHEN** `rmse` is called with two valid pandas Series of equal length
- **THEN** it returns the float root mean squared error

#### Scenario: Validate inputs for RMSE
- **WHEN** `rmse` is called with empty Series or series of different lengths
- **THEN** a ValueError is raised

### Requirement: Chronological Train-Test Split
The system SHALL provide a chronological train-test split function (`train_test_split`) taking a pandas Series and a test size, splitting them chronologically without data leakage.

#### Scenario: Split series chronologically
- **WHEN** `train_test_split` is called with a pandas Series and a valid test_size
- **THEN** it returns a tuple of (train_series, test_series) where test_series contains the last test_size observations and train_series contains the preceding observations

#### Scenario: Validate inputs for train-test split
- **WHEN** `train_test_split` is called with test_size <= 0 or test_size >= len(series), or empty series
- **THEN** a ValueError is raised
