"""Apply the deterministic phase label from the '[Phase X]' title prefix and flag missing semantic labels."""
import os
import re
import sys
from urllib.parse import quote

from ghapi import GateError, make_api

PHASES = {0: "0-discovery", 1: "1-research", 2: "2-feasibility", 3: "3-foundation", 4: "4-evidence",
          5: "5-decision-engine", 6: "6-confidence", 7: "7-audit-trail", 8: "8-feedback",
          9: "9-frontend", 10: "10-validation", 11: "11-submission"}
MARKER = "<!-- label-check -->"


def plan(title, labels):
    """Return (labels_to_add, labels_to_remove, warnings) without touching GitHub."""
    m = re.match(r"\[Phase (\d+)\]", title or "")
    if not m or int(m.group(1)) not in PHASES:
        return [], [], ["Title must start with `[Phase X]` where X is 0 to 11. No phase label applied."]
    want = f"phase: {PHASES[int(m.group(1))]}"
    add = [] if want in labels else [want]
    remove = [l for l in labels if l.startswith("phase: ") and l != want]
    if not any(l.startswith("status: ") for l in labels):
        add.append("status: triage")
    warn = [f"Missing `{p}` label." for p in ("type: ", "priority: ") if not any(l.startswith(p) for l in labels)]
    return add, remove, warn


def main():
    api = make_api(os.environ["GITHUB_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    n = os.environ["ISSUE_NUMBER"]
    try:
        issue = api(f"/issues/{n}")
        labels = [l["name"] for l in issue["labels"]]
        add, remove, warn = plan(issue["title"], labels)
        if add:
            api(f"/issues/{n}/labels", method="POST", data={"labels": add})
        for l in remove:
            api(f"/issues/{n}/labels/{quote(l)}", method="DELETE")
        if warn:
            comments = api(f"/issues/{n}/comments", paginate=True)
            if not any(MARKER in c["body"] for c in comments):
                api(f"/issues/{n}/comments", method="POST", data={"body": MARKER + "\n" + "\n".join(warn)})
    except GateError as e:
        print(f"::error::{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
