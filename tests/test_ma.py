import pytest
import pandas as pd
from forecasting.ma import moving_average

def test_moving_average_calculation():
    s = pd.Series([10, 20, 30, 40])
    # window = 2 -> last 2 values: 30, 40 -> mean = 35.0
    res = moving_average(s, window=2, h=3)
    assert list(res) == [35.0, 35.0, 35.0]

def test_moving_average_validation():
    s = pd.Series([10, 20, 30])

    with pytest.raises(ValueError):
        moving_average(s, window=0, h=2)

    with pytest.raises(ValueError):
        moving_average(s, window=-1, h=2)

    with pytest.raises(ValueError):
        moving_average(s, window=4, h=2)

    with pytest.raises(ValueError):
        moving_average(s, window=2, h=0)

    with pytest.raises(ValueError):
        moving_average(s, window=2, h=-1)
