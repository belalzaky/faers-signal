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
