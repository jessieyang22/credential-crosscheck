"""Credential cross-checks for one provider across NPPES, CMS PPEF enrollment and OIG LEIE.

Pure functions. No network. Each check returns a flag name or None.
"""
import re
from datetime import date

AS_OF = date(2026, 12, 5)
STALE_YEARS = 5

# NPPES primary taxonomy description -> words that should appear in a PPEF provider type description.
SPECIALTY_MAP = {
    "internal medicine": ["INTERNAL MEDICINE", "HOSPITALIST", "CARDIO", "GASTRO", "ENDOCRIN", "HEMATOLOGY", "ONCOLOGY",
                          "NEPHROLOGY", "PULMON", "RHEUMAT", "INFECTIOUS", "GERIATRIC", "ALLERGY", "CRITICAL CARE"],
    "family medicine": ["FAMILY", "GENERAL PRACTICE", "GERIATRIC", "PREVENTIVE", "SPORTS"],
    "pediatrics": ["PEDIATRIC"],
    "cardiology": ["CARDIO", "INTERNAL MEDICINE"],
    "psychiatry": ["PSYCHIATRY", "GERIATRIC PSYCH", "NEUROPSYCH", "NEUROLOGY"],
    "neurology": ["NEUROLOGY", "PSYCHIATRY"],
    "obstetrics": ["OBSTETRICS", "GYNECOLOG"],
    "orthopedic": ["ORTHOPEDIC", "HAND SURGERY", "SURGERY"],
    "dermatology": ["DERMATOLOGY", "MOHS"],
    "anesthesiology": ["ANESTHESIOLOGY", "PAIN"],
    "emergency": ["EMERGENCY"],
    "radiology": ["RADIOLOGY", "NUCLEAR", "INTERVENTIONAL"],
    "ophthalmology": ["OPHTHALMOLOGY", "OPTOMETRY"],
    "surgery": ["SURGERY", "SURGICAL"],
    "urology": ["UROLOGY"],
    "gastroenterology": ["GASTRO"],
    "oncology": ["ONCOLOGY", "HEMATOLOGY"],
    "nurse practitioner": ["NURSE PRACTITIONER"],
    "physician assistant": ["PHYSICIAN ASSISTANT"],
    "physical therapist": ["PHYSICAL THERAPIST"],
    "podiatr": ["PODIATR"],
    "psychologist": ["PSYCHOLOG"],
    "social worker": ["SOCIAL WORKER"],
    "chiropract": ["CHIROPRACT"],
    "dentist": ["ORAL SURGERY", "DENTIST"],
}


def norm(s):
    return re.sub(r"[^A-Z ]", "", (s or "").upper()).strip()


def parse_date(s):
    try:
        y, m, d = (int(x) for x in s.split("-"))
        return date(y, m, d)
    except Exception:
        return None


def primary_taxonomy(rec):
    taxes = rec.get("taxonomies", [])
    for t in taxes:
        if t.get("primary"):
            return t
    return taxes[0] if taxes else {}


def check_stale(rec, as_of=AS_OF, years=STALE_YEARS):
    d = parse_date(rec.get("basic", {}).get("last_updated", ""))
    if d and (as_of - d).days > years * 365.25:
        return "NPPES_STALE"
    return None


def check_license_listed(rec, practice_state="NY"):
    """No license number on any taxonomy, or no taxonomy with a license in the practice state."""
    taxes = rec.get("taxonomies", [])
    if not taxes or all(not (t.get("license") or "").strip() for t in taxes):
        return "NO_LICENSE_NUMBER"
    if not any(t.get("state") == practice_state and (t.get("license") or "").strip() for t in taxes):
        return "NO_NY_LICENSE_LISTED"
    return None


def check_leie(rec, leie_by_npi, leie_by_name):
    npi = rec["number"]
    if npi in leie_by_npi:
        return "LEIE_NPI_MATCH"
    b = rec.get("basic", {})
    key = (norm(b.get("last_name")), norm(b.get("first_name")))
    if key in leie_by_name:
        return "LEIE_NAME_MATCH_REVIEW"
    return None


def enrollment_flags(rec, ppef_rows, practice_state="NY"):
    """ppef_rows: list of dicts with STATE_CD, PROVIDER_TYPE_DESC, FIRST_NAME, LAST_NAME."""
    if not ppef_rows:
        return ["NO_MEDICARE_ENROLLMENT"]
    flags = []
    states = {r["STATE_CD"] for r in ppef_rows}
    if practice_state not in states:
        flags.append("NOT_ENROLLED_IN_NY")
    lic_states = {t.get("state") for t in rec.get("taxonomies", []) if (t.get("license") or "").strip()}
    extra = states - lic_states
    if extra and lic_states:
        flags.append("ENROLLED_STATE_WITHOUT_LISTED_LICENSE")
    b = rec.get("basic", {})
    last = norm(b.get("last_name"))
    if last and all(norm(r["LAST_NAME"]) != last for r in ppef_rows):
        flags.append("NAME_MISMATCH_PPEF")
    desc = (primary_taxonomy(rec).get("desc") or "").lower()
    words = [w for k, v in SPECIALTY_MAP.items() if k in desc for w in v]
    if words:
        types = " | ".join(r["PROVIDER_TYPE_DESC"].upper() for r in ppef_rows)
        if not any(w in types for w in words):
            flags.append("SPECIALTY_MISMATCH")
    return flags


def run_all(rec, ppef_rows, leie_by_npi, leie_by_name):
    flags = []
    for f in (check_stale(rec), check_license_listed(rec), check_leie(rec, leie_by_npi, leie_by_name)):
        if f:
            flags.append(f)
    flags += enrollment_flags(rec, ppef_rows)
    return flags


SEVERITY = {
    "LEIE_NPI_MATCH": "HIGH",
    "LEIE_NAME_MATCH_REVIEW": "REVIEW",
    "NAME_MISMATCH_PPEF": "REVIEW",
    "SPECIALTY_MISMATCH": "REVIEW",
    "NO_LICENSE_NUMBER": "REVIEW",
    "NO_NY_LICENSE_LISTED": "REVIEW",
    "ENROLLED_STATE_WITHOUT_LISTED_LICENSE": "REVIEW",
    "NPPES_STALE": "INFO",
    "NOT_ENROLLED_IN_NY": "INFO",
    "NO_MEDICARE_ENROLLMENT": "INFO",
}
