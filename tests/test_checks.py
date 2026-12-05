import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from checks import *


def rec(npi="1", last="SMITH", first="ANN", updated="2025-01-01", taxes=None):
    taxes = taxes if taxes is not None else [{"desc": "Internal Medicine", "primary": True, "state": "NY", "license": "123"}]
    return {"number": npi, "basic": {"last_name": last, "first_name": first, "last_updated": updated}, "taxonomies": taxes}


def row(state="NY", desc="PRACTITIONER - INTERNAL MEDICINE", last="SMITH"):
    return {"STATE_CD": state, "PROVIDER_TYPE_DESC": desc, "FIRST_NAME": "ANN", "LAST_NAME": last}


def test_stale():
    assert check_stale(rec(updated="2015-03-01")) == "NPPES_STALE"
    assert check_stale(rec(updated="2025-03-01")) is None
    assert check_stale(rec(updated="")) is None


def test_license():
    assert check_license_listed(rec(taxes=[{"desc": "x", "primary": True, "state": "NY", "license": ""}])) == "NO_LICENSE_NUMBER"
    assert check_license_listed(rec(taxes=[{"desc": "x", "primary": True, "state": "NJ", "license": "9"}])) == "NO_NY_LICENSE_LISTED"
    assert check_license_listed(rec()) is None


def test_leie():
    assert check_leie(rec(npi="5"), {"5"}, set()) == "LEIE_NPI_MATCH"
    assert check_leie(rec(), set(), {("SMITH", "ANN")}) == "LEIE_NAME_MATCH_REVIEW"
    assert check_leie(rec(), set(), set()) is None


def test_enrollment():
    assert enrollment_flags(rec(), []) == ["NO_MEDICARE_ENROLLMENT"]
    assert enrollment_flags(rec(), [row()]) == []
    assert "NOT_ENROLLED_IN_NY" in enrollment_flags(rec(), [row(state="NJ")])
    assert "ENROLLED_STATE_WITHOUT_LISTED_LICENSE" in enrollment_flags(rec(), [row(), row(state="FL")])
    assert "NAME_MISMATCH_PPEF" in enrollment_flags(rec(), [row(last="JONES")])
    assert "SPECIALTY_MISMATCH" in enrollment_flags(rec(), [row(desc="PRACTITIONER - DERMATOLOGY")])


def test_run_all_clean():
    assert run_all(rec(), [row()], set(), set()) == []


def test_specialty_union():
    r = rec(taxes=[{"desc": "Nurse Practitioner, Pediatrics", "primary": True, "state": "NY", "license": "1"}])
    assert "SPECIALTY_MISMATCH" not in enrollment_flags(r, [row(desc="NURSE PRACTITIONER")])
    r = rec(taxes=[{"desc": "Psychiatry & Neurology, Neurology", "primary": True, "state": "NY", "license": "1"}])
    assert "SPECIALTY_MISMATCH" not in enrollment_flags(r, [row(desc="PRACTITIONER - NEUROLOGY")])
