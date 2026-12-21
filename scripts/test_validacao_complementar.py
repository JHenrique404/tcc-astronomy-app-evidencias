"""Amostra complementar do TCC; falhas ficam visiveis, sem xfail.

O repositorio original deve estar no PYTHONPATH. Referencias: Astropy 8.0.3
para FK5/J2000, separacao angular e JD/UTC; contratos documentados para
conversoes; contrato de erro uniforme explicitado pelo estudo para o HTTP.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import ast

import pytest
import requests
from astropy import units as u
from astropy.coordinates import FK5, SkyCoord
from astropy.time import Time
from astropy.utils import iers

from core.coordinates import angular_separation, equatorial_to_galactic
from core.julian_date import (
    datetime_to_julian, gregorian_to_julian, julian_to_gregorian,
)
from services.nasa_api import NASAAPIClient, NASAAPIParseError, NearEarthObject
from utils.conversions import degrees_to_dms, dms_to_degrees

iers.conf.auto_download = False


@pytest.mark.parametrize("ra,dec", [
    (0.0, 0.0), (100.0, 20.0), (266.405, -28.936), (101.287, -16.716),
])
def test_galactic_against_astropy_fk5_j2000(ra, dec):
    actual = equatorial_to_galactic(ra, dec)
    expected = SkyCoord(ra=ra*u.deg, dec=dec*u.deg,
                        frame=FK5(equinox=Time("J2000"))).galactic
    longitude_error = abs((actual.l - expected.l.deg + 180) % 360 - 180)
    assert longitude_error <= 0.001
    assert abs(actual.b - expected.b.deg) <= 0.001


@pytest.mark.parametrize("dt", [
    datetime(1970, 1, 1, tzinfo=timezone.utc),
    datetime(2000, 1, 1, 12, tzinfo=timezone.utc),
    datetime(2024, 3, 20, 6, 30, tzinfo=timezone.utc),
])
def test_julian_utc_against_astropy(dt):
    assert datetime_to_julian(dt) == pytest.approx(
        Time(dt, scale="utc").jd, abs=1e-8, rel=0)


@pytest.mark.parametrize("coordinates", [
    (101.287, -16.716, 95.988, -52.696), (359.0, 0.0, 1.0, 0.0),
])
def test_separation_against_astropy(coordinates):
    ra1, dec1, ra2, dec2 = coordinates
    a = SkyCoord(ra=ra1*u.deg, dec=dec1*u.deg)
    b = SkyCoord(ra=ra2*u.deg, dec=dec2*u.deg)
    assert angular_separation(*coordinates) == pytest.approx(
        a.separation(b).deg, abs=1e-10, rel=0)


def test_timezone_preserves_same_instant():
    local = datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=-3)))
    utc = local.astimezone(timezone.utc)
    assert datetime_to_julian(local) == pytest.approx(
        datetime_to_julian(utc), abs=1e-8, rel=0)


def test_negative_subdegree_dms_round_trip():
    assert dms_to_degrees(*degrees_to_dms(-0.5)) == pytest.approx(-0.5)


def test_proleptic_gregorian_round_trip_before_1582():
    assert julian_to_gregorian(gregorian_to_julian(1500, 1, 1.0)) == (
        1500, 1, 1.0)


APOD = {"date": "2024-01-01", "title": "Fixture TCC",
        "explanation": "Synthetic response", "url": "https://example.org/image",
        "media_type": "image"}


class MemoryAdapter(requests.adapters.BaseAdapter):
    """Exercita Requests sem abrir conexao de rede."""
    def __init__(self, body):
        self.body = body
        self.requests = []

    def send(self, request, **kwargs):
        self.requests.append((request, kwargs))
        response = requests.Response()
        response.status_code = 200
        response.url = request.url
        response.request = request
        response.headers["Content-Type"] = "application/json"
        response._content = self.body
        response.encoding = "utf-8"
        return response

    def close(self):
        pass


class DirectSession:
    def get(self, url, **kwargs):
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(APOD).encode("utf-8")
        return response


def test_session_substitution_without_production_changes():
    direct = NASAAPIClient(api_key="TCC_TEST", session=DirectSession()).get_apod()
    adapter = MemoryAdapter(json.dumps(APOD).encode("utf-8"))
    with requests.Session() as session:
        session.mount("https://", adapter)
        actual = NASAAPIClient(api_key="TCC_TEST", session=session).get_apod()
    assert actual == direct
    assert len(adapter.requests) == 1
    request, kwargs = adapter.requests[0]
    assert request.url == "https://api.nasa.gov/planetary/apod?api_key=TCC_TEST"
    assert kwargs["timeout"] == 10


def test_invalid_json_has_uniform_parse_error_contract():
    adapter = MemoryAdapter(b"not-json")
    with requests.Session() as session:
        session.mount("https://", adapter)
        with pytest.raises(NASAAPIParseError):
            NASAAPIClient(session=session).get_apod()


def test_invalid_neo_number_has_uniform_parse_error_contract():
    payload = {
        "id": "test", "name": "synthetic", "absolute_magnitude_h": "invalid",
        "estimated_diameter": {"kilometers": {
            "estimated_diameter_min": 1, "estimated_diameter_max": 2}},
        "is_potentially_hazardous_asteroid": False,
        "close_approach_data": [{"close_approach_date": "2024-01-01",
            "miss_distance": {"kilometers": "1"},
            "relative_velocity": {"kilometers_per_hour": "1"}}],
    }
    with pytest.raises(NASAAPIParseError):
        NearEarthObject.from_dict(payload)


def test_domain_imports_no_infrastructure_modules():
    root = Path(__import__("core").__file__).parent.parent
    forbidden = {"requests", "services", "socket", "urllib", "http", "subprocess"}
    modules = sorted((root/"core").glob("*.py")) + [root/"utils/conversions.py"]
    for file in modules:
        tree = ast.parse(file.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        assert not names & forbidden, (file.name, names & forbidden)
