# FAERS Signal Detection

Implementing disproportionality analysis on the FDA Adverse Event Reporting System (FAERS) — the core statistical method used by pharmacovigilance teams at the EMA, FDA, and pharmaceutical companies to detect drug safety signals from spontaneous reporting data. Built lap by lap from a 2×2 contingency table through to a validated panel with negative controls.

> Pharmacology BSc at King's College London. Full write-up and interactive version: [belalzaky.uk](https://belalzaky.uk) · [Substack](https://belalzaky.substack.com) · [LinkedIn](https://www.linkedin.com/in/belalzaky)

---

## What this project does

Spontaneous adverse event reports in FAERS do not prove that a drug caused a reaction. The question disproportionality analysis answers is narrower: **does this drug–reaction pair appear together more often than you would expect by chance, given the size of the database?** If yes, that is a statistical signal — a hypothesis worth investigating, not a verdict.

This project builds the method from scratch against the live openFDA API (no local data files to commit — every run queries real-time FAERS), validates it on three known drug–reaction pairs, and stress-tests it with negative controls to confirm it discriminates.

---

## Method

### The 2×2 table

Every calculation starts with four counts, each fetched in a single API call:

```
                    Drug = YES       Drug = NO       Row total
Reaction = YES          a                c             a + c
Reaction = NO           b                d             b + d
Column total          a + b            c + d              N
```

| Cell | Meaning |
|---|---|
| **a** | Reports mentioning **both** the drug and the reaction — the co-occurrence of interest |
| **b** | Reports with the drug but a **different** reaction |
| **c** | Reports with the reaction but a **different** drug |
| **d** | Reports with **neither** — the background noise of the rest of FAERS |

### Signal scores

**PRR (Proportional Reporting Ratio)**
```
PRR = [a / (a+b)] / [c / (c+d)]
```
Compares the proportion of the drug's reports that mention this reaction against the same proportion for all other drugs. PRR = 5 means the reaction is reported 5× more often with this drug than with everything else combined.

**ROR (Reporting Odds Ratio)**
```
ROR = (a × d) / (b × c)
```
Compares odds rather than proportions. ROR ≥ PRR when the reaction is common; approximately equal when rare. Used in the EMA's EVDAS system.

**χ² (chi-squared)**
```
χ² = N × (a×d − b×c)² / [(a+b)(c+d)(a+c)(b+d)]
```
Tests whether the co-occurrence count could plausibly be a random fluctuation. χ² ≥ 3.84 corresponds to p < 0.05.

### Signal threshold — Evans (2001)

A pair is flagged as a signal only if **all three** conditions hold simultaneously:

| Condition | Guards against |
|---|---|
| **a ≥ 3** | Tiny counts — a PRR of 10 based on 2 reports is meaningless |
| **PRR ≥ 2** | Weak associations — the reaction must be at least twice as common |
| **χ² ≥ 4** | Chance — the pattern must be statistically improbable under the null |

---

## Panel results

```
Drug            Reaction          Type            a       PRR     ROR      χ²      Signal?
─────────────────────────────────────────────────────────────────────────────────────────
WARFARIN        Haemorrhage       True signal    19,773   5.00    5.70    63,175   YES ✓
SIMVASTATIN     Rhabdomyolysis    True signal     4,183  10.96   11.16    34,022   YES ✓
METHOTREXATE    Pancytopenia      True signal     7,186   6.14    6.21    26,868   YES ✓
METFORMIN       Haemorrhage       Neg. control   16,798   1.31    1.32     1,218   no  ✗
LISINOPRIL      Rhabdomyolysis    Neg. control    1,013   1.61    1.61       227   no  ✗
─────────────────────────────────────────────────────────────────────────────────────────
```

All three known signals flag correctly. Both negative controls fall below the threshold, confirming the method discriminates. The residual elevation in the controls (PRR 1.3–1.6, not 1.0) reflects confounding by indication and co-medication rather than a direct drug effect — an important methodological caveat addressed below.

---

## Signal assessment — warfarin–haemorrhage

Applying the six-part pharmacovigilance evaluation framework:

**1. Disproportionality** ✓
PRR = 5.00, ROR = 5.70, χ² = 63,175 — all far above threshold. The signal is large and statistically robust across 20 million FAERS reports.

