"""Tests for rigorous_review.py. Standard library + pytest only."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import rigorous_review as rr  # noqa: E402

EXAMPLE_DIR = ROOT / "examples" / "batch-counter"
EXAMPLE_INPUT = EXAMPLE_DIR / "input.json"
EXAMPLE_REPORT = EXAMPLE_DIR / "expected-report.md"


def evidence(type_, result):
    return {"type": type_, "result": result, "detail": "noted"}


def minimal_pack(**overrides):
    pack = {
        "title": "A small review",
        "revision": "r1",
        "scope": "One function",
        "functions": [{
            "name": "f",
            "location": "f.py line 1",
            "requires": [{"origin": "stated", "text": "x is an int."}],
            "ensures": [{"origin": "stated", "text": "Returns an int."}],
            "claims": [{
                "kind": "property",
                "severity": "low",
                "statement": "It works.",
                "evidence": [],
            }],
        }],
    }
    pack.update(overrides)
    return pack


# --- Grading rules -----------------------------------------------------------

@pytest.mark.parametrize("type_", ["invariant", "proof"])
def test_passing_strong_evidence_proves(type_):
    grade = rr.grade_claim([evidence(type_, "pass")])
    assert grade.name == "Proved"
    assert grade.reason == "Passing invariant or proof"
    assert not grade.failed and not grade.conflict


@pytest.mark.parametrize("type_", ["test", "boundary"])
def test_passing_empirical_evidence_tests(type_):
    grade = rr.grade_claim([evidence(type_, "pass")])
    assert grade.name == "Tested"
    assert grade.reason == "Passing test or boundary case"


def test_strong_pass_beats_empirical_pass():
    grade = rr.grade_claim([evidence("test", "pass"),
                            evidence("proof", "pass")])
    assert grade.name == "Proved"


def test_empty_evidence_is_unverified_with_no_evidence_reason():
    grade = rr.grade_claim([])
    assert grade.name == "Unverified"
    assert grade.reason == "No evidence"
    assert not grade.failed and not grade.conflict


def test_failing_evidence_only_is_unverified_and_flagged():
    grade = rr.grade_claim([evidence("boundary", "fail")])
    assert grade.name == "Unverified"
    assert grade.reason == "No passing entry"
    assert grade.failed and not grade.conflict


def test_inconclusive_evidence_only_is_unverified():
    grade = rr.grade_claim([evidence("test", "inconclusive")])
    assert grade.name == "Unverified"
    assert grade.reason == "No passing entry"
    assert not grade.failed


def test_pass_and_fail_is_a_conflict_but_keeps_the_grade():
    grade = rr.grade_claim([evidence("proof", "pass"),
                            evidence("test", "fail")])
    assert grade.name == "Proved"
    assert grade.failed and grade.conflict
    assert grade.reason.endswith("(conflicting evidence)")


# --- Validation ---------------------------------------------------------------

def test_minimal_pack_validates_and_renders_pending_signoff():
    report = rr.render_report(rr.validate_pack(minimal_pack()))
    assert "## Summary" in report
    assert "| Claims | 1 |" in report
    assert "| Unverified | 1 |" in report
    assert report.rstrip().endswith("Pending reviewer decision.")


def test_grade_field_in_input_is_rejected():
    pack = minimal_pack()
    pack["functions"][0]["claims"][0]["grade"] = "Proved"
    with pytest.raises(rr.PackError) as caught:
        rr.validate_pack(pack)
    assert "$.functions[0].claims[0].grade" in str(caught.value)


def test_bad_evidence_type_names_the_field_path():
    pack = minimal_pack()
    pack["functions"][0]["claims"][0]["evidence"] = [evidence("guess", "pass")]
    with pytest.raises(rr.PackError) as caught:
        rr.validate_pack(pack)
    message = str(caught.value)
    assert "$.functions[0].claims[0].evidence[0].type" in message
    assert "invariant, proof, test, boundary" in message


def test_missing_required_field_is_named():
    pack = minimal_pack()
    del pack["revision"]
    with pytest.raises(rr.PackError) as caught:
        rr.validate_pack(pack)
    assert str(caught.value) == "$.revision: missing required field"


def test_blank_text_is_rejected():
    pack = minimal_pack(title="   ")
    with pytest.raises(rr.PackError, match="non-blank"):
        rr.validate_pack(pack)


def test_empty_functions_list_is_rejected():
    with pytest.raises(rr.PackError, match="at least 1"):
        rr.validate_pack(minimal_pack(functions=[]))


def test_missing_assumptions_and_probes_default_to_empty():
    report = rr.render_report(rr.validate_pack(minimal_pack()))
    assert "### Assumption inventory\n\nNone." in report
    assert "### Counterexample probes\n\nNone." in report


def test_markdown_escaping_keeps_pipes_and_markup_inside_cells():
    pack = minimal_pack()
    pack["functions"][0]["claims"][0]["statement"] = "a | b < c *d*"
    report = rr.render_report(rr.validate_pack(pack))
    assert r"a \| b &lt; c \*d\*" in report


# --- The worked example, end to end -------------------------------------------

def test_example_report_matches_expected_byte_for_byte():
    pack = rr.load_pack(str(EXAMPLE_INPUT))
    produced = rr.render_report(pack).encode("utf-8")
    assert produced == EXAMPLE_REPORT.read_bytes()


def test_example_summary_counts():
    report = EXAMPLE_REPORT.read_text(encoding="utf-8")
    for row in ("| Functions | 1 |", "| Claims | 8 |", "| Proved | 4 |",
                "| Tested | 1 |", "| Unverified | 3 |",
                "| Unfulfilled obligations | 1 |",
                "| Unverified assumptions | 2 |"):
        assert row in report
    assert "- **Defect claims** - F1.C6" in report
    assert "- **Failed evidence** - F1.C5" in report


def run_cli(*args, stdin=None):
    return subprocess.run(
        [sys.executable, str(ROOT / "rigorous_review.py"), *args],
        input=stdin, capture_output=True, timeout=60)


def test_cli_writes_the_example_report_to_stdout():
    result = run_cli(str(EXAMPLE_INPUT))
    assert result.returncode == 0
    assert result.stdout == EXAMPLE_REPORT.read_bytes()


def test_cli_reads_a_pack_from_stdin():
    result = run_cli("-", stdin=EXAMPLE_INPUT.read_bytes())
    assert result.returncode == 0
    assert result.stdout == EXAMPLE_REPORT.read_bytes()


def test_cli_help_exits_zero_and_documents_the_format():
    result = run_cli("--help")
    assert result.returncode == 0
    assert b"input format" in result.stdout
    assert b"evidence[]" in result.stdout


def test_cli_missing_file_is_a_clear_error():
    result = run_cli("no-such-pack.json")
    assert result.returncode == 2
    assert result.stderr.startswith(b"error: cannot read no-such-pack.json")


def test_cli_malformed_json_is_a_clear_error(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    result = run_cli(str(bad))
    assert result.returncode == 2
    assert b"malformed JSON at line 1" in result.stderr


def test_cli_output_file_matches_expected(tmp_path):
    out = tmp_path / "report.md"
    result = run_cli(str(EXAMPLE_INPUT), "-o", str(out))
    assert result.returncode == 0
    assert out.read_bytes() == EXAMPLE_REPORT.read_bytes()


def test_cli_refuses_to_overwrite_its_input(tmp_path):
    copy = tmp_path / "pack.json"
    copy.write_bytes(EXAMPLE_INPUT.read_bytes())
    result = run_cli(str(copy), "-o", str(copy))
    assert result.returncode == 2
    assert b"different from the input" in result.stderr
    assert copy.read_bytes() == EXAMPLE_INPUT.read_bytes()


def test_cli_rejects_a_pack_with_a_bad_enum(tmp_path):
    pack = json.loads(EXAMPLE_INPUT.read_text(encoding="utf-8"))
    pack["functions"][0]["claims"][0]["severity"] = "blocker"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(pack), encoding="utf-8")
    result = run_cli(str(bad))
    assert result.returncode == 2
    assert b"$.functions[0].claims[0].severity" in result.stderr
