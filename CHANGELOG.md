# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `SECURITY.md` with a private reporting route.
- A copy-and-adapt GitHub Actions example that renders a review pack to a
  Markdown report in CI (`examples/github-actions/`).

## [0.1.0] - 2026-12-20

### Added

- First public release of the evidence-graded code review CLI.
- Five-step review method: contracts, assumption inventory, proof
  obligations, counterexample hunting, and evidence grading
  (PROVED / TESTED / UNVERIFIED).
- JSON review-pack format with path-specific validation errors.
- Markdown report generation, including unfulfilled obligations and
  unverified assumptions.
- Worked example (`examples/batch-counter/`) with a committed expected
  report, checked byte-for-byte by the test suite.
- Test suite covering the grading rules and input validation.
