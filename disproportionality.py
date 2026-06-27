# disproportionality.py — build the 2×2 table for FAERS signal detection
#
# ── What is a disproportionality 2×2 table? ──────────────────────────────────
#
# It is the core data structure of pharmacovigilance signal detection: a
# four-cell count that compares how often a drug and a reaction appear
# TOGETHER versus how often each appears ALONE, against the backdrop of the
# entire reporting database. If the drug–reaction pair occurs together far
# more than chance would predict, that is a "signal."
#
# ── Why warfarin + haemorrhage? ───────────────────────────────────────────────
#
# Warfarin (an anticoagulant — it thins the blood) has a textbook, causally
# proven association with bleeding. It is the canonical teaching example in
# pharmacovigilance because:
#   1. The biological mechanism is understood (inhibits clotting factors).
#   2. It is so well-established that every PV textbook uses it.
#   3. "Haemorrhage" is a standard MedDRA Preferred Term, so it maps cleanly
#      to the openFDA reaction field.
# A strong, well-known signal is exactly what we want to validate a new
# method — if the table doesn't show a signal for warfarin–haemorrhage,
# something is wrong with the method, not the drug.
#
# ── The 2×2 table layout ─────────────────────────────────────────────────────
#
#                     Reaction = YES   Reaction = NO    Row total
#   Drug = YES             a                b              a+b
#   Drug = NO              c                d              c+d
#   Column total          a+c              b+d              N
#
# What each cell means, in plain English:
#
#   a  — reports that mention BOTH the drug AND the reaction.
#         This is the "signal numerator": the co-occurrence we care about.
#
#   b  — reports that mention the drug BUT NOT the reaction.
#         The drug was present but this particular side-effect wasn't reported.
#         (e.g. someone on warfarin who reported nausea, not bleeding)
#
#   c  — reports that mention the reaction BUT NOT the drug.
#         Bleeding reported in patients who were NOT on warfarin.
#         (e.g. a trauma patient, or someone on another anticoagulant)
#
#   d  — reports that mention NEITHER the drug NOR the reaction.
#         The vast majority of FAERS — the "background noise" of the database.
#         Every other drug–reaction combination that has nothing to do with
#         warfarin or haemorrhage.
#
# We get a, a+b, a+c, and N directly from the API. Then:
#   b = (a+b) − a
#   c = (a+c) − a
#   d = N − a − b − c

import time
import requests

DRUG     = "WARFARIN"
REACTION = "Haemorrhage"

# ── Retry helper (same pattern as faers-sql) ──────────────────────────────────

def fetch(url, max_attempts=4, timeout=20):
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            return resp.json()["meta"]["results"]["total"]
        except requests.RequestException as e:
            if attempt == max_attempts:
                raise
            wait = 2 ** attempt
            print(f"  ⚠ attempt {attempt} failed ({e}). Retrying in {wait}s…")
            time.sleep(wait)

BASE = "https://api.fda.gov/drug/event.json"

# ── 1. Make the four API calls ────────────────────────────────────────────────
#
# Each call asks for just 1 result (limit=1) because we only need the total
# count from the metadata — we don't need to download actual report records.

print(f"Building 2×2 table for  drug={DRUG!r}  reaction={REACTION!r}\n")
print("Fetching counts from openFDA…")

# a — drug AND reaction co-occur
a = fetch(
    f"{BASE}?search=patient.drug.medicinalproduct:\"{DRUG}\""
    f"+AND+patient.reaction.reactionmeddrapt:\"{REACTION}\"&limit=1"
)
print(f"  a  (drug AND reaction) = {a:>12,}")
time.sleep(0.5)

# a+b — drug appears (any reaction)
ab = fetch(
    f"{BASE}?search=patient.drug.medicinalproduct:\"{DRUG}\"&limit=1"
)
print(f"  a+b (drug, any rxn)    = {ab:>12,}")
time.sleep(0.5)

# a+c — reaction appears (any drug)
ac = fetch(
    f"{BASE}?search=patient.reaction.reactionmeddrapt:\"{REACTION}\"&limit=1"
)
print(f"  a+c (reaction, any drug) = {ac:>10,}")
time.sleep(0.5)

# N — total reports in FAERS (no filter; limit=1 is allowed unauthenticated)
N = fetch(f"{BASE}?limit=1")
print(f"  N   (all FAERS reports)  = {N:>10,}")

# ── 2. Derive the remaining cells ─────────────────────────────────────────────

