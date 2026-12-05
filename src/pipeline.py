"""Run the cross-checks over the NYC NPPES sample. Writes results/*.csv and results/summary.json."""
import csv, json, os, collections
from checks import run_all, SEVERITY, norm, primary_taxonomy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
R = os.path.join(ROOT, "results")


def load_nppes(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def load_ppef(path, wanted):
    rows = collections.defaultdict(list)
    with open(path, newline="", encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["NPI"] in wanted and r["ENRLMT_ID"].startswith("I"):
                rows[r["NPI"]].append(r)
    return rows


def load_leie(path):
    """Active (not reinstated) exclusions. Returns (npi -> row, set of (last, first) for NY individuals without an NPI)."""
    by_npi, by_name = {}, set()
    with open(path, newline="", encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["REINDATE"] not in ("0", "", "00000000"):
                continue
            if r["NPI"] not in ("0", ""):
                by_npi[r["NPI"]] = r
            elif r["LASTNAME"] and r["STATE"] == "NY":
                by_name.add((norm(r["LASTNAME"]), norm(r["FIRSTNAME"])))
    return by_npi, by_name


def main():
    recs = [r for r in load_nppes(os.path.join(D, "nppes_nyc_sample.jsonl")) if r.get("enumeration_type") == "NPI-1"]
    wanted = {r["number"] for r in recs}
    ppef = load_ppef(os.path.join(D, "ppef.csv"), wanted)
    by_npi, by_name = load_leie(os.path.join(D, "leie.csv"))
    os.makedirs(R, exist_ok=True)
    counts = collections.Counter()
    by_spec = collections.defaultdict(collections.Counter)
    n_spec = collections.Counter()
    out = []
    for r in recs:
        flags = run_all(r, ppef.get(r["number"], []), by_npi, by_name)
        spec = primary_taxonomy(r).get("desc", "")
        n_spec[spec] += 1
        for f in flags:
            counts[f] += 1
            by_spec[spec][f] += 1
        worst = "NONE"
        for lvl in ("HIGH", "REVIEW", "INFO"):
            if any(SEVERITY[f] == lvl for f in flags):
                worst = lvl
                break
        out.append({"npi": r["number"], "primary_taxonomy": spec,
                    "nppes_last_updated": r["basic"].get("last_updated", ""),
                    "medicare_enrollment_states": ";".join(sorted({x["STATE_CD"] for x in ppef.get(r["number"], [])})),
                    "worst_severity": worst, "flags": ";".join(flags),
                    "nppes_url": "https://npiregistry.cms.hhs.gov/provider-view/" + r["number"]})
    with open(os.path.join(R, "provider_flags.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    matches = []
    for r in recs:
        e = by_npi.get(r["number"])
        if not e:
            continue
        b = r["basic"]
        same = (norm(e["LASTNAME"]) == norm(b.get("last_name"))) and (norm(e["FIRSTNAME"])[:1] == norm(b.get("first_name"))[:1])
        matches.append({"npi": r["number"], "exclusion_type": e["EXCLTYPE"], "exclusion_date": e["EXCLDATE"],
                        "leie_specialty": e["SPECIALTY"], "leie_state": e["STATE"],
                        "name_agrees_with_nppes": same,
                        "nppes_last_updated": b.get("last_updated", ""),
                        "nppes_updated_after_exclusion": b.get("last_updated", "").replace("-", "") > e["EXCLDATE"],
                        "has_medicare_enrollment_row": bool(ppef.get(r["number"])),
                        "nppes_url": "https://npiregistry.cms.hhs.gov/provider-view/" + r["number"]})
    with open(os.path.join(R, "leie_npi_matches.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(matches[0]))
        w.writeheader()
        w.writerows(matches)
    n = len(recs)
    sev = collections.Counter(o["worst_severity"] for o in out)
    summary = {"providers": n, "leie_active_npi_records": len(by_npi), "leie_ny_name_keys": len(by_name),
               "leie_matches_name_agree": sum(m["name_agrees_with_nppes"] for m in matches),
               "leie_matches_with_medicare_row": sum(m["has_medicare_enrollment_row"] for m in matches),
               "leie_matches_nppes_updated_after_exclusion": sum(m["nppes_updated_after_exclusion"] for m in matches),
               "flag_counts": dict(counts), "flag_rates_pct": {k: round(100 * v / n, 1) for k, v in counts.items()},
               "worst_severity": dict(sev)}
    json.dump(summary, open(os.path.join(R, "summary.json"), "w"), indent=2)
    with open(os.path.join(R, "flags_by_specialty.csv"), "w", newline="") as f:
        w = csv.writer(f)
        flags = sorted(SEVERITY)
        w.writerow(["primary_taxonomy", "providers"] + flags)
        for s, c in n_spec.most_common():
            w.writerow([s, c] + [by_spec[s][k] for k in flags])
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
