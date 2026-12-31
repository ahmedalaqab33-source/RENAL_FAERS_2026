# Changelog

## Unreleased — manuscript-aligned documentation, 2026-12-31

- Documents the late-December recovered-result numerical audit, exact-key and signal-transition reconciliation, top-k/Jaccard overlap, near-threshold sensitivity, and a separate annual archive audit (2004–2025; contemporary subset 2013–2025).
- Distinguishes the latest evidence package from the 7–8 December local source-reproduction record; does not claim a fresh raw-source replay, complete historical reproducibility, clinical validation or causal inference.
- Clarifies public software versus private analytical materials and terminology restrictions; aligns the README, evidence note, methods, data availability and research website.
- Preserves version 0.2.0 and prior evidence history. Documentation only: no study data, unpublished results, new tag, DOI, manuscript publication or analysis execution is asserted.

## 0.2.0 — 2026-12-08 (first stable release)

First versioned release of the RENAL-FAERS research software. Public content is software, synthetic data and documentation; study data, licensed terminology and unpublished results are not included.

- Independent reproduction tooling (P0–P5 policy counting, ROR statistics, tolerance-declared reconciliation), single entry point `reproduce.py`, hand-derived synthetic fixtures.
- Hardened checkpoint/resume runner (schema 2): command, configuration, environment, runner and upstream fingerprints; atomic state publication; quarantine of corrupt or incompatible metadata; 17 dedicated tests (PR #6).
- Input validation, 25 scientific, 17 checkpoint and 7 documentation tests on Windows and Ubuntu; captured R lockfile with tested isolated restore.
- Professional README, research website, original SVG diagrams with mobile variants, citation metadata (CFF 1.2.0) and Zenodo metadata.
- Detailed entries follow.

## 0.2.0 detail — mobile visual QA, 2026-12-08

- Live audit found diagram body text rendering at ~3.6 px on 375 px phones. Added narrow-screen vertical variants of the banner and three diagrams (same content), served via `<picture>` at <=640 px on the website and README (~12 px text).
- 1280x640 social-preview image (GitHub's recommended size) used for Open Graph, with width, height and alt metadata.
- Documentation tests: responsive picture sources must exist; social-preview dimensions are checked.

## 0.2.0 detail — flagship presentation, 2026-12-08

- New visual system: redesigned banner and three original SVG diagrams (scientific architecture, reproducibility tiers, quality control) with accessible titles and descriptions.
- README rewritten around the research question, verified highlights, tested quickstart with expected outputs and troubleshooting, repository map, QA and an integrity statement.
- Research website redesigned (eight sections, light/dark, responsive, Open Graph metadata); links no longer escape the Pages root.
- Accessible `<title>`/`<desc>` added to the two method-figure SVGs.
- New `tests/test_documentation.py` (links, SVG accessibility, website assets, badges, local paths) run in CI.

## 0.2.0 detail — scientific reproducibility, 2026-12-07

- Adds independent reproduction code: P0–P5 policy counting from the legacy database (`g2_policy_counts.py`), stdlib statistics from 2×2 cells (`paired_statistics.py`) and a tolerance-declared reconciliation tool (`reconcile.py`).
- Adds a checkpoint/resume runner recording input, code and output SHA-256, environment fingerprint, runtime and peak memory.
- Adds `reproduce.py` entry point (synthetic, preflight, verify, upstream, end-to-end); private inputs come from a local config and are never committed.
- Adds a hand-derived synthetic legacy-FAERS fixture and 15 Tier 1 tests; new `scientific-reproducibility.yml` workflow on Windows and Ubuntu.
- Fixes PR #4 CI: regenerates `RELEASE_MANIFEST.csv` for the presentation files, and allows static site assets only under `docs/` (text assets still screened; PNG signature checked).
- Documents local Tier 2–4 evidence, a recovered quantile definition, a row-order determinism finding in the original collision script, and what was not reproduced.

## Unreleased — portfolio publication candidate, 2026-11-10

- Reuses draft PRs #1 and #2: project profile, strict aggregate publisher, regression coverage and exact-byte checkout policy.
- Preserves the latest validated Claude release commits, including the Unix Rscript path-with-spaces fix.
- Adds engineering case study, sanitized scale evidence, capability and reproducibility navigation, research HOLDs, contribution and security guidance.
- Fixes direct demo verification in normal Git checkouts and records passing hosted Windows/Ubuntu and aggregate-metrics runs.
- Preserves scientific approval gates and historical artifacts. No new research analysis or full FAERS processing run is performed.

## Unreleased — integration with main, 2026-11-21

- Merges `main` (`b0ab097`) into the portfolio branch with an ordinary merge commit; both histories are kept.
- README conflict: the portfolio README is kept (its title already uses no em dash, which was the intent of `8f6eed7`); a RENAL-ROBUST review-status section links the preserved `docs/RENAL_ROBUST_REVIEW_STATUS_2026-11-21.md`.
- Fixes mis-encoded README characters (`آ·` to `·`, `أ—` to `×`).
- Corrects the current M2 suite size from 31 to 32 tests (the runner has required 32 since `61887eb`); the benchmark-era count in `modules/m2/PERFORMANCE.md` is left as history.
- Adds the review-status document to `RELEASE_MANIFEST.csv` and refreshes changed hashes. No code, fixture or scientific status is changed.

## Existing public history

- `d94964a`: synthetic streaming and lineage validation.
- `9cde735`: sufficient-statistics validation module.
- `e42ce89`: synthetic Python/R count QC demonstration.

Citation version 0.1.0 is retained. No new tag, DOI or formal release is asserted.

## Unreleased - flagship repository publication upgrade, 2026-12-07

- Adds a visual landing page, accessible SVG research banner, and static GitHub Pages-ready research site.
- Adds validated architecture figure previews and vector exports with captions; no observed study Results are added.
- Documents current method boundaries, unresolved scientific gates, public disclosure exclusions, and figure source limitations.
- No analysis pipeline was rerun and no frozen research output was changed.
