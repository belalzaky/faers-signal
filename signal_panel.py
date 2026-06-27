# signal_panel.py — validate the method with a panel of true signals
#                   and negative controls
#
# ── Why run a panel? ──────────────────────────────────────────────────────────
#
# A detection method that only flags the pairs you expect is not useful —
# it might just be noise. To trust it, you need to show two things:
#
#   1. TRUE POSITIVES: known causal pairs flag as signals (sensitivity)
#   2. TRUE NEGATIVES: pharmacologically implausible pairs do NOT flag
#      (specificity — also called "negative controls")
#
# A method that flags everything is useless (no specificity).
# A method that flags nothing is useless (no sensitivity).
# A good method discriminates: high PRR for real signals, PRR ≈ 1 for controls.
#
# ── The panel ─────────────────────────────────────────────────────────────────
#
# TRUE SIGNALS (expected PRR >> 2, well-established in PV literature):
#
#   WARFARIN + Haemorrhage
#     Warfarin inhibits vitamin K-dependent clotting factors (II, VII, IX, X).
#     Less clotting → more bleeding. Textbook pharmacovigilance example.
#
#   SIMVASTATIN + Rhabdomyolysis
#     Statins inhibit HMG-CoA reductase, reducing mevalonate which muscles
#     need for CoQ10 and cell membrane maintenance. Result: muscle breakdown
#     (rhabdomyolysis) in a small fraction of patients, especially at high
#     doses or with interacting drugs. Led to cerivastatin's withdrawal in 2001.
#
#   METHOTREXATE + Pancytopenia
#     Methotrexate inhibits dihydrofolate reductase — it blocks folate
#     metabolism, which rapidly-dividing cells (including bone marrow stem
#     cells) depend on. Suppress bone marrow → all blood cell lines fall
#     (pan = all; cytopenia = low cell count). Well-known, dose-dependent.
#
# NEGATIVE CONTROLS (pharmacologically implausible — expected PRR ≈ 1):
#
#   METFORMIN + Haemorrhage
#     Metformin lowers blood glucose by reducing hepatic glucose output
#     and improving insulin sensitivity. It has NO effect on coagulation,
#     platelet function, or vascular integrity. No biological mechanism
#     exists for bleeding.
#
#   LISINOPRIL + Rhabdomyolysis
#     Lisinopril is an ACE inhibitor — it blocks the conversion of
#     angiotensin I to angiotensin II, lowering blood pressure. It has
#     NO myotoxic properties and no interaction with muscle energy
#     metabolism. Rhabdomyolysis is not listed in any product labelling.

import math
import time
import requests

BASE = "https://api.fda.gov/drug/event.json"

# ── Retry helper ──────────────────────────────────────────────────────────────

def _fetch(url, max_attempts=4, timeout=20):
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 404:
                return 0
            resp.raise_for_status()
            return resp.json()["meta"]["results"]["total"]
        except requests.RequestException as e:
            if attempt == max_attempts:
                raise
            wait = 2 ** attempt
            print(f"    ⚠ attempt {attempt} failed. Retrying in {wait}s…")
            time.sleep(wait)

# ── Core function ─────────────────────────────────────────────────────────────

def disproportionality(drug, reaction):
    """
    Build the 2×2 table for (drug, reaction) across all of FAERS and return
    a dictionary with:
        a, b, c, d, N   — the four cells and total
        PRR             — Proportional Reporting Ratio
        ROR             — Reporting Odds Ratio
        chi2            — chi-squared statistic
        is_signal       — True if PRR≥2, a≥3, chi2≥4 (Evans 2001)

    Makes exactly 4 API calls (one per cell of the 2×2 table).
    Returns None values for scores if data is insufficient (a < 1).
    """
    # a: drug AND reaction co-occur
    a = _fetch(
        f'{BASE}?search=patient.drug.medicinalproduct:"{drug}"'
        f'+AND+patient.reaction.reactionmeddrapt:"{reaction}"&limit=1'
    )
    time.sleep(0.5)

    # a+b: drug appears (any reaction)
    ab = _fetch(f'{BASE}?search=patient.drug.medicinalproduct:"{drug}"&limit=1')
    time.sleep(0.5)

    # a+c: reaction appears (any drug)
    ac = _fetch(f'{BASE}?search=patient.reaction.reactionmeddrapt:"{reaction}"&limit=1')
    time.sleep(0.5)

    # N: all FAERS reports
    N = _fetch(f"{BASE}?limit=1")
    time.sleep(0.5)

    b = ab - a
    c = ac - a
    d = N - a - b - c

    # Guard: can't compute ratios if any denominator is zero
    if a < 1 or b < 1 or c < 1 or d < 1:
        return dict(drug=drug, reaction=reaction,
                    a=a, b=b, c=c, d=d, N=N,
                    PRR=None, ROR=None, chi2=None, is_signal=False)

    PRR  = (a / ab) / (c / (c + d))
    ROR  = (a * d) / (b * c)
    chi2 = (N * (a * d - b * c) ** 2) / (ab * (c + d) * ac * (b + d))

    is_signal = (PRR >= 2.0) and (a >= 3) and (chi2 >= 4.0)

    return dict(drug=drug, reaction=reaction,
                a=a, b=b, c=c, d=d, N=N,
                PRR=PRR, ROR=ROR, chi2=chi2, is_signal=is_signal)

