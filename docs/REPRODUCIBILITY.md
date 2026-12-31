# Public reproducibility

## Synthetic engineering suites

Use a fresh clone of the revision under review, Python 3.12 or the locally checked 3.14.7, and base R 4.6.1. Put Rscript on PATH or supply its full executable path. No pip or R package installation is required.

From the repository root, create an external work directory, then run:

```sh
python -B -I tools/ci_bootstrap.py --output ../atlas-check-output --work-dir ../atlas-work --rscript Rscript
```

The output must not already exist; its parent must exist. On Windows choose a work directory without spaces. The bootstrap intentionally stages source under a path with spaces. Exit 0 and `INTEGRATED_SUMMARY.json` with zero failures identify scoped synthetic success. Count, M1, integration, M2 and cross-module logs remain outside the source tree; the metrics tests run inside the count dispatcher.

For a smaller public demonstration:

```sh
python -B -I run_demo.py --output ../atlas-count-output --rscript Rscript
```

See [detailed demo contract](REPRODUCE_DEMO.md), [CI contract](CI_CONTRACT.md) and [M2 usage](../modules/m2/README.md). The exact-byte manifest excludes itself and top-level Git metadata. Avoid unlisted local files in the checkout. If an older checkout retains converted line endings, preserve all work and use a fresh clone; do not discard changes to repair hashes.

## Scientific software checks

The [offline audit](AUDIT.md) runs without packages. For the complete Python suite, use the external virtual environment in the [quickstart](../README.md#quickstart). Install the pinned dependency into that environment with the same interpreter used below. A PYTHONPATH override does not reach isolated child processes and may cause incompatible DuckDB file versions.

```sh
python -I -c "import duckdb, sys; print(sys.executable, duckdb.__version__)"
python -B -m unittest discover -s tests -v
python -B reproduce.py synthetic
```

The last command runs a subset of the discovered tests. Count it once. Record the commit, interpreter versions, command and exit status outside the checkout.

The private full-scale pipeline is not reproducible from these commands. Its upstream source-to-MASTER build is not version-controlled. Local machine agreement and synthetic tests do not establish clinical validity or independent human review. Hosted workflow status must be checked for the exact proposed commit.
