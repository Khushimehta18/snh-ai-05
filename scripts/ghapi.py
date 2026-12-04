"""Minimal GitHub REST helper (stdlib only). Any failure raises GateError so callers fail closed."""
import json
import re
import urllib.request


class GateError(Exception):
    pass


def make_api(token, repo):
    base = f"https://api.github.com/repos/{repo}"

    def api(path, method="GET", data=None, paginate=False, key=None):
        url = path if path.startswith("http") else base + path
        out = []
        while url:
            body = json.dumps(data).encode() if data is not None else None
            req = urllib.request.Request(url, method=method, data=body, headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            })
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    payload = json.loads(r.read() or "null")
                    link = r.headers.get("Link", "")
            except Exception as e:
                raise GateError(f"API error {method} {url}: {e}")
            if not paginate:
                return payload
            out += payload[key] if key else payload
            m = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = m.group(1) if m else None
        return out

    return api
