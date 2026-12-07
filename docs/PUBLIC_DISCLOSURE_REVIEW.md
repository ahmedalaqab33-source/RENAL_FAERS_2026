# Public disclosure review

**Review date:** 2026-12-07  
**Proposed branch:** flagship-repository-publication-upgrade

## Proposed new public files

| Material | Decision | Boundary |
|---|---|---|
| README redesign, original SVG banner, static site | Include | Describes public software and bounded study methods |
| Two architecture figures, captions, vector exports | Include | Method diagrams only; no observed effect sizes or drug-level Results |
| Public methods note and enhancement audit | Include | States open scientific gates; no patient-level records |
| Existing software metadata and MIT license | Retain unchanged | License applies only to software, not external data or vocabularies |

## Excluded from this branch

- FAERS raw/processed patient or report-level records and source archives.
- Full manuscript, supplementary manuscript tables, author-query workbook, or unpublished drug-level Results.
- Restricted MedDRA/RxNorm distributions or term files.
- Private reviewer records, signatures, internal identity-mapping registers, or institutional correspondence.
- Internal closure spreadsheets and restricted analytical scripts.
- Unsupported ethics determinations, endpoint equivalence, publication acceptance, DOI, or clinical signal claims.

## Existing public materials requiring owner review

The default branch already contains sanitized engineering-scale information and a historical review-status document. Neither is removed or history-rewritten in this enhancement. The historical document is not repeated here. The repository owner should review whether its reviewer-identifiable detail remains appropriate for public distribution before merging; this branch does not rewrite Git history.

## Release decision

This branch adds no observed study Results. The two methodological architecture figures are included under the repository owner's explicit request. No Pages deployment is claimed. The site is prepared at docs/index.html and requires a post-merge Pages settings check.
