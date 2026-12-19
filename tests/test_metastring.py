# -*- coding: utf-8 -*-

import pytest
from unittest.mock import MagicMock
from unittest.mock import patch
from dmanage.meta import metastring as ms
from pathlib import Path

@pytest.fixture
def sample_file():
    return "/path/to/file/name_L-10mW_T-100C_exp-1ms_ND-0.tiff"


@pytest.fixture
def sample_files():
    return [
        "/path/to/file/name_L-10mW_T-100C_exp-1ms_ND-0.tiff",
        "/path/to/file/name_L-500mW_T-400C_exp-25ms_ND-0.tiff",
    ]


# --- Unit Tests for _parse ---

def test_parse_single_filename(sample_file):
    result = ms._parse(sample_file)
    expected = {"L": 10.0, "T": 100.0, "exp": 1.0, "ND": 0.0}
    assert result == expected


def test_parse_with_checkvars_filter(sample_file):
    result = ms._parse(sample_file, checkVars=["L", "T"])
    assert result == {"L": 10.0, "T": 100.0}


def test_parse_as_string(sample_file):
    result = ms._parse(sample_file, checkVars=["L", "T"], fmt=str)
    assert result == {"L": "10mW", "T": "100C"}


def test_parse_custom_separators():
    path = "/path/to/file/data|L=50mW#T=200C.tiff"
    result = ms._parse(path, equiv="=", sep=["|", "#"])
    assert result == {"L": 50.0, "T": 200.0}


def test_parse_list_values():
    path = "/path/to/file/name_layers-16,32,64_L-10mW.tiff"
    result = ms._parse(path)
    assert result == {"layers": [16.0, 32.0, 64.0], "L": 10.0}


def test_parse_list_values_as_string():
    path = "/path/to/file/name_tags-alpha,beta,gamma_L-10mW.tiff"
    result = ms._parse(path, fmt={"tags": str})
    assert result == {"tags": ["alpha", "beta", "gamma"], "L": 10.0}


def test_parse_list_values_custom_item_sep():
    path = "/path/to/file/name_layers-16+32_T-100C.tiff"
    result = ms._parse(path, item_sep="+")
    assert result == {"layers": [16.0, 32.0], "T": 100.0}


def test_parse_list_values_disabled_when_item_sep_none():
    path = "/path/to/file/name_layers-16,32_T-100C.tiff"
    result = ms._parse(path, item_sep=None, fmt={"layers": str})
    assert result == {"layers": "16,32", "T": 100.0}


# --- Integration Tests for parse() ---

def test_parse_returns_dataframe_when_pandas_installed(sample_files):
    pd = pytest.importorskip("pandas")

    with patch("dmanage._compat.HAS_PANDAS", True):
        df = ms.parse(sample_files, checkVars=["L", "T"])
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 2
        assert list(df["L"]) == [10.0, 500.0]


def test_parse_fallback_to_list_when_pandas_missing(sample_files):
    """Verifies that parse() returns a list of dicts when HAS_PANDAS is False."""
    with patch("dmanage._compat.HAS_PANDAS", False):
        result = ms.parse(sample_files, checkVars=["L", "T"])
        assert isinstance(result, list)
        assert result == [
            {"L": 10.0, "T": 100.0},
            {"L": 500.0, "T": 400.0},
        ]


def test_parse_list_passed_through_to_worker():
    files = [
        "/path/to/file/a_layers-16+32_T-100C.tiff",
        "/path/to/file/b_layers-64+128_T-200C.tiff",
    ]
    with patch("dmanage._compat.HAS_PANDAS", False):
        result = ms.parse(files, item_sep="+")
        assert result == [
            {"layers": [16.0, 32.0], "T": 100.0},
            {"layers": [64.0, 128.0], "T": 200.0},
        ]


# --- Unit Tests for compose ---

def test_compose_empty():
    assert ms.compose({}) == ""
    assert ms.compose([]) == ""


def test_compose_dict_basic():
    data = {"a": "1", "b": "2"}
    assert ms.compose(data) == "a-1_b-2"


