# Verified code review

**Review** Can the batch counter return a count that is not a count?

**Revision** packing-helper r1 / synthetic review

**Scope** Supplied Python helper (four lines), a caller note describing a signed stock-adjustment feed, and review notes S2-S4. Observations in this teaching example are synthetic.

> Grades reflect supplied evidence for each statement. A supported defect is a finding.
> Resolve contradictions before signing. No code was run or formally verified here.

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

## F1 / batches

**Location** packing/batches.py, lines 1-4

### Supplied excerpt

```
def batches(total_items, per_batch):
    if per_batch <= 0:
        raise ValueError("per_batch must be positive")
    return -(-total_items // per_batch)
```

### Contract

| ID | Term | Origin | Condition |
| --- | --- | --- | --- |
| F1.R1 | requires | stated | per_batch is the number of items one batch holds. Callers pass a positive per_batch; a nonpositive value is a caller error the function must reject. |
| F1.R2 | requires | inferred | total_items comes from a signed stock-adjustment feed, so its range is set by the feed, not by this function. No bound on it is stated in the caller note. |
| F1.E1 | ensures | stated | Raise ValueError when per_batch &lt;= 0. |
| F1.E2 | ensures | stated | Return the number of batches needed to move total_items items. A batch count is a whole number and never negative. |
| F1.E3 | ensures | inferred | For a nonnegative total the count is the smallest whose capacity covers the items. This follows from the words "batches needed" in the caller note. |

### Claims

| ID | Kind | Severity | Grade | Statement |
| --- | --- | --- | --- | --- |
| F1.C1 | property | medium | Proved | E1. Every call with per_batch &lt;= 0 raises ValueError before any division. |
| F1.C2 | property | low | Proved | E2. Zero items need zero batches for every valid per_batch. |
| F1.C3 | property | medium | Tested | E3. The supplied ordinary cases agree with hand calculation: (20, 10) gives 2, (21, 10) gives 3 and (19, 10) gives 2. |
| F1.C4 | property | high | Proved | E3. For total_items &gt;= 0 and per_batch &gt;= 1 the result is the smallest batch count whose capacity covers the items. |
| F1.C5 | property | high | Unverified | E2. The result is never negative when per_batch &gt;= 1. |
| F1.C6 | defect | high | Proved | E2. batches(-5, 3) returns -1, a negative batch count. |
| F1.C7 | property | medium | Unverified | The adjustment feed never emits a negative total_items. |
| F1.C8 | property | low | Unverified | A repeated call with the same arguments returns the same result. |

### Evidence and grading

**F1.C1 / Proved** - Passing invariant or proof.

- **proof / pass** - Line 2 tests per_batch &lt;= 0 and line 3 raises on that branch. The return expression on line 4 is unreachable when the guard holds.

**F1.C2 / Proved** - Passing invariant or proof.

- **proof / pass** - With total_items = 0 the return expression is -(-0 // per_batch) = -(0) = 0 for any per_batch &gt;= 1.

**F1.C3 / Tested** - Passing test or boundary case.

- **test / pass** - Review note S2 records the three calls run against revision r1 with exactly the listed results.

**F1.C4 / Proved** - Passing invariant or proof.

- **proof / pass** - Python floor division gives -total_items // per_batch = -ceil(total_items / per_batch) for per_batch &gt; 0, so the outer negation returns the ceiling, which is exactly the smallest covering count.

**F1.C5 / Unverified** - No passing entry.

- **boundary / fail** - Hand trace at total_items = -5, per_batch = 3: -(-5) is 5, 5 // 3 is 1, and the outer negation returns -1.
- **Follow-up** - Decide the non-positive-total rule with the feed owner, then add evidence for it.

**F1.C6 / Proved** - Passing invariant or proof.

- **proof / pass** - Line 2 passes because per_batch = 3. Line 4 computes -(-(-5) // 3) = -(5 // 3) = -1. A count of batches cannot be negative, so this value breaks the stated result contract E2.
- **Follow-up** - Return 0 or raise for total_items &lt; 0, and re-check C5 on the new revision.

**F1.C7 / Unverified** - No evidence.

- **Follow-up** - Feed owner to supply the signed range of an adjustment row.

**F1.C8 / Unverified** - No passing entry.

- **test / inconclusive** - Review note S3 says the helper was called twice during a demo but records neither the arguments nor the results, so it cannot settle repeatability.
- **Follow-up** - Supply a repeat-call trace, or an argument that the function reads no shared state.

### Assumption inventory

| ID | Category | Status | Assumption | Basis or missing check |
| --- | --- | --- | --- | --- |
| F1.A1 | input | unverified | The adjustment feed can emit a negative total_items for returned stock. | The feed schema was not supplied. C7 tracks the missing range statement. |
| F1.A2 | environment | verified | Python integer division floors toward negative infinity, and integers have arbitrary precision. | Language semantics recorded in the supplied reference note S4. The traces in C4 and C6 rely on both facts. |
| F1.A3 | timing | unverified | No caller changes the arguments between the guard and the return. | Caller code was not supplied; only the helper excerpt was reviewed. |

### Counterexample probes

| ID | Category | Case | Expected | Observed or reason | Result |
| --- | --- | --- | --- | --- | --- |
| F1.P1 | null-empty | total_items = 0 with per_batch = 1 | 0 batches | Hand trace in C2 gives 0. | holds |
| F1.P2 | extreme | total_items = 1000000000000 with per_batch = 1 | 1000000000000 batches | Hand trace: -(-1000000000000 // 1) = 1000000000000. Python integers do not overflow at this size. | holds |
| F1.P3 | overflow | total_items near a fixed machine-word limit | No wraparound | Python integers have arbitrary precision, so there is no fixed-width wraparound case to trace. | not-applicable |
| F1.P4 | error | per_batch = 0 and per_batch = -2 | ValueError before division | Hand trace selects the raise on line 3 for both values. See C1. | holds |
| F1.P5 | other | total_items = -5 with per_batch = 3 | 0 batches, because there is nothing to move | The function returns -1. See C6. | counterexample |
| F1.P6 | timing | Two calls interleaved with a feed update | Each result matches its own arguments | No caller trace was supplied, and the excerpt alone cannot show how the feed updates between calls. | unknown |

## Unfulfilled obligations

- **F1.C7** - The adjustment feed never emits a negative total_items.

## Unverified assumptions

- **F1.A1** - The adjustment feed can emit a negative total_items for returned stock. / The feed schema was not supplied. C7 tracks the missing range statement.
- **F1.A3** - No caller changes the arguments between the guard and the return. / Caller code was not supplied; only the helper excerpt was reviewed.

## Sign-off

**Recommendation** Do not merge until the negative-total case is decided and guarded. The nonnegative behaviour in C1-C4 can be re-graded quickly on the next revision.

- **Reviewer** - Example reviewer
- **Decision** - refuse
- **Rationale** - C6 proves a negative batch count inside the stated result contract, and C5 records the failing trace. C4 covers nonnegative totals only. Whether the feed can emit a negative total is still open under C7 and A1.
- **Reopen when** - The author guards the negative-total case (return 0 or raise), supplies the feed range for C7, and adds boundary evidence at -1, 0 and 1 on the new revision.
