import pytest
import pandas as pd
from forecasting.metrics import mae, rmse, train_test_split

def test_mae_calculation():
    y_true = pd.Series([1.0, 2.0, 3.0])
    y_pred = pd.Series([1.5, 2.0, 2.5])
    # Absolute errors: [0.5, 0.0, 0.5] -> mean = 0.3333333333333333
    assert pytest.approx(mae(y_true, y_pred)) == 0.3333333333333333

def test_mae_mismatched_indices():
    y_true = pd.Series([1.0, 2.0, 3.0], index=[10, 20, 30])
    y_pred = pd.Series([1.5, 2.0, 2.5], index=[0, 1, 2])
    assert pytest.approx(mae(y_true, y_pred)) == 0.3333333333333333

def test_mae_validation():
    s1 = pd.Series([1.0, 2.0])
    s2 = pd.Series([1.0])
    s_empty = pd.Series([], dtype=float)

    with pytest.raises(ValueError):
        mae(s_empty, s1)
    with pytest.raises(ValueError):
        mae(s1, s_empty)
    with pytest.raises(ValueError):
        mae(s1, s2)

def test_rmse_calculation():
    y_true = pd.Series([1.0, 2.0, 3.0])
    y_pred = pd.Series([1.0, 2.0, 5.0])
    # Squared errors: [0.0, 0.0, 4.0] -> mean = 1.3333333333333333 -> sqrt = 1.1547005383792515
    assert pytest.approx(rmse(y_true, y_pred)) == 1.1547005383792515

def test_rmse_mismatched_indices():
    y_true = pd.Series([1.0, 2.0, 3.0], index=[10, 20, 30])
    y_pred = pd.Series([1.0, 2.0, 5.0], index=[0, 1, 2])
    assert pytest.approx(rmse(y_true, y_pred)) == 1.1547005383792515

def test_rmse_validation():
    s1 = pd.Series([1.0, 2.0])
    s2 = pd.Series([1.0])
    s_empty = pd.Series([], dtype=float)

    with pytest.raises(ValueError):
        rmse(s_empty, s1)
    with pytest.raises(ValueError):
        rmse(s1, s_empty)
    with pytest.raises(ValueError):
        rmse(s1, s2)

def test_train_test_split():
    s = pd.Series([10, 20, 30, 40, 50])
    train, test = train_test_split(s, test_size=2)
    assert list(train) == [10, 20, 30]
    assert list(test) == [40, 50]

def test_train_test_split_validation():
    s = pd.Series([10, 20, 30])
    s_empty = pd.Series([], dtype=float)

    with pytest.raises(ValueError):
        train_test_split(s_empty, test_size=1)
    with pytest.raises(ValueError):
        train_test_split(s, test_size=0)
    with pytest.raises(ValueError):
        train_test_split(s, test_size=-1)
    with pytest.raises(ValueError):
        train_test_split(s, test_size=3)
    with pytest.raises(ValueError):
        train_test_split(s, test_size=4)
