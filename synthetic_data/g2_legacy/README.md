# Synthetic legacy-FAERS fixture for P0–P5 identity policies (Tier 1)

**Entirely synthetic.** No FDA record, case number, drug name or MedDRA distribution is used.
Reaction labels are neutral synthetic tokens (`SYN RENAL EVENT`, `SYN NONRENAL EVENT`,
`SYN SECONDARY RENAL EVENT`); no MedDRA term or code is used. The file
`dictionary.csv` is a two-row synthetic stand-in for the private 85-term renal dictionary.

The expected values in `EXPECTED_POLICY_COUNTS.csv` and `EXPECTED_POLICY_CELLS.csv` were
**derived by hand from the rows below**, not produced by the code under test. Both scopes are
identical here because no synthetic period falls in the excluded reference quarters.

## DEMO rows and what each one exercises

| row | period | ISR | CASE | FDA_DT | renal? | PS drug | exercises |
|---|---|---|---|---|---|---|---|
| 1 | 2004Q1 | 101 | C1 | 20040110 | no | DRUGA | ISR later replaced (P1) |
| 2 | 2004Q2 | 101 | C1 | 20040410 | yes | DRUGA | latest ISR version; latest CASE version; duplicate PT and drug rows |
| 3 | 2004Q1 | 102 | C1 | 20040115 | yes | DRUGA | older follow-up of case C1 (removed by CASE rule) |
| 4 | 2004Q1 | 201 | C2 | 20040120 | yes | DRUGB | ISR collision, disposition SUPPORTED_SAME_CASE |
| 5 | 2004Q2 | 201 | C3 | 20040420 | no | DRUGB | ISR collision, later version |
| 6 | 2004Q1 | 301 | C4 | 20040125 | no | DRUGC | ISR collision, not supported |
| 7 | 2004Q3 | 301 | C5 | 20040725 | yes | DRUGC | ISR collision, later version |
| 8 | 2004Q2 | 401 | C6 | 20040501 | no (non-core term) | DRUGB | non-core dictionary term ignored |
| 9 | 2004Q3 | 501 | C7 | 20040801 | yes | DRUGA | FDA_DT tie, lower ISR loses |
| 10 | 2004Q3 | 502 | C7 | 20040801 | no | DRUGC | FDA_DT tie, higher ISR wins; empty label ignored |

Collision ISRs (more than one distinct CASE): 201 and 301. ISR 101 maps to one CASE only.
A secondary-suspect (`SS`) DRUGB row on ISR 101 is excluded from Primary Suspect exposure.

## Hand derivation of the policy units

| policy | rule | units (rows) | N | renal (R) |
|---|---|---|---|---|
| P0 | all rows | 1–10 | 10 | 2,3,4,7,9 → 5 |
| P1 | latest period per ISR | 2,3,5,7,8,9,10 | 7 | 2,3,7,9 → 4 |
| P2 | CASE rule on P0 | 2,4,5,6,7,8,10 | 7 | 2,4,7 → 3 |
| P3 | CASE rule on P1 | 2,5,7,8,10 | 5 | 2,7 → 2 |
| P4 | P1 for non-collision and supported ISR 201; all rows of unsupported ISR 301; CASE rule | 2,5,6,7,8,10 | 6 | 2,7 → 2 |
| P5 | P1 without collision ISRs; CASE rule | 2,8,10 | 3 | 2 → 1 |

CASE rule: per CASE keep latest FDA_DT, then highest numeric ISR, then latest period.
For drug X: a = exposed renal units, b = exposed units − a, c = R − a, d = N − exposed − c.
Example P3, DRUGC: exposed rows 7 and 10, row 7 renal → a=1, b=1, c=2−1=1, d=5−2−1=2.
`ps_drug_event_pairs` = Σ over units of (distinct PS labels × distinct PTs); row 2 has two
distinct PTs, every other row one.
