# Contributing

Thanks for helping improve Rigorous Code Review. The project is small on
purpose: one CLI file, the standard library only, and a test suite that
pins the report format.

## Ground rules

- **Standard library only.** New dependencies will not be accepted; the
  tool's promise is "clone and run".
- **Python 3.10+.** Code must run on 3.10, 3.11 and 3.12 (CI checks all
  three).
- **The report format is a contract.** If a change alters any generated
  Markdown, regenerate the worked example and explain the change in the
  pull request:

  ```sh
  python3 rigorous_review.py examples/batch-counter/input.json \
    -o examples/batch-counter/expected-report.md
  ```

- **Grades come from evidence.** Please do not add options that let a
  pack assert its own grades; that is the one shortcut this tool exists
  to prevent.

## Workflow

1. Open an issue first for anything bigger than a typo fix, so the
   approach can be agreed before you spend time on it.
2. Fork, branch, and make the change with tests.
3. Run the suite before opening the pull request:

   ```sh
   python3 -m pip install pytest
   python3 -m pytest tests/ -q
   ```

4. In the pull request, describe what changed, which report sections are
   affected, and paste the test output.

## Good first contributions

- New worked examples under `examples/` (an `input.json` plus the report
  the CLI generates from it, byte-for-byte).
- Clearer validation error messages — keep the JSON field path in them.
- Documentation fixes, especially where the method is easy to misread.

By contributing you agree that your contribution is licensed under the
MIT licence in [LICENSE](LICENSE).