b = ab - a    # drug YES, reaction NO
c = ac - a    # drug NO,  reaction YES
d = N - a - b - c  # drug NO, reaction NO

# ── 3. Print the 2×2 table ───────────────────────────────────────────────────

W = 14  # column width

def fmt(n):
    return f"{n:>{W},}"

header_drug  = f"{'Drug = '+DRUG:^{W}}"
header_nodrug = f"{'Drug = OTHER':^{W}}"

print(f"""
╔══════════════════════════════════════════════════════════════╗
║   2×2 Table: {DRUG} × {REACTION:<29}║
╠═══════════════════╦{'═'*W}╦{'═'*W}╦{'═'*W}╣
║                   ║{header_drug}║{header_nodrug}║{"Row total":^{W}}║
╠═══════════════════╬{'═'*W}╬{'═'*W}╬{'═'*W}╣
║ Reaction = YES    ║{fmt(a)}║{fmt(c)}║{fmt(a+c)}║
║ Reaction = NO     ║{fmt(b)}║{fmt(d)}║{fmt(b+d)}║
╠═══════════════════╬{'═'*W}╬{'═'*W}╬{'═'*W}╣
║ Column total      ║{fmt(ab)}║{fmt(N-ab)}║{fmt(N)}║
╚═══════════════════╩{'═'*W}╩{'═'*W}╩{'═'*W}╝
  Cell labels:  a={a:,}   b={b:,}   c={c:,}   d={d:,}
""")

# ── 4. Plain-English explanation of each cell ─────────────────────────────────

print("What each cell means:")
print(f"  a = {a:>12,}  Reports mentioning BOTH {DRUG} AND {REACTION}")
print(f"                   → the co-occurrence we are looking for")
print(f"  b = {b:>12,}  Reports with {DRUG} but a DIFFERENT reaction")
print(f"                   → drug present, this side-effect not reported")
print(f"  c = {c:>12,}  Reports with {REACTION} but a DIFFERENT drug")
print(f"                   → bleeding in patients NOT on {DRUG}")
print(f"  d = {d:>12,}  Reports with NEITHER {DRUG} NOR {REACTION}")
print(f"                   → the background noise of the rest of FAERS")
print(f"\n  N = {N:>12,}  Total reports in FAERS (a + b + c + d)")

# ═══════════════════════════════════════════════════════════════════════════════
# LAP 2 — Signal scores: PRR, ROR, chi-squared, and the signal threshold
# ═══════════════════════════════════════════════════════════════════════════════
import math

print("\n" + "═" * 65)
print("  Signal detection scores")
print("═" * 65)

# ── PRR — Proportional Reporting Ratio ────────────────────────────────────────
#
# The core idea: compare the PROPORTION of drug reports that mention the
# reaction against the PROPORTION of all-other-drug reports that mention it.
#
#   Proportion for our drug   = a / (a+b)  =  how often this drug's reports
#                                              include this reaction
#
#   Proportion for other drugs = c / (c+d)  =  how often other drugs' reports
#                                               include this reaction
#                                               (the "background rate")
#
#   PRR = [a / (a+b)] / [c / (c+d)]
#
# Interpretation:
#   PRR = 1 → the reaction is just as common in this drug's reports as in
#             everyone else's. No signal.
#   PRR = 5 → the reaction is reported 5× more often with this drug than
#             with all other drugs combined. Strong signal.
#   PRR < 1 → the reaction is actually reported less often with this drug
#             (a "protective" signal — unusual but possible).

prop_drug  = a / (a + b)   # a / (a+b)
prop_other = c / (c + d)   # c / (c+d)
PRR = prop_drug / prop_other

print(f"""
PRR (Proportional Reporting Ratio)
  Formula : [a/(a+b)] / [c/(c+d)]
  a/(a+b)  = {a:,} / {a+b:,} = {prop_drug:.4f}  ({prop_drug*100:.1f}% of {DRUG} reports mention {REACTION})
  c/(c+d)  = {c:,} / {c+d:,} = {prop_other:.4f}  ({prop_other*100:.1f}% of other-drug reports mention {REACTION})
  PRR      = {prop_drug:.4f} / {prop_other:.4f} = {PRR:.2f}

  Plain English: {REACTION} is reported {PRR:.1f}× more often in {DRUG}
  reports than in reports for all other drugs combined.""")

