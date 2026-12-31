# Research website deployment

[RENAL-FAERS on GitHub Pages](https://ahmedalaqab33-source.github.io/RENAL_FAERS_2026/) publishes from the main branch and /docs directory. Treat every file in that directory as public. Keep private inputs, manuscript files and terminology exports outside the checkout.

## Verify an update

1. Run `python -B -m unittest discover -s tests -p test_documentation.py` in a clean checkout. Review the diff for disclosure risks.
2. After the pull request checks pass and the change merges, match the Pages deployment to the merged commit.
3. Check the live heading, audit guide link, local stylesheet and desktop and mobile images. Confirm the clinical and historical evidence limits remain visible. A successful build alone does not verify the served content.
