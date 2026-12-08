<p align="center">
  <picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/ahmedalaqab33-source/RENAL_FAERS_2026/main/docs/assets/renal-faers-research-banner-mobile.svg"><img src="docs/assets/renal-faers-research-banner.svg" alt="RENAL-FAERS — reproducible renal drug-safety analytics on FDA spontaneous reports" width="100%"></picture>
</p>

<p align="center">
  <a href="https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026/actions/workflows/scientific-reproducibility.yml"><img alt="Scientific reproducibility CI" src="https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026/actions/workflows/scientific-reproducibility.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026/actions/workflows/synthetic-qc.yml"><img alt="Synthetic QC" src="https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026/actions/workflows/synthetic-qc.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="Software licence: MIT" src="https://img.shields.io/badge/software%20licence-MIT-2A7F7A"></a>
  <a href="CITATION.cff"><img alt="Citation metadata: CFF 1.2.0" src="https://img.shields.io/badge/cite-CITATION.cff-12283B"></a>
</p>

# RENAL-FAERS

**Large-scale pharmacovigilance, drug-safety analytics and reproducible clinical data science.**

RENAL-FAERS studies how the way spontaneous adverse-event reports are *identified and de-duplicated* changes renal drug-safety signals in the FDA Adverse Event Reporting System (FAERS). It pairs a historical analysis of the FDA legacy AERS files (2004–2012) with independently written reproduction software, synthetic validation fixtures and cross-platform continuous integration.

