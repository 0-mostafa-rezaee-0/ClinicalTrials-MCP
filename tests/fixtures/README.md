# fixtures

[`studies.json`](studies.json) holds 12 **fictional** sample studies in the exact JSON shape of the ClinicalTrials.gov API v2 (`protocolSection` and its modules). They cover asthma, type 2 diabetes, breast cancer, migraine, hypertension and long COVID across several cities and statuses, so every filter and every agent path can be tested.

- They are not real trials. Each title ends in "(Sample)" and each summary says it is a sample record.
- IDs use the `NCT990000xx` range, which ClinicalTrials.gov has not issued.
- [`make_fixtures.py`](make_fixtures.py) writes the file, so the data is easy to read, change and regenerate:

```bash
python tests/fixtures/make_fixtures.py
```
