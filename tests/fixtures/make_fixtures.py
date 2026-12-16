"""Writes studies.json: fictional sample records in the exact JSON shape of the ClinicalTrials.gov API v2.

They are NOT real trials. IDs use the NCT990000xx range, which ClinicalTrials.gov has not issued,
so a sample record can never be mistaken for a real study. Run: python tests/fixtures/make_fixtures.py
"""

import json
from pathlib import Path

LOC = {
    "toledo": {"city": "Toledo", "state": "Ohio", "country": "United States"},
    "cleveland": {"city": "Cleveland", "state": "Ohio", "country": "United States"},
    "columbus": {"city": "Columbus", "state": "Ohio", "country": "United States"},
    "boston": {"city": "Boston", "state": "Massachusetts", "country": "United States"},
    "houston": {"city": "Houston", "state": "Texas", "country": "United States"},
    "toronto": {"city": "Toronto", "state": "Ontario", "country": "Canada"},
    "london": {"city": "London", "country": "United Kingdom"},
    "berlin": {"city": "Berlin", "country": "Germany"},
}

ROWS = [
    # id, title, conditions, status, phases, sponsor, enrollment, start, locations, intervention, outcome, ages
    (1, "Inhaled Budesonide-Formoterol as Needed in Mild Asthma (Sample)", ["Asthma"], "RECRUITING", ["PHASE3"],
     "Sample Lakes Medical Center", 420, "2026-03", ["toledo", "cleveland"], ("DRUG", "Budesonide-formoterol inhaler"),
     "Severe asthma attacks per year", ("18 Years", "65 Years")),
    (2, "School-Based Asthma Coaching for Children (Sample)", ["Asthma", "Pediatric Asthma"], "RECRUITING", ["NA"],
     "Sample Children's Hospital", 300, "2026-01", ["columbus"], ("BEHAVIORAL", "Asthma self-management coaching"),
     "Missed school days", ("6 Years", "12 Years")),
    (3, "Biologic Add-On Therapy in Severe Eosinophilic Asthma (Sample)", ["Severe Asthma"], "ACTIVE_NOT_RECRUITING",
     ["PHASE2"], "Sample Respiratory Institute", 150, "2025-06", ["boston", "toronto"], ("BIOLOGICAL", "Anti-IL-5 antibody"),
     "Change in FEV1 at week 24", ("18 Years", None)),
    (4, "Air Purifiers and Asthma Control at Home (Sample)", ["Asthma"], "COMPLETED", ["NA"],
     "Sample Public Health Lab", 210, "2023-09", ["houston"], ("DEVICE", "HEPA air purifier"),
     "Asthma Control Test score", ("12 Years", None)),
    (5, "Once-Weekly GLP-1 Agonist Versus Daily Basal Insulin in Type 2 Diabetes (Sample)", ["Type 2 Diabetes"],
     "RECRUITING", ["PHASE3"], "Sample Metabolic Research Group", 640, "2026-02", ["toledo", "houston", "berlin"],
     ("DRUG", "GLP-1 receptor agonist"), "Change in HbA1c at week 26", ("18 Years", "75 Years")),
    (6, "Text-Message Coaching for Glucose Control in Type 2 Diabetes (Sample)", ["Type 2 Diabetes"],
     "NOT_YET_RECRUITING", ["NA"], "Sample Community Health Network", 500, "2027-01", ["cleveland"],
     ("BEHAVIORAL", "Daily text-message coaching"), "Change in HbA1c at month 6", ("21 Years", None)),
    (7, "Continuous Glucose Monitoring in Newly Diagnosed Type 2 Diabetes (Sample)", ["Type 2 Diabetes"],
     "COMPLETED", ["PHASE4"], "Sample University Hospital", 180, "2022-05", ["london"], ("DEVICE", "Continuous glucose monitor"),
     "Time in glucose range", ("18 Years", None)),
    (8, "Low-Dose Radiotherapy Schedule After Breast-Conserving Surgery (Sample)", ["Breast Cancer"], "RECRUITING",
     ["PHASE3"], "Sample Cancer Alliance", 900, "2025-11", ["boston", "toronto", "london"], ("RADIATION", "Five-fraction radiotherapy"),
     "Local recurrence at 5 years", ("40 Years", None)),
    (9, "Exercise Program During Chemotherapy for Early Breast Cancer (Sample)", ["Breast Cancer"], "RECRUITING",
     ["NA"], "Sample Cancer Alliance", 260, "2026-04", ["columbus", "toledo"], ("BEHAVIORAL", "Supervised exercise program"),
     "Fatigue score at week 12", ("18 Years", None)),
    (10, "Preventive Nerve-Block Injection for Chronic Migraine (Sample)", ["Migraine", "Chronic Migraine"],
     "RECRUITING", ["PHASE2"], "Sample Neurology Partners", 120, "2026-05", ["berlin", "houston"], ("PROCEDURE", "Occipital nerve block"),
     "Monthly migraine days", ("18 Years", "60 Years")),
    (11, "Home Blood Pressure Telemonitoring With Pharmacist Follow-Up (Sample)", ["Hypertension"], "RECRUITING",
     ["NA"], "Sample Community Health Network", 450, "2026-06", ["toledo", "cleveland", "columbus"],
     ("OTHER", "Pharmacist-led telemonitoring"), "Systolic blood pressure at month 12", ("30 Years", "80 Years")),
    (12, "Graded Activity Rehabilitation for Long COVID Fatigue (Sample)", ["Long COVID", "Post-Acute COVID-19 Syndrome"],
     "ENROLLING_BY_INVITATION", ["NA"], "Sample Rehabilitation Institute", 90, "2026-02", ["toronto"],
     ("BEHAVIORAL", "Graded activity program"), "Fatigue severity at week 16", ("18 Years", None)),
]


def study(row):
    n, title, conds, status, phases, sponsor, enroll, start, locs, (itype, iname), outcome, (amin, amax) = row
    nct = f"NCT990000{n:02d}"
    elig = {"sex": "ALL", "minimumAge": amin,
            "eligibilityCriteria": f"Inclusion Criteria:\n\n* Diagnosis of {conds[0].lower()}\n* Able to give consent\n\n"
                                   "Exclusion Criteria:\n\n* Pregnancy\n* Taking part in another interventional study"}
    if amax:
        elig["maximumAge"] = amax
    return {"protocolSection": {
        "identificationModule": {"nctId": nct, "briefTitle": title},
        "statusModule": {"overallStatus": status, "startDateStruct": {"date": start}},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": sponsor}},
        "descriptionModule": {"briefSummary": f"Fictional sample record for offline tests. It describes a study of "
                                              f"{iname.lower()} for {conds[0].lower()}."},
        "conditionsModule": {"conditions": conds},
        "designModule": {"phases": phases, "enrollmentInfo": {"count": enroll}},
        "armsInterventionsModule": {"interventions": [{"type": itype, "name": iname}]},
        "outcomesModule": {"primaryOutcomes": [{"measure": outcome}]},
        "eligibilityModule": elig,
        "contactsLocationsModule": {"locations": [dict(LOC[k], facility=f"{LOC[k]['city']} Sample Site") for k in locs]},
    }}


if __name__ == "__main__":
    out = Path(__file__).with_name("studies.json")
    out.write_text(json.dumps({"studies": [study(r) for r in ROWS]}, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(ROWS)} sample studies)")
