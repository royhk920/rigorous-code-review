#!/usr/bin/env python3
"""Build an evidence-graded code review report from a JSON review pack.

A review pack records one revision of supplied code: the contract each
function owes its callers, the assumptions the review depends on, a list of
claims with the evidence for or against each one, and the counterexample
probes that were tried. This tool validates the pack, grades every claim
PROVED, TESTED or UNVERIFIED from its evidence, and writes a Markdown
report a reviewer can sign, defer or refuse against.

Grades reflect only the supplied evidence. The tool runs no code from the
pack and performs no formal verification.

Python 3.10+, standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

# --- Controlled vocabularies -------------------------------------------------

ORIGINS = ("stated", "inferred")
CLAIM_KINDS = ("property", "defect")
SEVERITIES = ("critical", "high", "medium", "low")
EVIDENCE_TYPES = ("invariant", "proof", "test", "boundary")
EVIDENCE_RESULTS = ("pass", "fail", "inconclusive")
ASSUMPTION_CATEGORIES = ("input", "library", "environment", "timing", "permissions")
ASSUMPTION_STATUSES = ("verified", "unverified")
PROBE_CATEGORIES = ("null-empty", "extreme", "overflow", "error", "timing", "other")
PROBE_RESULTS = ("holds", "counterexample", "unknown", "not-applicable")
DECISIONS = ("sign", "defer", "refuse")


class PackError(ValueError):
    """The review pack is unusable; the message names the offending field."""


# --- Validation ---------------------------------------------------------------
#
# Small hand-written checks, one per record shape. Every failure raises
# PackError with a JSON-style path such as
# $.functions[0].claims[1].evidence[0].type so the author can find the field.

def _child(path: str, key: str) -> str:
    return f"{path}.{key}"


def check_text(value: object, path: str) -> str:
    if not isinstance(value, str):
        raise PackError(f"{path}: expected a string")
    if not value.strip():
        raise PackError(f"{path}: expected non-blank text")
    return value


def check_choice(value: object, path: str, options: tuple[str, ...]) -> str:
    if not isinstance(value, str):
        raise PackError(f"{path}: expected a string")
    if value not in options:
        raise PackError(f"{path}: expected one of {', '.join(options)}")
    return value


def check_object(value: object, path: str, allowed: set[str],
                 required: set[str]) -> dict:
    if not isinstance(value, dict):
        raise PackError(f"{path}: expected an object")
    for key in sorted(required - value.keys()):
        raise PackError(f"{_child(path, key)}: missing required field")
    for key in sorted(value.keys() - allowed):
        hint = " (grades are calculated from evidence)" if key == "grade" else ""
        raise PackError(f"{_child(path, key)}: unknown field{hint}")
    return value


def check_list(value: object, path: str, minimum: int) -> list:
    if not isinstance(value, list):
        raise PackError(f"{path}: expected an array")
    if len(value) < minimum:
        raise PackError(f"{path}: expected at least {minimum} item(s)")
    return value


def validate_condition(raw: object, path: str) -> dict:
    item = check_object(raw, path, {"origin", "text"}, {"origin", "text"})
    return {
        "origin": check_choice(item["origin"], _child(path, "origin"), ORIGINS),
        "text": check_text(item["text"], _child(path, "text")),
    }


def validate_evidence(raw: object, path: str) -> dict:
    item = check_object(raw, path, {"type", "result", "detail"},
                        {"type", "result", "detail"})
    return {
        "type": check_choice(item["type"], _child(path, "type"), EVIDENCE_TYPES),
        "result": check_choice(item["result"], _child(path, "result"),
                               EVIDENCE_RESULTS),
        "detail": check_text(item["detail"], _child(path, "detail")),
    }


def validate_claim(raw: object, path: str) -> dict:
    item = check_object(raw, path,
                        {"kind", "severity", "statement", "evidence", "follow_up"},
                        {"kind", "severity", "statement", "evidence"})
    claim = {
        "kind": check_choice(item["kind"], _child(path, "kind"), CLAIM_KINDS),
        "severity": check_choice(item["severity"], _child(path, "severity"),
                                 SEVERITIES),
        "statement": check_text(item["statement"], _child(path, "statement")),
        "evidence": [
            validate_evidence(entry, f"{_child(path, 'evidence')}[{i}]")
            for i, entry in enumerate(
                check_list(item["evidence"], _child(path, "evidence"), 0))
        ],
    }
    if "follow_up" in item:
        claim["follow_up"] = check_text(item["follow_up"],
                                        _child(path, "follow_up"))
    return claim


def validate_assumption(raw: object, path: str) -> dict:
    item = check_object(raw, path, {"category", "statement", "status", "basis"},
                        {"category", "statement", "status", "basis"})
    return {
        "category": check_choice(item["category"], _child(path, "category"),
                                 ASSUMPTION_CATEGORIES),
        "statement": check_text(item["statement"], _child(path, "statement")),
        "status": check_choice(item["status"], _child(path, "status"),
                               ASSUMPTION_STATUSES),
        "basis": check_text(item["basis"], _child(path, "basis")),
    }


def validate_probe(raw: object, path: str) -> dict:
    item = check_object(raw, path,
                        {"category", "case", "expected", "observed", "result"},
                        {"category", "case", "expected", "observed", "result"})
    return {
        "category": check_choice(item["category"], _child(path, "category"),
                                 PROBE_CATEGORIES),
        "case": check_text(item["case"], _child(path, "case")),
        "expected": check_text(item["expected"], _child(path, "expected")),
        "observed": check_text(item["observed"], _child(path, "observed")),
        "result": check_choice(item["result"], _child(path, "result"),
                               PROBE_RESULTS),
    }


def validate_function(raw: object, path: str) -> dict:
    fields = {"name", "location", "source", "requires", "ensures", "claims",
              "assumptions", "probes"}
    item = check_object(raw, path, fields,
                        {"name", "location", "requires", "ensures", "claims"})
    function = {
        "name": check_text(item["name"], _child(path, "name")),
        "location": check_text(item["location"], _child(path, "location")),
        "requires": [
            validate_condition(entry, f"{_child(path, 'requires')}[{i}]")
            for i, entry in enumerate(
                check_list(item["requires"], _child(path, "requires"), 1))
        ],
        "ensures": [
            validate_condition(entry, f"{_child(path, 'ensures')}[{i}]")
            for i, entry in enumerate(
                check_list(item["ensures"], _child(path, "ensures"), 1))
        ],
        "claims": [
            validate_claim(entry, f"{_child(path, 'claims')}[{i}]")
            for i, entry in enumerate(
                check_list(item["claims"], _child(path, "claims"), 1))
        ],
        "assumptions": [
            validate_assumption(entry, f"{_child(path, 'assumptions')}[{i}]")
            for i, entry in enumerate(item.get("assumptions", []))
        ],
        "probes": [
            validate_probe(entry, f"{_child(path, 'probes')}[{i}]")
            for i, entry in enumerate(item.get("probes", []))
        ],
    }
    if "source" in item:
        lines = check_list(item["source"], _child(path, "source"), 1)
        function["source"] = [
            check_text(line, f"{_child(path, 'source')}[{i}]")
            for i, line in enumerate(lines)
        ]
    return function


def validate_pack(raw: object) -> dict:
    item = check_object(raw, "$",
                        {"title", "revision", "scope", "functions",
                         "recommendation", "decision"},
                        {"title", "revision", "scope", "functions"})
    pack = {
        "title": check_text(item["title"], "$.title"),
        "revision": check_text(item["revision"], "$.revision"),
        "scope": check_text(item["scope"], "$.scope"),
        "functions": [
            validate_function(entry, f"$.functions[{i}]")
            for i, entry in enumerate(
                check_list(item["functions"], "$.functions", 1))
        ],
    }
    if "recommendation" in item:
        pack["recommendation"] = check_text(item["recommendation"],
                                            "$.recommendation")
    if "decision" in item:
        raw_decision = check_object(item["decision"], "$.decision",
                                    {"outcome", "reviewer", "rationale",
                                     "reopen_when"},
                                    {"outcome", "reviewer", "rationale",
                                     "reopen_when"})
        pack["decision"] = {
            "outcome": check_choice(raw_decision["outcome"],
                                    "$.decision.outcome", DECISIONS),
            "reviewer": check_text(raw_decision["reviewer"],
                                   "$.decision.reviewer"),
            "rationale": check_text(raw_decision["rationale"],
                                    "$.decision.rationale"),
            "reopen_when": check_text(raw_decision["reopen_when"],
                                      "$.decision.reopen_when"),
        }
    return pack


def load_pack(source: str) -> dict:
    """Read and validate a pack from a file path, or '-' for standard input."""
    try:
        if source == "-":
            raw_bytes = sys.stdin.buffer.read()
            origin = "standard input"
        else:
            raw_bytes = Path(source).read_bytes()
            origin = source
    except OSError as exc:
        raise PackError(f"cannot read {source}: {exc.strerror or exc}") from None
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PackError(
            f"{origin}: invalid UTF-8 at byte {exc.start}") from None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PackError(
            f"{origin}: malformed JSON at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}") from None
    return validate_pack(parsed)


# --- Grading ------------------------------------------------------------------
#
# Rules, applied in order, independently of severity. "Pass" means the entry
# supports the claim exactly as worded, including claims that state a defect.

STRONG_EVIDENCE = frozenset({"invariant", "proof"})
EMPIRICAL_EVIDENCE = frozenset({"test", "boundary"})


class Grade:
    def __init__(self, name: str, reason: str, failed: bool, conflict: bool):
        self.name = name
        self.reason = reason
        self.failed = failed
        self.conflict = conflict


def grade_claim(evidence: list[dict]) -> Grade:
    passing = {entry["type"] for entry in evidence if entry["result"] == "pass"}
    failed = any(entry["result"] == "fail" for entry in evidence)
    if passing & STRONG_EVIDENCE:
        name, reason = "Proved", "Passing invariant or proof"
    elif passing & EMPIRICAL_EVIDENCE:
        name, reason = "Tested", "Passing test or boundary case"
    elif evidence:
        name, reason = "Unverified", "No passing entry"
    else:
        name, reason = "Unverified", "No evidence"
    conflict = bool(passing) and failed
    if conflict:
        reason += " (conflicting evidence)"
    return Grade(name, reason, failed, conflict)


# --- Markdown rendering ---------------------------------------------------------

_CONTROL_CHARS = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")
_MARKUP_CHARS = re.compile(r"[|\\`*\[\]~#]")
_EDGE_UNDERSCORE = re.compile(r"(?<!\w)_|_(?!\w)")


def _visible(text: str) -> str:
    """Normalise line endings and make control characters printable."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return _CONTROL_CHARS.sub(lambda m: f"\\u{ord(m[0]):04x}", text)


