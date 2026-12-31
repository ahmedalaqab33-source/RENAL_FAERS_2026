# Data and code availability

**Updated 31 December 2026.** The latest manuscript uses recovered aggregate analytical evidence and a separate archived annual-table audit. See the [December revision note](docs/DECEMBER_2026_MANUSCRIPT_UPDATE.md). Earlier source-reproduction records describe a distinct local exercise, not a new replay for this revision.

| Material | Availability | Notes |
|---|---|---|
| FDA AERS legacy quarterly ASCII archives 2004Q1–2012Q3 (35 quarters) | Public, from the FDA | Not redistributed here. The analysis used locally held copies verified by SHA-256; the archive hashes are held in the private source manifest. Whether today's FDA downloads are byte-identical to those copies has not been tested. |
| Ingested legacy audit database | Private (author) | Earlier local rebuild recorded on 2026-12-07; no new raw-source replay was established in the latest audit. |
| ISR collision registers and technical dispositions | Private (author) | Contain record-level identifiers. Rule-based technical dispositions, not human adjudication. |
| 85-term comparative renal endpoint (Endpoint A) | Private (author) | Project-defined historical phenotype; a current licensed terminology comparison was reported locally, but historical coding versions, clinical validation and SMQ equivalence were not established. Licensed material is not distributed. |
| 247-term annual endpoint (Endpoint B) | Private (author) | Distinct from Endpoint A; equivalence is not established. |
| Recovered analytical rows, annual input tables, manuscript and computational audit materials | Not redistributed in this repository | Supporting aggregate results and audit evidence accompany the manuscript; detailed historical processing artifacts and original acquisition logs are not included in the shared materials. |
| Independent reproduction code, synthetic fixtures, tests | **Public (this repository)** | MIT licence applies to software only. |
| Original analysis scripts (g2_01–g2_03 etc.) | Private (author); registered by SHA-256 in `docs/ORIGINAL_SCRIPT_REGISTER.md` | Access may be requested from the corresponding author, subject to availability, review and applicable licensing restrictions. |

No patient-level or report-level FAERS record, no restricted terminology file and no
unpublished drug-level result is contained in this repository.

Public FDA source archives: https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html

Requests for additional available research materials may be directed to the corresponding author. Requests do not imply that missing historical artifacts can be recovered or that licensed material can be redistributed.
