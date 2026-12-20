import pandas as pd

def mae(y_true: pd.Series, y_pred: pd.Series) -> float:
    """Calculate Mean Absolute Error (MAE)."""
    if len(y_true) == 0 or len(y_pred) == 0:
        raise ValueError("y_true and y_pred cannot be empty")
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    diff = y_true.to_numpy() - y_pred.to_numpy()
    return float(pd.Series(diff).abs().mean())

def rmse(y_true: pd.Series, y_pred: pd.Series) -> float:
    """Calculate Root Mean Squared Error (RMSE)."""
    if len(y_true) == 0 or len(y_pred) == 0:
        raise ValueError("y_true and y_pred cannot be empty")
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    diff = y_true.to_numpy() - y_pred.to_numpy()
    return float((pd.Series(diff) ** 2).mean() ** 0.5)

def train_test_split(series: pd.Series, test_size: int) -> tuple[pd.Series, pd.Series]:
    """Chronologically split a pandas Series into train and test sets."""
    if len(series) == 0:
        raise ValueError("series cannot be empty")
    if test_size <= 0:
        raise ValueError("test_size must be greater than 0")
    if test_size >= len(series):
        raise ValueError("test_size must be less than series length")
    
    split_idx = len(series) - test_size
    train = series.iloc[:split_idx]
    test = series.iloc[split_idx:]
    return train, test