[**Research website**](https://ahmedalaqab33-source.github.io/RENAL_FAERS_2026/) · [Quickstart](#quickstart) · [Scientific reproducibility](docs/SCIENTIFIC_REPRODUCIBILITY.md) · [Methods](docs/RENAL_ROBUST_PUBLIC_METHODS.md) · [Data availability](DATA_AVAILABILITY.md) · [Cite](#citation)

> **Scope.** This public repository contains software, synthetic data and documentation. It contains no FAERS records, no licensed terminology and no unpublished study results. The associated manuscript is in preparation; no submission, acceptance or DOI is claimed.

---

## Research overview

**Clinical problem.** Medication-related harm to the kidneys is common and often preventable. Spontaneous reporting systems such as FAERS are a primary post-marketing source for detecting renal safety signals, typically through disproportionality statistics such as the reporting odds ratio (ROR).

**Analytical challenge.** FAERS is longitudinal and messy: one clinical case can appear as several report versions, follow-ups replace earlier records, and report identifiers occasionally collide across cases. How these records are resolved changes the *denominators* of every disproportionality analysis — and potentially which drugs appear as signals.

**Research question.** How much do report-identity and de-duplication choices change analytical units, reporting odds ratios and signal classification in a renal pharmacovigilance workflow?

**Approach.** Six explicit identity policies (P0–P5), ranging from naive row counting to FDA-recommended ISR replacement followed by CASE de-duplication (P3, the reference), are applied to the same legacy data, and their results are compared label by label. Because analytical choices are the object of study, every step is made reproducible and independently re-implemented.

## Verified highlights

All items below were executed and checked; study values are deliberately not shown here.

| | Verified result |
|---|---|
| Independent numerical reproduction | Every downstream statistic was re-derived from 2×2 counts by separate code and matched the frozen results within tolerances declared *before* comparison |
| End-to-end from source archives | The 35 FDA legacy quarterly archives were re-ingested with the original scripts; source manifest and policy outputs were byte-identical to the frozen run |
| Publication tables | All six manuscript tables numerically reproduced, including every cell of the sensitivity table |
| Reproducible environment | The R lockfile was restored into an empty, isolated library; the original policy stage then reproduced its outputs byte-for-byte |
| Deterministic execution | Repeat runs of the reproduction pipeline and figure reconstruction are byte-identical |
| Automated quality control | 25 synthetic scientific tests plus the engineering suites run on Windows and Ubuntu for every pull request |
| External-researcher test | A fresh clone on a clean environment installs and passes the documented workflow |

## Scientific architecture

<p align="center"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/ahmedalaqab33-source/RENAL_FAERS_2026/main/docs/assets/architecture-mobile.svg"><img src="docs/assets/architecture.svg" alt="Scientific architecture: FDA legacy archives, SHA-256 source integrity, ingestion into DuckDB, report-identity collision inventory, identity policies P0–P5, analytical units with a lexical renal endpoint and Primary-Suspect drug labels, per-label 2×2 disproportionality, paired comparison against P3, sensitivity analyses, independent reproduction and outputs." width="100%"></picture></p>

## Reproducibility framework

<p align="center"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/ahmedalaqab33-source/RENAL_FAERS_2026/main/docs/assets/reproducibility-tiers-mobile.svg"><img src="docs/assets/reproducibility-tiers.svg" alt="Reproducibility tiers: Tier 1 synthetic validation is public and runs in CI; Tiers 2 to 4 were executed on the author's workstation and need private inputs; clinical adjudication and terminology licensing remain open." width="100%"></picture></p>

| Tier | What it demonstrates | Who can run it |
|---|---|---|
| **1 · Synthetic** | Policy logic, contingency tables, statistics, regression detection and checkpointing on a hand-derived fixture | **Anyone** — `python reproduce.py synthetic` |
| **2 · Numerical** | Independent re-derivation of all statistics from 2×2 counts | Author; needs frozen references |
| **3 · Publication outputs** | Tables numerically reproduced; figures independently reconstructed (not byte-identical to the originals) | Author |
| **4 · End-to-end** | FDA archives → original ingestion and policy scripts → independent statistics | Author; needs private collision registers and a renal dictionary derived from licensed terminology |

Details, evidence and limits: [docs/SCIENTIFIC_REPRODUCIBILITY.md](docs/SCIENTIFIC_REPRODUCIBILITY.md) · inputs and access: [DATA_AVAILABILITY.md](DATA_AVAILABILITY.md).

## Quickstart

**Prerequisites:** Git, Python 3.10+ (CI uses 3.12). For the engineering suites also base R 4.6.1.

```bash
git clone https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026.git
cd RENAL_FAERS_2026
python -m venv ../renal-faers-venv
# Windows: ..\renal-faers-venv\Scripts\activate    macOS/Linux: source ../renal-faers-venv/bin/activate
python -m pip install -r environment/requirements-reproducibility.txt
```

Keep the virtual environment **outside** the checkout: the engineering-suite bootstrap verifies that the checkout contains only manifest-listed files and rejects anything else.

| Step | Command | Expected output |
|---|---|---|
| Environment provenance | `python reproduce.py env` | JSON with Python, DuckDB, commit and locked R package versions |
| Synthetic scientific validation | `python reproduce.py synthetic` | `Ran 25 tests … OK` |
| Preflight (what full reproduction needs) | `python reproduce.py preflight` | `OK`/`BAD` per requirement; Rscript and private inputs are reported if missing |
| Engineering suites (needs R) | see below | exit code 0, `"failures": 0` in every suite |

```bash
mkdir ../atlas-work
python -B -I tools/ci_bootstrap.py --output ../atlas-check-output --work-dir ../atlas-work --rscript Rscript
```

**Troubleshooting**

| Message | Fix |
|---|---|
| `Work directory does not exist` | create it first (`mkdir ../atlas-work`); it must be outside the checkout |
| `Mandatory Rscript unavailable` | pass the full path, e.g. `--rscript "C:/Program Files/R/R-4.6.1/bin/x64/Rscript.exe"` or `--rscript /usr/local/bin/Rscript` |
| `Unlisted checkout content outside top-level Git metadata` | something not in the release manifest is inside the checkout (for example a virtual environment); move it outside |
| `output directory not empty` / `New external output required` | choose a new output directory; outputs are never overwritten |
| `ERROR: --config is required` | Tiers 2–4 need a private config (template: `environment/config.example.json`) |
| R packages for the original pipeline | `renv::restore(lockfile = "environment/renv.lock.json")`; on Windows without Rtools use the dated binary snapshot documented in [SCIENTIFIC_REPRODUCIBILITY.md](docs/SCIENTIFIC_REPRODUCIBILITY.md) |

**Restriction:** full scientific reproduction (Tiers 2–4) requires the public FDA AERS archives *plus* private, non-distributable inputs; see [DATA_AVAILABILITY.md](DATA_AVAILABILITY.md).

## Repository structure

| Path | Purpose |
|---|---|
| `reproducibility/independent/` | Independent re-implementation: P0–P5 policy counting (DuckDB SQL), ROR statistics (standard-library Python), tolerance-declared reconciliation |
| `reproducibility/pipeline/` | Checkpoint/resume runner with SHA-256 provenance, runtime and peak memory |
| `reproduce.py` | Single entry point: `env`, `preflight`, `synthetic`, `verify`, `upstream`, `end-to-end` |
| `synthetic_data/g2_legacy/` | Hand-derived synthetic legacy-FAERS fixture with documented expected values |
| `tests/` | Scientific and engineering test suites |
| `environment/` | Pinned Python requirements, captured R lockfile, private-config template |
| `R/`, `python/`, `modules/m2/`, `fixtures/` | Synthetic count-QC, sufficient-statistics (M1) and streaming-diagnostics (M2) engineering modules |
| `tools/` | Release manifest, content screen, CI bootstrap |
| `docs/` | Methods, reproducibility evidence, provenance registers and the research website |
| `.github/workflows/` | Cross-platform CI |

## Scientific quality assurance

<p align="center"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/ahmedalaqab33-source/RENAL_FAERS_2026/main/docs/assets/quality-control-mobile.svg"><img src="docs/assets/quality-control.svg" alt="Quality-control framework: input validation, release integrity, declared-tolerance reconciliation, deterministic checkpointed runs, cross-platform CI and disclosure controls." width="100%"></picture></p>

- **Input validation:** non-integer, negative, duplicate or partially missing counts and malformed sources are rejected with explicit errors — never silently coerced.
- **Regression testing:** reconciliation fails on any count change, numerical drift beyond 1e-9, missing value or duplicate key.
- **Integrity:** an exact-byte SHA-256 manifest covers every released file; CI verifies it and screens content.
- **Provenance:** checkpoints record input, code and output hashes; `reproduce.py env` records the environment; original and new code are separated in the [implementation register](docs/ORIGINAL_SCRIPT_REGISTER.md).
- **Known limitations:** [docs/LIMITATIONS.md](docs/LIMITATIONS.md) and the integrity statement below.

## Research integrity statement

| Verified | Not resolved |
|---|---|
| Independent reproduction of statistics and tables; end-to-end re-execution from FDA archives (author workstation) | Public reproduction of Tiers 2–4 — private inputs are not distributable |
| Byte-identical outputs from a restored R environment | Some original analysis and figure scripts are unrecoverable; their outputs were re-derived instead |
| Endpoint terms checked post hoc against a licensed terminology release | The renal endpoint is lexical and **not clinically validated**; expert adjudication is unsigned; terminology licence scope is on hold |
| Cross-platform CI and an external-researcher test | Historical time-zone diagnostics remain unexplained |

A reporting association is not incidence, risk or causation. Report units are not patients. Zero cells make the ROR non-estimable; no continuity correction is substituted.

## Researcher

**Ahmed Alaqab** — Clinical Data Scientist · AI & Big Healthcare Data · Real-World Evidence · Precision Therapeutics
GitHub: [@ahmedalaqab33-source](https://github.com/ahmedalaqab33-source)

*The professional profile above describes the researcher. RENAL-FAERS itself uses descriptive disproportionality statistics and reproducibility engineering; it does not use machine learning or causal inference.*

## Citation

Cite the software using [CITATION.cff](CITATION.cff) (GitHub: *Cite this repository*). Current release: [v0.2.0](https://github.com/ahmedalaqab33-source/RENAL_FAERS_2026/releases/tag/v0.2.0). No DOI has been issued yet; Zenodo metadata is prepared in `.zenodo.json`. The MIT licence applies to the software only — not to FDA data, MedDRA, RxNorm or other third-party material.

<sub>[Changelog](CHANGELOG.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Architecture notes](docs/ARCHITECTURE.md) · [Engineering at scale](docs/ENGINEERING_AT_SCALE.md)</sub>
