# Original implementation register

Status classes: **ORIGINAL** (historical script, unmodified, re-executed), **RECONSTRUCTION**
(declared by its authors as not the original), **NEW** (written 2026-12-07 for validation),
**UNRECOVERED** (outputs exist, code not found).

| Component | File | SHA-256 | Class | Re-executed 2026-12-07 | Outcome |
|---|---|---|---|---|---|
| FAERS legacy ingestion | `g2_01_build_legacy_db.R` | `8abbaaae737bc01e36b70ed69f558e5e6396975126f060f91238b3f8b0d5cdb1` | ORIGINAL | yes, from 35 raw archives | source manifest byte-identical |
| ISR collision inventory, dispositions | `g2_02_collisions.R` | `4bf536d10ba4691aa77833ddacedd7634d829fa4a5aa4626b0641911aaef3210` | ORIGINAL | yes | 7/8 byte-identical, 1 row-order only |
| P0–P5 policies, 2×2, ROR | `g2_03_sensitivity.R` | `a24a11ac28997b11f2fa156d34ac592b2620dc428e7aced89b433d34cc8491d9` | ORIGINAL | yes (twice) | 3/3 byte-identical |
| Policy unit tests (historical) | `g3_policy_tests.R` | `0d03205f36402f4bdcae79e5fda351c592c74d2b3a0dbf8e4ecf604aeb179448` | ORIGINAL | no | registered only |
| Residual identity (P08-A1 scope) | `g3_p08_residual.R` | `85fae9f5a320fc9837e62e77bf1bb44297092ff47a9b885876f39dd872c076fd` | ORIGINAL | **not executed** (P08-A1 authorization unresolved) | registered only |
| Advanced scientific analysis V1.2 | — | — | UNRECOVERED | — | outputs re-derived independently |
| Validation tables V2.1 | — | — | UNRECOVERED | — | outputs re-derived independently |
| Manuscript figures 1–5 | `ESM_7_make_figures.R` (supplementary) | `57ecc1128c149fb217f62b91f852fbee9fdbfbf4177f64a868f34028b8c1227a` | RECONSTRUCTION | yes, R 4.6.1 | visual equivalence, not byte-exact |
| Independent P0–P5 counting | `reproducibility/independent/g2_policy_counts.py` | see `RELEASE_MANIFEST.csv` | NEW | yes | exact agreement |
| Independent statistics | `reproducibility/independent/paired_statistics.py` | see `RELEASE_MANIFEST.csv` | NEW | yes | agreement within tolerance |
| Reconciliation | `reproducibility/independent/reconcile.py` | see `RELEASE_MANIFEST.csv` | NEW | yes | — |
| Checkpoint runner | `reproducibility/pipeline/checkpoint.py` | see `RELEASE_MANIFEST.csv` | NEW | yes | — |

Original scripts contain workstation paths and are kept outside this repository; they are
available to reviewers on request.
