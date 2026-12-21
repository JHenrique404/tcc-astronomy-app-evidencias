"""Grava as nove comparações usando as entradas dos testes do TCC."""
import json
from pathlib import Path
import socket
import sys
from unittest.mock import patch
from xml.etree import ElementTree

from astropy.coordinates import FK5, SkyCoord
from astropy.time import Time
from astropy import units as u
import test_validacao_complementar as tests


def deny(*args, **kwargs):
    raise AssertionError("As comparações devem usar os dados locais.")


def parameters(function):
    marker, = function.pytestmark
    return marker.args[1]


def capture():
    rows = []

    def record(case, identifier, inputs, expected, observed, error, tolerance, unit):
        errors = error if isinstance(error, tuple) else (error,)
        rows.append({"case": case, "pytest_id": identifier, "inputs": inputs,
                     "expected": expected, "observed": observed, "error": error,
                     "tolerance": tolerance, "unit": unit,
                     "passed": all(value <= tolerance for value in errors)})

    for index, (ra, dec) in enumerate(parameters(tests.test_galactic_against_astropy_fk5_j2000), 1):
        actual = tests.equatorial_to_galactic(ra, dec)
        reference = SkyCoord(ra=ra*u.deg, dec=dec*u.deg, frame=FK5(equinox=Time("J2000"))).galactic
        expected = (float(reference.l.deg), float(reference.b.deg))
        observed = (float(actual.l), float(actual.b))
        error = (abs((observed[0] - expected[0] + 180) % 360 - 180), abs(observed[1] - expected[1]))
        record(f"G{index}", f"test_galactic_against_astropy_fk5_j2000[{ra}-{dec}]",
               {"ra_deg": ra, "dec_deg": dec}, expected, observed, error, 0.001, "grau")

    for index, dt in enumerate(parameters(tests.test_julian_utc_against_astropy)):
        expected = float(Time(dt, scale="utc").jd)
        observed = float(tests.datetime_to_julian(dt))
        record(f"JD{index+1}", f"test_julian_utc_against_astropy[dt{index}]",
               {"datetime_utc": dt.isoformat()}, expected, observed, abs(observed-expected), 1e-8, "dia")

    for index, coordinates in enumerate(parameters(tests.test_separation_against_astropy)):
        ra1, dec1, ra2, dec2 = coordinates
        a, b = SkyCoord(ra=ra1*u.deg, dec=dec1*u.deg), SkyCoord(ra=ra2*u.deg, dec=dec2*u.deg)
        expected = float(a.separation(b).deg)
        observed = float(tests.angular_separation(*coordinates))
        record(f"S{index+1}", f"test_separation_against_astropy[coordinates{index}]",
               {"ra1_deg": ra1, "dec1_deg": dec1, "ra2_deg": ra2, "dec2_deg": dec2},
               expected, observed, abs(observed-expected), 1e-10, "grau")
    return rows


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    with patch.object(socket.socket, "connect", deny), patch.object(socket.socket, "connect_ex", deny):
        comparisons = capture()
    junit = ElementTree.parse(destination / "complementar-junit.xml")
    passed = {t.get("name") for t in junit.iter("testcase")
              if all(c.tag not in {"failure", "error", "skipped"} for c in t)}
    if len(comparisons) != 9 or any(not row["passed"] or row["pytest_id"] not in passed for row in comparisons):
        raise ValueError("Os oráculos da captura divergiram da execução complementar.")
    (destination / "comparacoes-astropy.json").write_text(
        json.dumps(comparisons, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
