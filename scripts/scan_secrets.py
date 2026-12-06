"""Scan for committed secrets (Issue #206). Standard library only.

Usage: python3 -I scripts/scan_secrets.py [--history]
Scans tracked files, and with --history every added line in all commits. Exit 1 when a pattern matches outside the
allowlist. The patterns catch common key shapes; they are not a guarantee that no secret exists.
"""
import re
import subprocess
import sys

PATTERNS: dict[str, re.Pattern[str]] = {
    "google api key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "private key block": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    "github token": re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{36,}\b|github_pat_[0-9A-Za-z_]{40,}"),
    "anthropic or openai key": re.compile(r"\bsk-(?:ant-)?[0-9A-Za-z_\-]{24,}"),
    "aws access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "assigned secret": re.compile(
        r"""(?i)\b(?:api[_-]?key|secret|token|password)\b\s*[:=]\s*["'][0-9A-Za-z_\-+/=]{20,}["']"""
    ),
}
# Lines that are deliberately fake, marked in the test files that plant them.
ALLOW = re.compile(r"scan-secrets: allow")
# An assigned value that says it is fake (for example a test marker) is not reported. Real key shapes are always reported.
FAKE_WORDS = re.compile(r"(?i)marker|example|placeholder|dummy|fake|changeme|your[_-]")
SKIP_SUFFIXES = (".lock", "package-lock.json", ".png", ".ico")


def scan_text(name: str, text: str) -> list[tuple[str, int, str]]:
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        if ALLOW.search(line):
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(line) and not (label == "assigned secret" and FAKE_WORDS.search(line)):
                hits.append((name, number, label))
    return hits


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True, encoding="utf-8", errors="replace").stdout


def scan_files() -> list[tuple[str, int, str]]:
    hits = []
    for path in git("ls-files").splitlines():
        if path.endswith(SKIP_SUFFIXES):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                hits += scan_text(path, f.read())
        except OSError:
            continue
    return hits


def scan_history() -> list[tuple[str, int, str]]:
    hits = []
    commit = ""
    for line in git("log", "--all", "-p", "--no-color", "--format=commit %H").splitlines():
        if line.startswith("commit "):
            commit = line[7:19]
        elif line.startswith("+") and not line.startswith("+++"):
            hits += scan_text(f"history:{commit}", line[1:])
    return hits


def config_problems() -> list[str]:
    problems = []
    ignored = subprocess.run(["git", "check-ignore", "-q", ".env"]).returncode == 0
    if not ignored:
        problems.append(".env is not git-ignored")
    if ".env" in git("ls-files").splitlines():
        problems.append(".env is tracked")
    with open(".env.example", encoding="utf-8") as f:
        for line in f:
            key, _, value = line.partition("=")
            if re.search(r"KEY|SECRET|TOKEN|PASSWORD", key) and value.strip():
                problems.append(f".env.example gives a value for {key.strip()}")
    return problems


def main(argv: list[str]) -> int:
    hits = scan_files() + (scan_history() if "--history" in argv else [])
    problems = config_problems()
    for name, number, label in hits:
        print(f"{name}:{number}: possible {label}")  # never print the matched text
    for p in problems:
        print(f"config: {p}")
    print(f"{len(hits)} possible secrets, {len(problems)} configuration problems")
    return 1 if hits or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
