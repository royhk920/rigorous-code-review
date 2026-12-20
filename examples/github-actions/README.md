# Use it in GitHub Actions

`review-pack.yml` in this folder is a copy-and-adapt example. It renders
a review pack to a Markdown report on every push and pull request, and
uploads the report as a build artifact.

To use it in your own repository:

1. Copy `review-pack.yml` to `.github/workflows/review-pack.yml`.
2. Put your review pack in the repository (the example expects
   `review/input.json` — change the path to yours).
3. Adjust the clone step if you vendor `rigorous_review.py` instead.

Notes, honestly stated:

- The workflow **generates** the report; it does not fail the build when
  a claim is UNVERIFIED. A `--check` mode for that is on the roadmap.
  Invalid pack JSON does fail the step (the CLI exits with code 2).
- The CLI needs only Python 3.10+ and the standard library, so there is
  nothing to install.