# ── Panel definition ──────────────────────────────────────────────────────────

PANEL = [
    # (drug,            reaction,          kind)
    ("WARFARIN",        "Haemorrhage",     "TRUE SIGNAL"),
    ("SIMVASTATIN",     "Rhabdomyolysis",  "TRUE SIGNAL"),
    ("METHOTREXATE",    "Pancytopenia",    "TRUE SIGNAL"),
    ("METFORMIN",       "Haemorrhage",     "NEG CONTROL"),
    ("LISINOPRIL",      "Rhabdomyolysis",  "NEG CONTROL"),
]

# ── Run the panel ─────────────────────────────────────────────────────────────

print("Running disproportionality panel…\n")
results = []
for drug, reaction, kind in PANEL:
    print(f"  {drug} + {reaction} ({kind})…", end=" ", flush=True)
    r = disproportionality(drug, reaction)
    r["kind"] = kind
    results.append(r)
    prr_str = f"{r['PRR']:.2f}" if r["PRR"] else "N/A"
    print(f"a={r['a']:,}  PRR={prr_str}")

# ── Results table ─────────────────────────────────────────────────────────────

print("\n")
print("─" * 90)
print(f"{'Drug':<16} {'Reaction':<20} {'Kind':<13} {'a':>8} {'PRR':>7} {'ROR':>7} {'χ²':>12}  Signal?")
print("─" * 90)

for r in results:
    prr_s  = f"{r['PRR']:.2f}"  if r["PRR"]  else "N/A"
    ror_s  = f"{r['ROR']:.2f}"  if r["ROR"]  else "N/A"
    chi_s  = f"{r['chi2']:,.0f}" if r["chi2"] else "N/A"
    sig    = "YES ✓" if r["is_signal"] else "no  ✗"
    print(f"{r['drug']:<16} {r['reaction']:<20} {r['kind']:<13} {r['a']:>8,} {prr_s:>7} {ror_s:>7} {chi_s:>12}  {sig}")

print("─" * 90)

# ── Explanation ───────────────────────────────────────────────────────────────

print("""
Why the true signals flag:

  WARFARIN + Haemorrhage
    Direct causal mechanism (clotting inhibition → bleeding). The PRR measures
    this signal against the background rate of haemorrhage across all drugs.
    Because warfarin is the one drug that pharmacologically guarantees bleeding
    risk, its haemorrhage proportion far exceeds the database average.

  SIMVASTATIN + Rhabdomyolysis
    Statins impair a metabolic pathway muscles depend on. Rhabdomyolysis is
    rare overall in FAERS but strongly concentrated in statin reports — it is
    almost a statin-specific reaction, which produces a very high PRR.

  METHOTREXATE + Pancytopenia
    Bone marrow suppression is the primary dose-limiting toxicity of
    methotrexate. Pancytopenia is rare in the general FAERS population but
    very common in methotrexate reports — another drug-specific pattern.

Why the negative controls matter:

  A method that flags all five pairs would be useless — it would drown
  real signals in false alarms. The controls test the method's specificity:
  can it stay quiet when there is genuinely nothing to detect?

  METFORMIN + Haemorrhage
    Metformin has no coagulation mechanism, so if its PRR is near 1, the
    method passes. Any elevation above 1 reflects confounding (diabetic
    patients are at higher baseline risk for some bleeds due to nephropathy,
    retinopathy) — not a drug effect. This is why PV always pairs a
    statistical signal with pharmacological plausibility review.

  LISINOPRIL + Rhabdomyolysis
    Lisinopril has no myotoxic properties. Any small elevation would reflect
    co-medication confounding: patients on lisinopril (hypertensives) are
    often also on statins, which DO cause rhabdomyolysis. The statistical
    method cannot distinguish "drug X causes this reaction" from "drug X
    is prescribed alongside drug Y, which causes the reaction." That
    disentanglement requires pharmacological and clinical judgement.

The bottom line:
  A PRR is a HYPOTHESIS GENERATOR, not a verdict. The Evans threshold
  (PRR ≥ 2, a ≥ 3, χ² ≥ 4) decides what is worth investigating —
  not what is proven causal. Negative controls confirm the method
  discriminates. Clinical pharmacology confirms the mechanism.
""")
