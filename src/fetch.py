"""Fetch public data: NPPES sample via the NPI Registry API, CMS PPEF enrollment extract, OIG LEIE."""
import json, os, sys, time, urllib.parse, urllib.request

UA = "research-bot admin@example.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
PPEF_URL = ("https://data.cms.gov/sites/default/files/2026-05/9b0dd033-8c63-4e52-b9b0-0cabdb5db198/"
            "PPEF_Enrollment_Extract_2026.04.01.csv")
LEIE_URL = "https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv"
API = "https://npiregistry.cms.hhs.gov/api/"

SPECIALTIES = ["Internal Medicine", "Family Medicine", "Pediatrics", "Cardiology", "Psychiatry & Neurology",
               "Obstetrics & Gynecology", "Orthopaedic Surgery", "Dermatology", "Anesthesiology", "Emergency Medicine",
               "Radiology", "Neurology", "Ophthalmology", "Surgery", "Urology", "Gastroenterology", "Oncology",
               "Nurse Practitioner", "Physician Assistant", "Physical Therapist", "Podiatrist", "Dentist",
               "Psychologist", "Clinical Social Worker", "Chiropractor"]
CITIES = ["NEW YORK", "BROOKLYN", "BRONX", "STATEN ISLAND", "FLUSHING", "JAMAICA", "ASTORIA"]


def get(url, tries=3):
    """Fetch with curl (python's urllib hits macOS certificate issues on some setups)."""
    import subprocess
    for i in range(tries):
        p = subprocess.run(["curl", "-s", "-f", "-m", "120", "-A", UA, url], capture_output=True)
        if p.returncode == 0 and p.stdout:
            return p.stdout
        time.sleep(2 * (i + 1))
    return None


def download(url, dest):
    if os.path.exists(dest):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = get(url)
    if data is None:
        sys.exit("download failed " + url)
    open(dest, "wb").write(data)


def fetch_nppes(out_path, max_skip=1000, delay=0.25):
    seen = {}
    for spec in SPECIALTIES:
        for city in CITIES:
            skip = 0
            while skip <= max_skip:
                q = dict(version="2.1", state="NY", city=city, taxonomy_description=spec,
                         enumeration_type="NPI-1", limit=200, skip=skip)
                raw = get(API + "?" + urllib.parse.urlencode(q))
                time.sleep(delay)
                if not raw:
                    break
                res = json.loads(raw).get("results", [])
                for r in res:
                    seen[r["number"]] = r
                if len(res) < 200:
                    break
                skip += 200
        print(spec, len(seen), flush=True)
    with open(out_path, "w") as f:
        for r in seen.values():
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    download(PPEF_URL, os.path.join(DATA, "ppef.csv"))
    download(LEIE_URL, os.path.join(DATA, "leie.csv"))
    out = os.path.join(DATA, "nppes_nyc_sample.jsonl")
    if not os.path.exists(out):
        fetch_nppes(out)
