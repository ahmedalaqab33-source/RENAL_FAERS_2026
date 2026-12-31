# December 2026 manuscript alignment and computational evidence

**Documentation update: 31 December 2026.** This note describes the scope and evidence boundaries of the latest manuscript revision; it does not release unpublished results or constitute a new software release.

Study: *Impact of Report-Identity Resolution and Deduplication Policies on Renal Pharmacovigilance Signals: A Methodological Robustness Study Using FAERS.*

## Scientific advances in the December revision

| Component | What the revision adds | Evidence boundary |
|---|---|---|
| Comparative design | Explicit P0–P5 policies over 35 legacy quarters (2004Q1–2012Q3), with a nested 30-quarter scope; fixed project-defined renal phenotype and as-reported primary-suspect drug labels | P3 is an operational comparator, not ground truth; no causal or policy-accuracy inference |
| Recovered-result audit | Independently recalculates log ROR, standard error and Wald confidence limits from available positive-cell summary rows; exact-key, stored-signal and transition reconciliation | Numerical tolerance: 1e-8 × max(1, abs(expected)); this audit does not reconstruct upstream deduplication |
| Prioritisation and threshold sensitivity | Pairwise common estimable label universe; top-10 and top-20 overlap, Jaccard index, deterministic tie handling; inclusive LCL bands of 0.95–1.05 and 0.90–1.10 | Descriptive, post hoc analyses; ranking is not clinical prioritisation or evidence of risk |
| Evidence integrity | The supplied output manifest was checked (13 entries); 12 known-answer statistical-helper checks were recorded | Authentication of the supplied evidence package, not original FDA archives or historical policy correctness |
| Separate annual archive audit | Checks archived 2004–2025 year-labelled drug-entity–reaction tables, with a separately described 2013–2025 contemporary subset; ROR, PRR, Pearson chi-square, margins, exact keys and stored screening flags | Five known-answer arithmetic checks; different endpoint, aggregation and screening rules; not pooled with P0–P5 and not a verification of quarterly source completeness |
| Terminology provenance | Local technical comparison with a current licensed MedDRA release; direct matches and candidates distinguished; historical endpoint unchanged | Not historical coding-version equivalence, clinical adjudication, a validated AKI phenotype, or a validated SMQ |
| Candidate engineering | Separate synthetic qualification of identity resolution, overflow-safe arithmetic, fixed hypothesis families and paired cluster bootstrap | Candidate tests were not deployed to regenerate the historical results |

## Two distinct December evidence stages

- **7–8 December:** earlier repository documentation records a local source-reproduction exercise, an isolated R environment restoration and independent reproduction tooling. These are historical, author-workstation evidence; public execution involves synthetic fixtures only.
- **Late December manuscript revision:** the independent evidence audit was performed on recovered aggregate analytical rows and archived annual tables. The original FDA archives were not replayed in this audit; exact equivalence to the original complete slot file and a full historical source-to-publication reproduction were not established. The earlier local exercises have not been independently requalified for the latest manuscript evidence set.

Historical evidence is retained rather than retrospectively recast. The latest revision deliberately limits its claims to the evidence supplied and inspected. No new analysis of FDA source records was performed as part of this repository documentation update.

## Data access and research integrity

The source FDA quarterly archives are public. This repository distributes public software, neutral synthetic fixtures, tests and documentation, not the manuscript, unpublished study results, individual records, licensed dictionaries, original acquisition logs or detailed clinical review registers. See [Data availability](../DATA_AVAILABILITY.md), [Public methods](RENAL_ROBUST_PUBLIC_METHODS.md), [Scientific reproducibility](SCIENTIFIC_REPRODUCIBILITY.md) and [Limitations](LIMITATIONS.md).

Spontaneous-report units are not patients. Reporting associations are not incidence, causal effects, individual risk, clinical confirmation or evidence that one policy is correct. Missing or non-estimable comparisons are not interpreted as negative signals. The latest manuscript and its evidence package remain separate from the public software release.