def test_compose_dict_custom_separators():
    data = {"a": "1", "b": "2"}
    assert ms.compose(data, equiv="=", sep="|") == "a=1|b=2"


def test_compose_list():
    data = ["alpha", "beta", "gamma"]
    assert ms.compose(data, sep="/") == "alpha/beta/gamma"


def test_compose_dict_with_list_values():
    data = {"layers": [16, 32, 64], "T": 100}
    assert ms.compose(data) == "layers-16,32,64_T-100"


def test_compose_dict_with_custom_item_sep():
    data = {"layers": [16, 32], "T": 100}
    assert ms.compose(data, item_sep="+") == "layers-16+32_T-100"


def test_compose_dict_skips_empty_sequences():
    data = {"layers": [], "tags": (), "empty_set": set(), "T": 100}
    assert ms.compose(data) == "T-100"


def test_compose_list_with_order():
    data = {"layers": [32, 4, 16]}
    assert ms.compose(data, order=True) == "layers-4,16,32"


def test_compose_dict_with_list_formatting():
    data = {"vals": [1.2345, 2.3456], "T": 100}
    assert ms.compose(data, fmt={"vals": "%.2f"}) == "vals-1.23,2.35_T-100"


def test_compose_dict_formatting():
    data = {"val1": 12.34567, "val2": 100}
    # Formats val1 with %.2f, lets val2 fall through to smartString
    result = ms.compose(data, fmt=["%.2f", None])
    assert "val1-12.35" in result


def test_compose_pandas_dataframe():
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame([{"a": "1", "b": "2"}, {"a": "3", "b": "4"}])
    assert ms.compose(df) == "a-1_b-2"


def test_compose_pandas_series():
    pd = pytest.importorskip("pandas")
    s = pd.Series({"a": "1", "b": "2"})
    assert ms.compose(s) == "a-1_b-2"


def test_compose_duck_typed_dataframe_without_pandas():
    """Verifies class-name inspection works even if pandas is not imported/installed."""
    mock_df = MagicMock()
    type(mock_df).__name__ = "DataFrame"
    type(mock_df).__module__ = "pandas.core.frame"
    mock_df.__len__.return_value = 1
    mock_df.iloc[0].to_dict.return_value = {"a": "1", "b": "2"}

    assert ms.compose(mock_df) == "a-1_b-2"


# --- Round-trip ---

def test_compose_parse_roundtrip_with_lists():
    data = {"layers": [16, 32], "T": 100, "tags": ["a", "b"]}
    s = ms.compose(data, equiv="=", sep="_", item_sep=",")
    parsed = ms._parse(f"/tmp/{s}.tiff", equiv="=", sep=["/", "_"], item_sep=",", fmt={"tags": str})
    assert parsed == {"layers": [16.0, 32.0], "T": 100.0, "tags": ["a", "b"]}


def test_compose_skips_list_exceeding_max_list_len():
    data = {"layers": [1, 2, 3, 4, 5], "T": 100}
    assert ms.compose(data, max_list_len=3) == "T-100"


def test_compose_keeps_list_at_max_list_len():
    data = {"layers": [1, 2, 3], "T": 100}
    assert ms.compose(data, max_list_len=3) == "layers-1,2,3_T-100"


def test_compose_max_list_len_none_allows_any_length():
    data = {"layers": list(range(10)), "T": 100}
    expected = "layers-0,1,2,3,4,5,6,7,8,9_T-100"
    assert ms.compose(data, max_list_len=None) == expected


def test_parse_windows_path_string():
    path = r"C:\data\run_1\name_L-10mW_T-100C_layers-16,32.tiff"
    result = ms._parse(path)
    assert result == {"L": 10.0, "T": 100.0, "layers": [16.0, 32.0]}


def test_parse_pathlib_object(sample_file):
    result = ms._parse(Path(sample_file), checkVars=["L", "T"])
    assert result == {"L": 10.0, "T": 100.0}


def test_parse_single_path_object_in_parse(sample_file):
    with patch("dmanage._compat.HAS_PANDAS", False):
        result = ms.parse(Path(sample_file), checkVars=["L", "T"])
        assert result == [{"L": 10.0, "T": 100.0}]

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--pdb"])