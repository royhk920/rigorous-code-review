# Rigorous Code Review (open-source CLI)

**Grade every claim by its evidence.**

A small, dependency-free Python CLI that turns a structured review pack
into a Markdown code review report. Every claim in the review is graded
**PROVED**, **TESTED** or **UNVERIFIED** from the evidence recorded for it,
so a reviewer can see exactly which promises are backed by an argument,
which are backed by observed cases, and which have never been checked at
all — before signing anything.

The tool validates and formats a review pack. It does not run the code
under review, fetch anything, or decide the outcome: the grades describe
the supplied evidence, and the sign-off belongs to the reviewer.

## Try it in one minute

You need Python 3.10 or newer. There is nothing to install — the CLI
uses only the standard library.

```sh
git clone https://github.com/royhk920/rigorous-code-review.git
cd rigorous-code-review
python3 rigorous_review.py examples/batch-counter/input.json
```

That prints a full evidence-graded report for the worked example:
8 claims graded 4 PROVED, 1 TESTED and 3 UNVERIFIED, with the defect
and its counterexample called out. To write your own review, copy the example pack, edit it, and render it the same way — the pack format is
summarised in `python3 rigorous_review.py --help`.

Want the report generated in CI? See
[`examples/github-actions/`](examples/github-actions/) for a
copy-and-adapt workflow.

## The five steps

The report follows a five-step review method:

| Step | Question | What gets recorded |
| --- | --- | --- |
| 1. Extract contracts | What does each caller owe, and what does the function promise on every exit? | Requires and ensures, each marked `stated` or `inferred` |
| 2. Inventory assumptions | Which facts about input, libraries, environment, timing or permissions must hold? | Each dependency, its status, and the check that would settle it |
| 3. Set proof obligations | What would let another developer check this statement? | One falsifiable claim per property or defect, with its evidence (or an empty evidence list) |
| 4. Hunt counterexamples | Which smallest value, failure or ordering could break the promise? | Probes: case, expected, observed, result |
| 5. Grade and decide | How strong is the evidence, and what happens if the promise fails? | A grade and a severity per claim, open lists, and a scoped sign / defer / refuse decision |

Grading rules, applied in order and independently of severity:

| First matching evidence | Grade |
| --- | --- |
| Passing `invariant` or `proof` | **PROVED** within the stated model |
| Passing `test` or `boundary` | **TESTED** for the recorded cases |
| No passing evidence | **UNVERIFIED** |

A claim whose evidence both passes and fails is graded by its strongest
support and flagged as conflicting. A claim with an empty evidence list is
listed under **Unfulfilled obligations**; every `unverified` assumption is
listed under **Unverified assumptions**. Read those lists before signing.

## Install

Nothing to install. You need Python 3.10 or newer; the CLI and the tests
use only the Python standard library.

```sh
git clone https://github.com/royhk920/rigorous-code-review.git
cd rigorous-code-review
```

## Usage

Write a review pack as JSON (format summary: `python3 rigorous_review.py --help`),
then render it:

```sh
# Print the report to standard output
python3 rigorous_review.py examples/batch-counter/input.json

# Or write it to a file
python3 rigorous_review.py examples/batch-counter/input.json -o report.md

# A pack can also be piped in
cat examples/batch-counter/input.json | python3 rigorous_review.py -
```

Invalid input exits with code 2 and names the offending field, for example:

```text
error: $.functions[0].claims[0].evidence[0].type: expected one of invariant, proof, test, boundary
```

Grades are calculated from evidence — do not put a `grade` in the input;
the tool rejects it.

## Worked example

[`examples/batch-counter/`](examples/batch-counter/) reviews a four-line
Python helper that counts how many batches are needed to move a number of
items fed by a signed stock-adjustment feed. The nonnegative cases hold up
well. A hand trace at a negative total does not: the helper returns `-1`,
a negative batch count, and that defect decides the review. (Observations
in this teaching example are synthetic.)

The summary of the generated report:

```markdown
## Summary

| Measure | Count |
| --- | --- |
| Functions | 1 |
| Claims | 8 |
| Proved | 4 |
| Tested | 1 |
| Unverified | 3 |
| Unfulfilled obligations | 1 |
| Unverified assumptions | 2 |

- **Defect claims** - F1.C6
- **Failed evidence** - F1.C5
- **Conflicting evidence** - None
- **Counterexamples** - F1.P5
- **Unknown probe results** - F1.P6
```

Run it yourself and compare with the committed report:

```sh
python3 rigorous_review.py examples/batch-counter/input.json \
  | diff - examples/batch-counter/expected-report.md && echo MATCH
```

## Tests

```sh
python3 -m pip install pytest
python3 -m pytest tests/ -q
```

The suite covers the grading rules, the input validation and error
messages, and checks the worked example's report byte-for-byte.

## How this differs from the Pro skill

This repository is the free, standalone CLI: the five-step method core,
the pack format and the report generator. The Pro skill version adds the
guided review workflow for AI coding assistants — the full method
playbook, severity and grading guide, reviewer checklist and three
worked reviews — and is available at
<https://www.agensi.io/skills/rigorous-verified-code-review-pro>.

## Scope and boundaries

The method borrows reasoning techniques from formal verification. It does
not perform formal verification, and a grade is only as sound as the
evidence and arguments supplied for it. The tool checks the structure of
a pack and applies the grading rules; it cannot tell whether an argument
labelled as a proof is actually sound, and it cannot authorise a release.

## Roadmap

- A JSON Schema export of the pack format for editor integration.
- A `--check` mode that fails CI when a pack contains unfulfilled
  obligations or unverified assumptions.
- More worked examples (concurrency, parsing, generated code).
- Optional HTML output.

## Licence

MIT — see [LICENSE](LICENSE).

## Creator

Created by Roy Yuen — <https://r-ai.uk> · roy@r-ai.uk
