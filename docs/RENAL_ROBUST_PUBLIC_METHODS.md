# RENAL-ROBUST public methods note

This note summarizes recovered method evidence at a public-facing level. It does not release source records, restricted internal review files, or drug-level study Results.

## Scope and units

The comparative component spans 35 quarterly periods from 2004Q1 through 2012Q3. Its nested reference scope contains 30 quarters. Five quarters (2006Q1-Q4 and 2012Q1) are omitted from that reference scope. The code documents the omission, but a contemporaneous scientific rationale was not recovered; author confirmation is required.

G2 uses an 85-term primary-core renal dictionary, metadata v1.0_2026H1, and exact uppercase preferred-term matching. The separate annual endpoint is a locked set of 247 YES terms within a 625-term dictionary, lock 30B_FINAL_2026-10-06. These endpoints are distinct. No term-level equivalence bridge or supported MedDRA release assignment was recovered.

The principal G2 unit is a quarterly report identifier (period-ISR), not a unique patient. Exposure uses recorded suspect-role (ROLE_COD=PS) labels with a nonempty DRUGNAME. Ingredient identity is not inferred.

## Identity policies

The six P0-P5 policies vary the handling of quarterly report versions, CASE grouping, collision records, and supported same-case replacement. P3 is the operational statistical comparator for paired comparisons. P4 is a separate evidence-supported replacement policy with a historically bounded methodological status. Neither is a validated clinical gold standard.

For exact code, ordering, grouping, replacement, and tie rules, consult the verified scripts in the project evidence package. Restricted source scripts are not copied into this public repository.

## Disproportionality

For a reported drug label: a = exposed renal-positive reports; b = exposed nonrenal reports; c = unexposed renal-positive reports; d = unexposed nonrenal reports. G2 computes ROR = ad/bc and a Wald log-scale 95% interval. If any cell is zero, ROR, standard error, and limits are non-estimable. Signal classification requires the lower 95% confidence limit to exceed 1. These are reporting associations, not incidence, causal effects, or clinical confirmation.

The validation framework includes policy-specific denominators, paired ROR comparisons, signal transitions, rank concordance, quantitative agreement, and sparse-data/minimum-count sensitivities. The 0.80-1.25 ROR-ratio range is exploratory; its original rationale was not recovered.

## Open decisions

- The five-quarter exclusion rationale needs author confirmation.
- The two renal endpoints remain distinct; equivalence is not established.
- Provenance of the exploratory ROR-ratio interval needs author confirmation.
- P08-A1 authorization for expanded application is unresolved.
- Existing ethics materials indicate deferred/on-hold status; no approval or exemption is claimed.
- A targeted current R probe succeeded, but historic Olson/sessionInfo failures remain unexplained.
- Original R scripts generating the two current architecture figures were not found in the supplied graphics run; figure regeneration is not claimed.
