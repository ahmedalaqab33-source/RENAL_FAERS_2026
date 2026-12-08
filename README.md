# RENAL-FAERS | Renal Safety Atlas
![RENAL-FAERS research banner](docs/assets/renal-faers-research-banner.svg)

**Computational pharmacovigilance. Reproducible methods. Careful evidence.**

RENAL-FAERS is a research program and software portfolio for examining how report identity, follow-up versions, drug labels, renal-event terminology, and analytical scope affect pharmacovigilance. This public repository exposes synthetic validation software and bounded research documentation; it does not distribute FAERS records.

[Research site](docs/index.html) | [Public methods](docs/RENAL_ROBUST_PUBLIC_METHODS.md) | [Reproducibility](docs/REPRODUCIBILITY.md) | [Disclosure review](docs/PUBLIC_DISCLOSURE_REVIEW.md)

> The runnable public validation suite uses synthetic fixtures. No patient-level FAERS records, observed drug-level Results, incidence estimates, causal effects, or confirmed safety signals are published here.

## Research question

How do report-version and identity-resolution choices change analytical units and reporting-disproportionality estimates in a historical renal pharmacovigilance workflow?

The comparative component considers six identity policies (P0-P5) across nested quarter scopes. P3 is the operational statistical comparator. P4 is a distinct, historically bounded evidence-supported replacement policy; neither is a clinical gold standard.

## Methodology at a glance

![Computational data architecture](docs/assets/FIG01_COMPUTATIONAL_DATA_ARCHITECTURE.png)

![Statistical robustness architecture](docs/assets/FIG02_STATISTICAL_ROBUSTNESS_ARCHITECTURE.png)

These are method diagrams, not observed effect plots. Figure 1 distinguishes the 35-quarter comparative scope and nested 30-quarter reference scope, and the G2 85-term primary-core endpoint from the separate annual locked247-YES-PT endpoint. Endpoint equivalence is not established. The rationale for excluding 2006Q1-Q4 and 2012Q1 from the reference scope remains unconfirmed. Figure 2 describes a validation framework and encodes no effect sizes.

Captions and original vector exports are included under docs/assets. The original R source scripts for these figure exports were not found in the supplied graphics run; regeneration is not claimed.

## Public engineering record

The existing local integrity record covers 22 calendar years (2004-2025), 66 frozen table partitions and 197,651,666 table rows. These are combined DEMO, DRUG and REAC rows, not patients, cases, or reports. See [engineering at scale](docs/ENGINEERING_AT_SCALE.md) for provenance and limitations. The public software suite runs on synthetic data.

## Public toolkit

| Component | Purpose |
|---|---|
| Count QC | Python and base-R numerical checks |
| M1 | Sufficient-statistics contract and cross-language checks |
| M2 | Bounded streaming diagnostics |
| Integrity | Exact-byte release manifest and reproducibility controls |
| Research site | Static, responsive, dependency-free GitHub Pages-ready overview |

## Run the synthetic validation

Requirements: Python 3.12+ and base R 4.6.1; no package installation is needed. Run from the repository root. The work directory must exist, be outside the checkout and (on Windows) contain no spaces; the output directory must not exist yet.

    mkdir ../atlas-work
    python -B -I tools/ci_bootstrap.py --output ../atlas-check-output --work-dir ../atlas-work --rscript Rscript

If `Rscript` is not on your PATH, pass its full path instead, for example `--rscript "C:/Program Files/R/R-4.6.1/bin/x64/Rscript.exe"` (Windows) or `--rscript /usr/local/bin/Rscript`.

An exit code of 0 indicates scoped synthetic suites passed. It does not validate clinical endpoint definitions, identity adjudication, the private source-to-MASTER pipeline, or drug-event interpretation. See [reproducibility](docs/REPRODUCIBILITY.md).

## Scientific reproducibility (identity-policy study)

Evidence date 2026-12-07. Full detail, commands and limits: [scientific reproducibility](docs/SCIENTIFIC_REPRODUCIBILITY.md).

| Tier | Scope | Who can run it | Status |
|---|---|---|---|
| 1 Synthetic validation | P0–P5 policies, 2×2 cells, ROR/CI, zero cells, ranks, Bland–Altman, regression and checkpoint behaviour on a hand-derived synthetic FAERS fixture | Anyone | Executed; CI on Windows and Ubuntu |
| 2 Independent numerical reproduction | Every downstream statistic re-derived from 2×2 counts by an independent implementation | Author (private inputs) | Executed locally; all compared values within pre-declared tolerance |
| 3 Publication outputs | Tables numerically reproduced; figures regenerated | Author (private inputs) | Tables: numerical. Figures: visual equivalence only |
| 4 End-to-end | 35 FDA legacy archives → original ingestion, collision and policy scripts → independent counts and statistics → tables | Author (public FDA archives + private registers and dictionary) | Executed locally; original-stage outputs byte-identical except one row-order difference |

Run Tier 1 yourself:

    python -m pip install -r environment/requirements-reproducibility.txt
    python reproduce.py synthetic

Tiers 2–4 need private inputs (see [data availability](DATA_AVAILABILITY.md)) and are **not publicly reproducible**. The V1.2/V2.1 generator scripts were not recovered; their outputs were re-derived independently. See the [original implementation register](docs/ORIGINAL_SCRIPT_REGISTER.md).

## Scientific safeguards

- A reporting association is not incidence, risk, causality, or confirmation of a clinical signal.
- Analytical report units are not unique patients.
- A zero cell makes the G2 ROR and interval non-estimable; a pilot continuity correction is not substituted.
- G2 and annual locked renal endpoints remain distinct; no unsupported MedDRA version or equivalence is claimed.
- The 0.80-1.25 ROR-ratio interval remains exploratory; its original rationale was not recovered.
- P08-A1 authorization for expanded application remains unresolved.
- Existing ethics records are deferred/on hold; no approval or exemption is claimed.
- Historical Olson/sessionInfo diagnostics remain unexplained; a 2026-12-07 probe under `TZ=UTC` (R 4.6.1) converted time zones correctly.

Read the [public methods note](docs/RENAL_ROBUST_PUBLIC_METHODS.md) and [limitations](docs/LIMITATIONS.md).

## Citation and status

See [CITATION.cff](CITATION.cff). The MIT license applies to software only, not to FDA records, MedDRA, RxNorm, or third-party materials. The manuscript is in finalization; this repository does not assert submission, acceptance, publication or DOI assignment. End-to-end reproduction has been executed on the author's workstation only; it is not publicly reproducible because it depends on private inputs.

## Navigation

[Research site](docs/index.html) | [Architecture](docs/ARCHITECTURE.md) | [Reproducibility](docs/REPRODUCIBILITY.md) | [Research roadmap](docs/RESEARCH_ROADMAP.md) | [Enhancement audit](docs/REPOSITORY_ENHANCEMENT_AUDIT.md) | [Changelog](CHANGELOG.md)
