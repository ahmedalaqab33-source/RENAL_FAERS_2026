# Offline reconciliation audit

From the checkout root, run this command with Python 3.12 or later.

```sh
python -B -m unittest discover -s tests -p test_audit.py -v
```

The [test source](../tests/test_audit.py) uses only synthetic data. A failure blocks the scientific workflow. For broader checks follow the [reproduction guide](SCIENTIFIC_REPRODUCIBILITY.md).

## Reading the arithmetic check

The Cartesian product of 1, 3, 97 and 10^12 in four positions gives 256 positive tables. A 60-digit Decimal calculation works from differences of log counts and a multiplicative Wald factor with z = 1.96. Each table checks four outputs of the paired helper (ROR, SE and both limits) and PRR from the QC helper at relative tolerance 5e-14. Four single-zero cases check non-estimability. This software test does not qualify the annual screening rule or rerun any recovered study rows.

## Comparing authorised files locally

Keep the spec, inputs and a fresh output directory outside the checkout. Never share detail files without review. They can contain keys and values. Use absolute paths in the spec or resolve them from the command's working directory.

```sh
python -B reproducibility/independent/reconcile.py --spec ../spec.json --out ../private-comparison
```

Example for two synthetic CSV files with header k,n,label,ror and record A,4,001,2.0

```json
[{"id":"example","expected":"../first.csv","recomputed":"../second.csv",
  "keys":["k"],"columns":{"n":"n","label":"label","ror":"ror"},
  "exact":["n"],"text":["label"]}]
```

- Use unique nonmissing keys. Only leading provenance comments before the CSV header are skipped. Blank, NA, NaN, nan and None are reserved missing markers. Literal text columns bypass missing and Boolean normalization. Use text for identifiers with leading zeros.
- Exact numerical comparison uses decimal equality. The historical floating rule remains absolute or relative error at most 1e-9. The [December audit](DECEMBER_2026_MANUSCRIPT_UPDATE.md) used 1e-8 times max(1, absolute expected value). Do not treat these as interchangeable.
- PASS requires complete unique key agreement and matching fields. A nonzero exit blocks use. Invalid inputs can stop before reports are written. Structural errors are separate from cell counts. Duplicate occurrences invalidate the entire comparison, including any provisional matched values. Extra rows count distinct unexpected keys.
- Reference records stream past an in-memory recomputed index and a reference key set. Detail memory grows with differences or all cells when record_all is enabled. No constant-memory or runtime guarantee is implied.

## Release and terminology gates

| Gate | Evidence required |
|---|---|
| Software PASS | Successful tests for the named checkout and runtime. Retain commit, environment, command, exit status and release manifest. Hash agreement alone cannot establish authorship. |
| Historical replay HOLD | Independent linkage of the actual manuscript inputs, code, policy outputs and supplements, including documented discrepancies. |
| Terminology HOLD | Keep dictionaries, terms, candidates and mappings private. Record authorised access, release, language, file digests, code revision, direct versus candidate status and reviewer disposition locally. Require explicit rights review before distributing any derived material. |
| Clinical HOLD | Require documented expert adjudication and separate historical version assessment before changing the frozen phenotype. A technical match provides neither. |

No audit step authorises a new endpoint or redistribution. See [data availability](../DATA_AVAILABILITY.md).
