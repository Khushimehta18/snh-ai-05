"""Drive the running app in a real browser for S1 to S5 and save screenshots (Issue #225).

Needs a running backend seeded with scripts/seed_demo.py and a running frontend. Playwright is not a project
dependency; run it on demand with an installed Edge or Chrome:

    uv run --with playwright python scripts/browser_check.py http://127.0.0.1:4173 seed.json docs/submission/screenshots

Prints one JSON record: per scenario what rendered, console errors, content security policy violations and failed
requests. Exit status 1 if a scenario does not render or the policy is violated.
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SECTIONS = ("Decision detail", "Evidence graph", "Audit trail", "Outcome and attribution")
CSP_HOOK = """
window.__csp = [];
document.addEventListener("securitypolicyviolation", (e) => window.__csp.push(e.violatedDirective + " " + e.blockedURI));
"""


def main(base: str, seed_file: str, out: str, channel: str) -> int:
    seed = json.loads(Path(seed_file).read_text(encoding="utf-8-sig"))
    target = Path(out)
    target.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {}
    ok = True
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=channel, headless=True)
        report["browser"] = f"{channel} {browser.version}"
        for key, ids in seed.items():
            page = browser.new_page(viewport={"width": 1280, "height": 860})
            errors: list[str] = []
            failed: list[str] = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.add_init_script(CSP_HOOK)
            page.goto(base)
            if key == "S1":
                page.screenshot(path=str(target / "00-start.png"))
            page.get_by_label("Application id").fill(str(ids["application_id"]))
            page.get_by_role("button", name="Find decisions").click()
            page.get_by_role("button", name=f"Decision {ids['decision_id']}:").click()
            page.get_by_role("list", name="Audit events").wait_for(timeout=15000)
            page.get_by_text("Chain verified").wait_for(timeout=15000)
            page.get_by_text("Feedback summary").wait_for(timeout=15000)
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            rendered = [s for s in SECTIONS if page.get_by_role("region", name=s).count() == 1]
            page.screenshot(path=str(target / f"{key}-full.png"), full_page=True)
            for name, slug in zip(SECTIONS, ("decision", "evidence", "audit", "outcome"), strict=True):
                region = page.get_by_role("region", name=name)
                if (key, slug) in {("S1", "decision"), ("S2", "decision"), ("S2", "evidence"), ("S4", "evidence"),
                                   ("S2", "audit"), ("S3", "decision"), ("S5", "outcome")}:
                    region.screenshot(path=str(target / f"{key}-{slug}.png"))
            violations = page.evaluate("window.__csp")
            report[key] = {"label": ids["label"], "sections": len(rendered), "console_errors": errors,
                           "csp_violations": violations, "failed_requests": failed}
            ok = ok and len(rendered) == len(SECTIONS) and not violations
            page.close()
        browser.close()
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "msedge"))