**2. Seriousness** ✓
Restricting to medically serious reports (hospitalisation, death, disability) yields PRR = 4.40 — the signal holds at 88% of its full strength. 95% of warfarin–haemorrhage co-occurrences are already in the serious category, consistent with a drug that causes clinically significant rather than trivial bleeding.

**3. Consistency over time** ✓
PRR computed independently for each year 2015–2023 ranges from 3.90 to 5.81 (mean 5.00, range 1.92). The signal exceeds the Evans threshold in every single year, drawing from nine independent pools of reporters. No single reporting surge or litigation spike is driving the result.

**4. Clinical plausibility** ✓
Warfarin inhibits the vitamin K-dependent clotting factors (II, VII, IX, X). Reduced clotting factor activity directly lengthens the time blood takes to coagulate. Haemorrhage is not an incidental finding — it is the pharmacological consequence of the drug's mechanism of action. The signal direction is mechanistically inevitable.

**5. Change from known profile**
Warfarin's bleeding risk is already established in its Summary of Product Characteristics and is the clinical rationale for routine INR monitoring. This signal confirms known labelling rather than identifying a new or unexpected safety concern — which is itself a validation of the method.

**6. Biological gradient (dose–response)**
Not directly tested with openFDA count data (the API does not expose individual dose fields at query level), but dose-dependent bleeding risk is extensively documented in the clinical literature: higher INR targets and supratherapeutic anticoagulation are associated with exponentially greater bleeding rates.

---

## Limitations

**Disproportionality ≠ causation.**
A PRR above threshold means the pair is over-represented in the database relative to chance. It does not mean the drug caused the reaction. The signal is a hypothesis generator that flags pairs for pharmacological review — not a regulatory verdict.

**Reporting and notoriety bias.**
High-profile safety events (recalls, litigation, media coverage) inflate report counts for a specific drug independently of any change in clinical risk. The Zantac NDMA crisis produced a 60× spike in reports in 2021 — driven by mass-tort law firms, not new clinical harm. A stable year-on-year PRR (as shown here) partially controls for this, but a sudden surge in any single year would require investigation before interpretation.

**No true population denominator.**
FAERS counts reports, not patients or prescriptions. We do not know how many people took each drug. A drug prescribed to 50 million patients will accumulate more reports than an equivalent drug prescribed to 5 million, even if the per-patient risk is identical. PRR partially corrects for this by using the internal proportions of the database, but it cannot recover the true incidence rate.

**Confounding by indication.**
Patients are prescribed drugs because of their underlying conditions, and those same conditions independently raise the risk of certain adverse events. Metformin patients (diabetics) have elevated bleeding risk from nephropathy and retinopathy — not from the drug. The negative control panel demonstrated this directly: METFORMIN + Haemorrhage returned PRR = 1.31 despite 16,798 co-occurrences, reflecting the patient population rather than a drug effect.

**Confounding by co-medication.**
Patients on one drug are often co-prescribed others. The LISINOPRIL + Rhabdomyolysis negative control (PRR = 1.61) is most likely detecting the fact that hypertensive patients frequently take statins, which do cause rhabdomyolysis. The statistical method cannot distinguish which drug in a polypharmacy report is responsible. Disentangling this requires case-by-case pharmacological review or multivariate methods not available from aggregate API data.

---

## How to run

```bash
# 1. Set up the environment
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Run the scripts — each queries the live openFDA API (no data files needed)
python disproportionality.py    # Lap 1–2: 2×2 table + PRR/ROR/χ² for warfarin–haemorrhage
python signal_robustness.py     # Lap 3: seriousness filter + year-on-year consistency
python signal_panel.py          # Lap 4: validated panel with negative controls
```

All data comes live from the [openFDA drug/event API](https://open.fda.gov/apis/drug/event/) — free, no API key required. Each script makes a small number of lightweight API calls (fetching only metadata totals, not individual reports).

---

## Scripts

| File | What it does |
|---|---|
| `disproportionality.py` | Builds the 2×2 table for warfarin–haemorrhage; computes PRR, ROR, χ², and the Evans signal threshold |
| `signal_robustness.py` | Stress-tests the signal: seriousness filter (serious=1) and year-on-year PRR from 2015–2023 |
| `signal_panel.py` | Reusable `disproportionality(drug, reaction)` function; runs a five-pair panel of true signals and negative controls |

## Stack

Python 3 · requests · openFDA drug/event API (FAERS, 20 million+ reports, free, no key required)
