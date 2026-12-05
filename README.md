# credential-crosscheck

Cross-checks New York City clinicians against three free federal files that credentialing teams use: the NPI Registry (NPPES), the CMS Medicare Fee-For-Service Public Provider Enrollment file (PPEF), and the HHS-OIG List of Excluded Individuals and Entities (LEIE). It runs ten simple checks on 50,123 individual providers and writes the counts and the exclusion matches.

It is an independent side project built as a small proxy for the problem [Assured](https://www.withassured.com) works on. It is not affiliated with Assured. It uses public data only: no paid APIs, no logins, no private provider data.

## What Assured does

Assured (New York, NY) builds a provider network management platform. Its site says AI agents run credentialing, payer enrollment, rosters, licensing and ongoing monitoring (licenses, sanctions, exclusions and CAQH changes), with staff handling exceptions. It raised a $19M Series A in July 2026 led by Insight Partners, with First Round Capital and Kindred Ventures. Co-founders are Rahul Shivkumar and Varun Krishnamurthy.

Sources: [withassured.com](https://www.withassured.com), [MedCity News](https://medcitynews.com/2026/07/assured-health-healthcare-credentialing/), [MobiHealthNews](https://www.mobihealthnews.com/news/assured-raises-19m-ai-provider-operations-platform).

## The problem

Before a clinician can see patients for a payer, a group has to verify license, identity, enrollment and sanctions status from several sources. The public sources are separate files with different keys and different update habits. A first pass that lines them up by NPI shows how often they disagree, which is the base rate a verification workflow has to handle. Exclusion screening in particular is a monthly check for any organization that bills federal programs.

## What I built

A Python pipeline in `src/`.

1. **Fetch** (`fetch.py`). NPI Registry API, state NY, 25 specialty descriptions across 7 city names (New York, Brooklyn, Bronx, Staten Island, Flushing, Jamaica, Astoria), individuals only, up to 1,200 per query. This gives 50,123 distinct NPIs. It is a convenience sample, not a census of NYC clinicians. The PPEF file is the April 1, 2026 extract (2,981,799 rows). The LEIE file is the OIG `UPDATED.csv` downloaded on 2026-12-05 (84,224 rows).
2. **Checks** (`checks.py`). Pure functions, one per flag, covered by tests.
3. **Pipeline** (`pipeline.py`). Runs every check per provider and writes counts by flag and specialty, plus the exclusion matches.

### The ten flags

| Flag | Meaning | Level |
|---|---|---|
| `LEIE_NPI_MATCH` | NPI appears on an active (not reinstated) OIG exclusion | HIGH |
| `LEIE_NAME_MATCH_REVIEW` | Last and first name equal a NY exclusion record that has no NPI. Weak, needs a person | REVIEW |
| `NAME_MISMATCH_PPEF` | Medicare enrollment rows carry a different last name than NPPES | REVIEW |
| `SPECIALTY_MISMATCH` | No Medicare provider type fits the NPPES taxonomy under a coarse keyword map in `checks.py` | REVIEW |
| `NO_LICENSE_NUMBER` | No taxonomy on the NPPES record has a license number | REVIEW |
| `NO_NY_LICENSE_LISTED` | NPPES lists no NY license for a provider with a NY address | REVIEW |
| `ENROLLED_STATE_WITHOUT_LISTED_LICENSE` | Medicare enrollment in a state where NPPES lists no license | REVIEW |
| `NPPES_STALE` | NPPES record not updated in more than 5 years (as of 2026-12-05) | INFO |
| `NOT_ENROLLED_IN_NY` | Has Medicare enrollment rows but none in NY | INFO |
| `NO_MEDICARE_ENROLLMENT` | No individual Medicare enrollment row | INFO |

## How to run

```bash
pip install -r requirements.txt
./run.sh                 # tests, fetch (cached in data/), checks
python3 -m pytest -q tests
```

Outputs in `results/`:

| File | What |
|---|---|
| `summary.json` | Provider count, flag counts and rates, exclusion match stats |
| `flags_by_specialty.csv` | Flag counts per primary taxonomy |
| `leie_npi_matches.csv` | Generated locally by `run.sh` and not published, so no individual clinician is singled out. Only the counts are in this README. |

`results/provider_flags.csv` (one row per provider) is rebuilt by the pipeline and not committed.

## Results

Basis for every number: 50,123 NYC individual NPIs from the sample above, checked against the PPEF extract of 2026-04-01 and OIG LEIE downloaded 2026-12-05.

| Flag | Providers | Share |
|---|---|---|
| `NPPES_STALE` | 26,834 | 53.5% |
| `NO_MEDICARE_ENROLLMENT` | 18,699 | 37.3% |
| `NOT_ENROLLED_IN_NY` | 5,490 | 11.0% |
| `NO_NY_LICENSE_LISTED` | 5,333 | 10.6% |
| `ENROLLED_STATE_WITHOUT_LISTED_LICENSE` | 4,750 | 9.5% |
| `NO_LICENSE_NUMBER` | 2,203 | 4.4% |
| `SPECIALTY_MISMATCH` | 1,031 | 2.1% |
| `NAME_MISMATCH_PPEF` | 537 | 1.1% |
| `LEIE_NAME_MATCH_REVIEW` | 104 | 0.2% |
| `LEIE_NPI_MATCH` | 95 | 0.2% |

Highest level per provider: 95 HIGH, 12,197 REVIEW, 27,866 INFO only, 9,965 with no flag.

### The exclusion matches

95 of 50,123 sampled NPIs (about 1 in 530) match an active OIG exclusion by NPI. Looking closer:

- 90 of the 95 also agree on last name and first initial, so they are very likely the same person. The other 5 may be NPI typos in the OIG file and need a human look.
- Only 2 of the 95 still have an individual Medicare enrollment row in PPEF. The other 93 have none, so Medicare enrollment appears to have ended for them.
- Only 10 of the 95 had their NPPES record updated after the exclusion date. NPPES does not appear to react to an exclusion, so a registry lookup alone will not surface it.
- Exclusion types: 46 are 1128(a)(1) program-related convictions, 16 are 1128(b)(4) license revocation or suspension, 13 are 1128(a)(4) felony drug convictions, 13 are 1128(a)(3) felony health care fraud convictions.
- 64 of the 95 list NY as the exclusion address. The rest list NJ, PA, CT, FL and others.

The practical point: a name or NPI match is a monthly screening item, and the NPI Registry will keep showing these providers as active.

### Other base rates

About one in nine sampled providers has Medicare enrollment but not in NY, and about one in ten lists no NY license in NPPES even with a NY address. These are the kind of mismatches a human has to resolve against the state board and the provider's own paperwork. Most are likely benign (for example, a license held and not typed into NPPES).

## Limits

- The sample is a convenience sample of 50,123 NPIs, not all of NYC. Rates are for this sample.
- NPPES is self-reported. A missing license number there says little about the license itself. Primary source verification still needs the state board.
- LEIE exclusion applies to federal health programs, not to a state license. A match is a screening hit to review, not a finding about a person. Name-only matches have no date of birth to confirm identity.
- PPEF covers Medicare Fee-For-Service enrollment only. Medicaid, commercial and CAQH data are not public.
- `SPECIALTY_MISMATCH` uses a coarse keyword map. Rules are in `src/checks.py`.
- Stale NPPES records are common and often harmless.
- LEIE REINDATE handling: a record with a nonzero reinstatement date is treated as no longer excluded.

## How it could plug into Assured

Assured's site lists monitoring of licenses, sanctions and exclusions. These checks are the public-file version of that layer. A few ways the numbers could help:

- Use the match stats as a test set for exclusion screening: 95 known NPI hits and 104 name-only hits to measure precision and recall of a matching step, including how it ranks the 5 NPI hits whose names disagree.
- Use `NOT_ENROLLED_IN_NY` and `ENROLLED_STATE_WITHOUT_LISTED_LICENSE` as cheap pre-checks that suggest which provider packets need a closer license look before payer enrollment.
- Use the NPPES staleness rate as a prior on how often provider data pulled at intake is out of date.

## Data sources and licenses

- NPI Registry API, [npiregistry.cms.hhs.gov](https://npiregistry.cms.hhs.gov/api-page). Public domain US government data.
- CMS Medicare Fee-For-Service Public Provider Enrollment, [data.cms.gov](https://data.cms.gov/provider-characteristics/medicare-provider-supplier-enrollment/medicare-fee-for-service-public-provider-enrollment). Open data from CMS.
- OIG LEIE downloadable database, [oig.hhs.gov/exclusions](https://oig.hhs.gov/exclusions/exclusions_list.asp). Public record.
- Raw downloads and the NPI Registry sample (`data/nppes_nyc_sample.jsonl`, 69 MB) are gitignored, about 400 MB in total.