def md(text: str) -> str:
    """Escape prose so it stays inside one Markdown line or table cell."""
    text = _MARKUP_CHARS.sub(r"\\\g<0>", _visible(text))
    text = _EDGE_UNDERSCORE.sub(r"\\_", text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text.replace("\t", "    ").replace("\n", "<br>")


def _table(lines: list[str], header: tuple[str, ...],
           rows: list[tuple[str, ...]]) -> None:
    if not rows:
        lines.extend(["None.", ""])
        return
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for row in rows:
        lines.append("| " + " | ".join(md(cell) for cell in row) + " |")
    lines.append("")


def _ids(function: dict, prefix: str, key: str, letter: str):
    for index, item in enumerate(function[key], 1):
        yield f"{prefix}.{letter}{index}", item


def _function_section(lines: list[str], prefix: str, function: dict,
                      grades: dict[str, Grade]) -> None:
    lines += [f"## {prefix} / {md(function['name'])}", "",
              f"**Location** {md(function['location'])}", ""]
    if "source" in function:
        code = _visible("\n".join(function["source"]))
        longest = max((len(run) for run in re.findall(r"`+", code)), default=0)
        fence = "`" * max(3, longest + 1)
        lines += ["### Supplied excerpt", "", fence, code, fence, ""]
    lines += ["### Contract", ""]
    _table(lines, ("ID", "Term", "Origin", "Condition"),
           [(key, term, entry["origin"], entry["text"])
            for term, letter in (("requires", "R"), ("ensures", "E"))
            for key, entry in _ids(function, prefix, term, letter)])
    lines += ["### Claims", ""]
    _table(lines, ("ID", "Kind", "Severity", "Grade", "Statement"),
           [(key, claim["kind"], claim["severity"], grades[key].name,
             claim["statement"])
            for key, claim in _ids(function, prefix, "claims", "C")])
    lines += ["### Evidence and grading", ""]
    for key, claim in _ids(function, prefix, "claims", "C"):
        grade = grades[key]
        lines += [f"**{key} / {grade.name}** - {grade.reason}.", ""]
        for entry in claim["evidence"]:
            lines.append(
                f"- **{entry['type']} / {entry['result']}** - "
                f"{md(entry['detail'])}")
        if "follow_up" in claim:
            lines.append(f"- **Follow-up** - {md(claim['follow_up'])}")
        if lines[-1]:
            lines.append("")
    lines += ["### Assumption inventory", ""]
    _table(lines, ("ID", "Category", "Status", "Assumption",
                   "Basis or missing check"),
           [(key, entry["category"], entry["status"], entry["statement"],
             entry["basis"])
            for key, entry in _ids(function, prefix, "assumptions", "A")])
    lines += ["### Counterexample probes", ""]
    _table(lines, ("ID", "Category", "Case", "Expected", "Observed or reason",
                   "Result"),
           [(key, entry["category"], entry["case"], entry["expected"],
             entry["observed"], entry["result"])
            for key, entry in _ids(function, prefix, "probes", "P")])


def render_report(pack: dict) -> str:
    functions = [(f"F{i}", fn) for i, fn in enumerate(pack["functions"], 1)]
    claims: dict[str, dict] = {}
    grades: dict[str, Grade] = {}
    assumptions: dict[str, dict] = {}
    probes: dict[str, dict] = {}
    for prefix, function in functions:
        for key, claim in _ids(function, prefix, "claims", "C"):
            claims[key] = claim
            grades[key] = grade_claim(claim["evidence"])
        for key, entry in _ids(function, prefix, "assumptions", "A"):
            assumptions[key] = entry
        for key, entry in _ids(function, prefix, "probes", "P"):
            probes[key] = entry

    tallies = {name: sum(1 for g in grades.values() if g.name == name)
               for name in ("Proved", "Tested", "Unverified")}
    unfulfilled = [key for key, claim in claims.items() if not claim["evidence"]]
    open_assumptions = [key for key, entry in assumptions.items()
                        if entry["status"] == "unverified"]

    lines = [
        "# Verified code review", "",
        f"**Review** {md(pack['title'])}", "",
        f"**Revision** {md(pack['revision'])}", "",
        f"**Scope** {md(pack['scope'])}", "",
        "> Grades reflect supplied evidence for each statement. "
        "A supported defect is a finding.",
        "> Resolve contradictions before signing. "
        "No code was run or formally verified here.", "",
        "## Summary", "",
    ]
    _table(lines, ("Measure", "Count"), [
        ("Functions", str(len(functions))),
        ("Claims", str(len(claims))),
        ("Proved", str(tallies["Proved"])),
        ("Tested", str(tallies["Tested"])),
        ("Unverified", str(tallies["Unverified"])),
        ("Unfulfilled obligations", str(len(unfulfilled))),
        ("Unverified assumptions", str(len(open_assumptions))),
    ])
    flag_groups = [
        ("Defect claims",
         [k for k, c in claims.items() if c["kind"] == "defect"]),
        ("Failed evidence",
         [k for k, g in grades.items() if g.failed]),
        ("Conflicting evidence",
         [k for k, g in grades.items() if g.conflict]),
        ("Counterexamples",
         [k for k, p in probes.items() if p["result"] == "counterexample"]),
        ("Unknown probe results",
         [k for k, p in probes.items() if p["result"] == "unknown"]),
    ]
    for label, keys in flag_groups:
        lines.append(f"- **{label}** - {', '.join(keys) or 'None'}")
    lines.append("")
    for prefix, function in functions:
        _function_section(lines, prefix, function, grades)
    lines += ["## Unfulfilled obligations", ""]
    lines += [f"- **{key}** - {md(claims[key]['statement'])}"
              for key in unfulfilled] or ["None."]
    lines += ["", "## Unverified assumptions", ""]
    lines += [f"- **{key}** - {md(assumptions[key]['statement'])} / "
              f"{md(assumptions[key]['basis'])}"
              for key in open_assumptions] or ["None."]
    lines += ["", "## Sign-off", ""]
    if "recommendation" in pack:
        lines += [f"**Recommendation** {md(pack['recommendation'])}", ""]
    if "decision" in pack:
        decision = pack["decision"]
        for label, field in (("Reviewer", "reviewer"), ("Decision", "outcome"),
                             ("Rationale", "rationale"),
                             ("Reopen when", "reopen_when")):
            lines.append(f"- **{label}** - {md(decision[field])}")
    else:
        lines.append("Pending reviewer decision.")
    return "\n".join(lines) + "\n"


# --- Command line ---------------------------------------------------------------

INPUT_HELP = """\
input format (JSON object):
  title, revision, scope        non-blank strings describing the review
  functions[]                    at least one function, each with:
    name, location               non-blank strings
    source[]                     optional excerpt, one string per line
    requires[], ensures[]        {origin: stated|inferred, text}
    claims[]                     {kind: property|defect,
                                  severity: critical|high|medium|low,
                                  statement, evidence[], follow_up?}
      evidence[]                 {type: invariant|proof|test|boundary,
                                  result: pass|fail|inconclusive, detail}
    assumptions[]                {category, statement,
                                  status: verified|unverified, basis}
    probes[]                     {category, case, expected, observed,
                                  result: holds|counterexample|unknown|
                                          not-applicable}
  recommendation                 optional string
  decision                       optional {outcome: sign|defer|refuse,
                                  reviewer, rationale, reopen_when}
Grades are calculated from evidence; do not put a grade in the input.
See examples/batch-counter/input.json for a complete pack."""


def _write_output(destination: Path, data: bytes) -> None:
    """Write via a sibling temp file so a failure cannot truncate a report."""
    handle, temp_name = tempfile.mkstemp(dir=destination.parent,
                                         prefix=destination.name + ".")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        os.replace(temp_name, destination)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rigorous_review.py",
        description="Grade the claims in a JSON code-review pack and write "
                    "a Markdown report (PROVED / TESTED / UNVERIFIED).",
        epilog=INPUT_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input",
                        help="UTF-8 JSON review pack, or - for standard input")
    parser.add_argument("-o", "--output", type=Path,
                        help="write the report to this file "
                             "(default: standard output)")
    args = parser.parse_args(argv)
    try:
        pack = load_pack(args.input)
        data = render_report(pack).encode("utf-8")
        if args.output is None:
            sys.stdout.buffer.write(data)
            sys.stdout.buffer.flush()
        else:
            if args.input != "-" and args.output.exists() and \
                    Path(args.input).samefile(args.output):
                raise PackError(
                    "output: choose a path different from the input file")
            _write_output(args.output, data)
    except (PackError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