# ── ROR — Reporting Odds Ratio ────────────────────────────────────────────────
#
# The ROR is the odds ratio from the 2×2 table. Instead of comparing
# proportions (PRR), it compares ODDS.
#
# Odds of the reaction given the drug   = a / b
# Odds of the reaction without the drug = c / d
#
# ROR = (a/b) / (c/d) = (a × d) / (b × c)
#
# How ROR differs from PRR:
#   - When the reaction is rare (small a relative to N), PRR ≈ ROR.
#   - When the reaction is common, ROR is always LARGER than PRR because
#     odds inflate faster than proportions for common events.
#   - ROR is the measure used in logistic regression and case/non-case
#     studies, so it is more familiar to statisticians.
#   - PRR is the simpler, more intuitive measure and is preferred in
#     routine PV because it has a direct "X times more common" reading.
#   - Both are used in practice; the EMA's EVDAS system uses ROR.

ROR = (a * d) / (b * c)

print(f"""
ROR (Reporting Odds Ratio)
  Formula : (a × d) / (b × c)
           = ({a:,} × {d:,}) / ({b:,} × {c:,})
  ROR      = {ROR:.2f}

  Difference from PRR: ROR compares ODDS (a/b vs c/d) while PRR compares
  PROPORTIONS (a/(a+b) vs c/(c+d)). Here ROR={ROR:.1f} vs PRR={PRR:.1f} —
  they diverge because haemorrhage is a relatively common reaction across
  FAERS, which inflates the odds ratio above the proportion ratio.""")

# ── Chi-squared ───────────────────────────────────────────────────────────────
#
# PRR and ROR measure the SIZE of an association, but not how confident
# we should be that it isn't just a random fluctuation. Chi-squared (χ²)
# is a statistical test that asks: "if there were no real association
# (PRR = 1), how likely is it that we'd see counts this extreme purely
# by chance?"
#
# The standard 2×2 chi-squared formula:
#
#   χ² = N × (a×d − b×c)²
#        ─────────────────────────────────
#        (a+b) × (c+d) × (a+c) × (b+d)
#
# A χ² of 3.84 corresponds to p = 0.05 (5% chance of a false alarm).
# The Evans (2001) PV signal threshold uses χ² ≥ 4 as the cut-off —
# a slightly tighter version of that same idea.

chi2 = (N * (a*d - b*c)**2) / ((a+b) * (c+d) * (a+c) * (b+d))

print(f"""
Chi-squared (χ²)
  Formula : N × (a×d − b×c)² / [(a+b)(c+d)(a+c)(b+d)]
  χ²       = {chi2:,.1f}""")

# ── Signal threshold (Evans 2001) ─────────────────────────────────────────────
#
# The classic three-part rule used in routine PV (Evans et al., 2001):
#
#   Condition 1: a ≥ 3
#     Guards against TINY NUMBERS. A PRR of 10 based on just 2 reports
#     means almost nothing — one extra report would halve the score. We
#     need a minimum count to take any score seriously.
#
#   Condition 2: PRR ≥ 2
#     Guards against WEAK ASSOCIATIONS. Even a statistically significant
#     PRR of 1.1 is not a useful signal — the drug is only 10% more
#     commonly associated with the reaction than background. The threshold
#     of 2 means the reaction must be at least twice as common.
#
#   Condition 3: χ² ≥ 4
#     Guards against CHANCE. Even with PRR ≥ 2 and a ≥ 3, the pattern
#     might be a statistical fluke. χ² ≥ 4 means the probability of
#     seeing this result by chance (if PRR were truly 1) is less than 5%.
#
# All three must be TRUE simultaneously to flag a signal.

cond_a   = a   >= 3
cond_prr = PRR >= 2.0
cond_chi = chi2 >= 4.0
is_signal = cond_a and cond_prr and cond_chi

print(f"""
Signal threshold (Evans 2001): PRR ≥ 2  AND  a ≥ 3  AND  χ² ≥ 4
  a ≥ 3    : {a:,} ≥ 3      → {"PASS ✓" if cond_a   else "FAIL ✗"}  (guards against tiny numbers)
  PRR ≥ 2  : {PRR:.2f} ≥ 2.00  → {"PASS ✓" if cond_prr else "FAIL ✗"}  (guards against weak associations)
  χ² ≥ 4   : {chi2:,.1f} ≥ 4      → {"PASS ✓" if cond_chi else "FAIL ✗"}  (guards against chance)

  ┌─────────────────────────────────────────────────────────┐
  │  SIGNAL DETECTED: {"YES — all three conditions met." if is_signal else "NO — one or more conditions failed."}{"  " if is_signal else ""}  │
  └─────────────────────────────────────────────────────────┘""")
