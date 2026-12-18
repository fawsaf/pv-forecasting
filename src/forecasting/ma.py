import pandas as pd

def moving_average(s: pd.Series, window: int, h: int) -> pd.Series:
    """Calculate simple moving average of the last `window` points and forecast h steps."""
    if window <= 0:
        raise ValueError("window must be greater than 0")
    if window > len(s):
        raise ValueError("window cannot exceed series length")
    if h <= 0:
        raise ValueError("forecast horizon h must be greater than 0")

    val = s.iloc[-window:].mean()
    return pd.Series([val] * h)
