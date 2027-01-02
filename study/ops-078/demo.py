"""Compare two fictional pipeline reports. No CI, AWS or network access."""

from dataclasses import dataclass, replace
import re


@dataclass(frozen=True)
class Report:
    revision: str
    passed_tests: tuple
    failed: int
    verdict: str
    asks_for_approval: bool


def compare(old, new):
    if not old.revision or old.revision != new.revision:
        return "INCONCLUSIVE - run the same commit"
    if not old.passed_tests or sorted(old.passed_tests) != sorted(new.passed_tests):
        return "HOLD - compare test identities"
    if old.failed != 0 or new.failed != 0:
        return "HOLD - tests failed"
    if old.verdict != new.verdict:
        return "HOLD - check the analysis settings"
    if new.verdict != "OK":
        if new.asks_for_approval or old.asks_for_approval:
            return "DEFECT - a rejected or unknown verdict reached approval"
        return "EXPECTED BLOCK - neither pipeline can promote"
    if not (old.asks_for_approval and new.asks_for_approval):
        return "HOLD - the passing path did not reach both approval steps"
    return "PARITY - eligible for the separate release review"


def release(report, tested, candidate, *, approved, trusted, writers):
    if not (report.passed_tests and report.failed == 0 and report.verdict == "OK"
            and report.asks_for_approval and approved and trusted):
        return "BLOCK - check evidence, approval and job identity"
    if writers != ("actions",):
        return "BLOCK - check who owns deployment"
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", tested) or tested != candidate:
        return "BLOCK - verify the tested image digest"
    return "ELIGIBLE - confirm the running digest after deployment"


def main():
    tests = tuple(f"case-{n}" for n in range(126))
    jenkins = Report("r42", tests, 0, "ERROR", False)
    actions = replace(jenkins, asks_for_approval=True)
    print("Broken migration:", compare(jenkins, actions))
    fixed = replace(actions, asks_for_approval=False)
    print("Same rejected code:", compare(jenkins, fixed))
    passed = replace(fixed, revision="r43", verdict="OK", asks_for_approval=True)
    print("New passing commit:", compare(passed, replace(passed)))
    digest = "sha256:" + "a" * 64
    other = "sha256:" + "b" * 64
    for candidate in (other, digest):
        print(release(passed, digest, candidate, approved=True,
                      trusted=True, writers=("actions",)))


if __name__ == "__main__":
    main()
