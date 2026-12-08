# Data and code availability

| Material | Availability | Notes |
|---|---|---|
| FDA AERS legacy quarterly ASCII archives 2004Q1–2012Q3 (35 quarters) | Public, from the FDA | Not redistributed here. The analysis used locally held copies verified by SHA-256; the archive hashes are held in the private source manifest. Whether today's FDA downloads are byte-identical to those copies has not been tested. |
| Ingested legacy audit database | Private (author) | Rebuilt end-to-end from the archives on 2026-12-07 with byte-identical source manifest. |
| ISR collision registers and technical dispositions | Private (author) | Contain record-level identifiers. Rule-based technical dispositions, not human adjudication. |
| 85-term comparative renal endpoint (Endpoint A) | Private (author) | Derived terminology; no MedDRA version or SMQ identifier was established. MedDRA material is licensed and is not distributed. |
| 247-term annual endpoint (Endpoint B) | Private (author) | Distinct from Endpoint A; equivalence is not established. |
| Frozen analytical results and manuscript tables | Private until publication | Reconciliation matrices are held in a private evidence package. |
| Independent reproduction code, synthetic fixtures, tests | **Public (this repository)** | MIT licence applies to software only. |
| Original analysis scripts (g2_01–g2_03 etc.) | Private (author); registered by SHA-256 in `docs/ORIGINAL_SCRIPT_REGISTER.md` | Can be shared with reviewers on request. |

No patient-level or report-level FAERS record, no restricted terminology file and no
unpublished drug-level result is contained in this repository.
