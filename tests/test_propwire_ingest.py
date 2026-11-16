import os
import pytest
import httpx
from unittest.mock import patch, MagicMock

from src.integrations.propwire_ingest import PropWireIngest


@pytest.fixture
def mock_csv_dir(tmp_path):
    d = tmp_path / "data" / "propwire_fallback"
    d.mkdir(parents=True)
    sample = d / "sample.csv"
    sample.write_text(
        "address,city,state,zip,county,price,arv,type\n"
        "123 Mock St,Atlanta,GA,30303,Fulton,100000,200000,SFR\n",
        encoding="utf-8",
    )
    return d


def test_fetch_properties_success():
    with patch.dict(os.environ, {"PROPWIRE_API_KEY": "test_key"}):
        ingest = PropWireIngest()
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "data": [
                {
                    "id": "1",
                    "address": "123 API St",
                    "city": "Atlanta",
                    "state": "GA",
                    "zip": "30301",
                    "county": "Fulton",
                    "price": 120000,
                    "arv": 220000,
                    "type": "SFR",
                }
            ]
        }

        with patch("httpx.Client.get", return_value=mock_response):
            results = ingest.fetch_properties()
            assert len(results) == 1
            assert results[0].address == "123 API St"
            assert results[0].price == 120000.0
            assert results[0].data_source == "PropWire"


def test_fetch_properties_fallback_no_api_key(mock_csv_dir):
    with patch.dict(os.environ, clear=True):
        ingest = PropWireIngest()

        with patch("src.integrations.propwire_ingest.Path", return_value=mock_csv_dir):
            results = ingest.fetch_properties()
            assert len(results) == 1
            assert results[0].address == "123 Mock St"
            assert results[0].price == 100000.0


def test_fetch_properties_fallback_http_error(mock_csv_dir):
    with patch.dict(os.environ, {"PROPWIRE_API_KEY": "test_key"}):
        ingest = PropWireIngest()

        err = httpx.HTTPStatusError("500", request=MagicMock(), response=MagicMock())
        with patch("httpx.Client.get", side_effect=err):
            with patch.object(ingest, "parse_csv_fallback") as mock_parse:
                mock_parse.return_value = []
                _ = ingest.fetch_properties()
                mock_parse.assert_called_once()


def test_fetch_properties_fallback_timeout(mock_csv_dir):
    with patch.dict(os.environ, {"PROPWIRE_API_KEY": "test_key"}):
        ingest = PropWireIngest()

        with patch("httpx.Client.get", side_effect=httpx.ConnectTimeout("timeout")):
            with patch.object(ingest, "parse_csv_fallback") as mock_parse:
                mock_parse.return_value = []
                _ = ingest.fetch_properties()
                mock_parse.assert_called_once()


def test_parse_csv_fallback_with_data(mock_csv_dir):
    ingest = PropWireIngest()
    results = ingest.parse_csv_fallback(fallback_dir=mock_csv_dir)
    assert len(results) == 1
    assert results[0].address == "123 Mock St"
    assert results[0].data_source == "PropWire"
