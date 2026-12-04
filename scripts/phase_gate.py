"""Phase gate. Verifies a PR against live GitHub state and fails closed.

The manifest is read from the base branch (never from the PR), and its
claims are re-verified through the API.
"""
import base64
import json
import os
import re
import sys
import time

from ghapi import GateError, make_api

MANIFEST = "docs/phases/phase-status.json"
GATE_CHECK = "phase-gate"
CI_CHECK = "ci"
CLOSING = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.I)


def phase_of_title(title):
    m = re.match(r"\[Phase (\d+)\]", title or "")
    return int(m.group(1)) if m else None


def issue_phase_label(issue):
    return [l["name"] for l in issue["labels"] if l["name"].startswith("phase: ")]


def ancestors(manifest, phase):
    seen, stack = set(), [phase]
    while stack:
        for d in manifest["phases"][str(stack.pop())]["depends_on"]:
            if d not in seen:
                seen.add(d)
                stack.append(d)
    return sorted(seen)


def merged_pr_references(api, n):
    events = api(f"/issues/{n}/timeline", paginate=True)
    return [e for e in events if e.get("event") == "cross-referenced"
            and (e.get("source", {}).get("issue", {}).get("pull_request") or {}).get("merged_at")]


def wait_for_ci(api, sha, sleep=time.sleep, timeout=900, interval=20):
    waited = 0
    while True:
        runs = [r for r in api(f"/commits/{sha}/check-runs", paginate=True, key="check_runs")
                if r["name"] != GATE_CHECK]
        failed = [r["name"] for r in runs if r["status"] == "completed"
                  and r["conclusion"] not in ("success", "skipped", "neutral")]
        if failed:
            return [f"CI check failed: {', '.join(failed)}"]
        ci = [r for r in runs if r["name"] == CI_CHECK]
        if ci and all(r["status"] == "completed" for r in runs):
            return []
        if waited >= timeout:
            return [f"CI check '{CI_CHECK}' missing or not finished after {timeout}s"]
        sleep(interval)
        waited += interval


def check(api, pr_number, sleep=time.sleep, ci_timeout=900):
    errs = []
    pr = api(f"/pulls/{pr_number}")
    if pr["base"]["ref"] != "main":
        errs.append(f"PR targets '{pr['base']['ref']}', expected 'main'")

    refs = sorted(set(int(n) for n in CLOSING.findall(pr.get("body") or "")))
    if not refs:
        return errs + ["PR body has no 'Closes #N' reference"]

    try:
        raw = api(f"/contents/{MANIFEST}?ref=main")
        manifest = json.loads(base64.b64decode(raw["content"]))
        manifest["phases"]
    except (GateError, KeyError, ValueError) as e:
        return errs + [f"phase manifest missing or invalid on main: {e}"]

    for n in refs:
        try:
            issue = api(f"/issues/{n}")
        except GateError as e:
            errs.append(f"Issue #{n} not found: {e}")
            continue
        if issue.get("pull_request"):
            errs.append(f"#{n} is a pull request, not an Issue")
            continue
        phase = phase_of_title(issue["title"])
        if phase is None:
            errs.append(f"Issue #{n} title lacks a '[Phase X]' prefix")
            continue
        if str(phase) not in manifest["phases"]:
            errs.append(f"Issue #{n}: phase {phase} not in manifest")
            continue
        labels = issue_phase_label(issue)
        want = [l for l in labels if l.startswith(f"phase: {phase}-")]
        if len(labels) != 1 or len(want) != 1:
            errs.append(f"Issue #{n}: expected exactly one 'phase: {phase}-...' label, found {labels or 'none'}")
        ms = (issue.get("milestone") or {}).get("title", "")
        if not ms.startswith(f"Phase {phase}:"):
            errs.append(f"Issue #{n}: milestone '{ms or 'none'}' does not match phase {phase}")
        if issue["state"] != "open":
            errs.append(f"Issue #{n} is already closed")
        errs += verify_predecessors(api, manifest, phase)

    errs += wait_for_ci(api, pr["head"]["sha"], sleep, ci_timeout)
    return errs


def verify_predecessors(api, manifest, phase):
    errs = []
    for p in ancestors(manifest, phase):
        entry = manifest["phases"][str(p)]
        if entry["status"] != "complete" or not entry.get("completion_record"):
            errs.append(f"Phase {p} is not marked complete with a completion record in the manifest")
        if not entry["required_issues"]:
            errs.append(f"Phase {p} has no required Issues defined, cannot verify")
        for n in entry["required_issues"]:
            try:
                issue = api(f"/issues/{n}")
                if issue["state"] != "closed" or issue.get("state_reason") != "completed":
                    errs.append(f"Phase {p} required Issue #{n} is not closed as completed")
                elif not merged_pr_references(api, n):
                    errs.append(f"Phase {p} required Issue #{n} has no merged PR referencing it")
            except GateError as e:
                errs.append(f"Phase {p} required Issue #{n} unverifiable: {e}")
    return errs


def main():
    try:
        api = make_api(os.environ["GITHUB_TOKEN"], os.environ["GITHUB_REPOSITORY"])
        errs = check(api, int(os.environ["PR_NUMBER"]))
    except (GateError, KeyError, ValueError) as e:
        errs = [f"cannot verify: {e}"]
    for e in errs:
        print(f"::error::{e}")
    print("phase gate FAILED" if errs else "phase gate passed")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
