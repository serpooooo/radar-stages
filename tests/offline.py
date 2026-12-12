"""Remplace le réseau par des réponses enregistrées (pour tester sans internet)."""
from __future__ import annotations

import json
from pathlib import Path

import requests

from radar import sources


class FakeResp:
    def __init__(self, body, status=200):
        self._b, self.status_code = body, status
        self.text = body if isinstance(body, str) else json.dumps(body)

    def json(self):
        return json.loads(self.text) if isinstance(self._b, str) else self._b

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def patch_network(fixdir: Path):
    routes = json.loads((fixdir / "routes.json").read_text())

    def lookup(url):
        for prefix, file in routes.items():
            if url.startswith(prefix):
                p = fixdir / file
                body = p.read_text() if p.suffix == ".html" else json.loads(p.read_text())
                return FakeResp(body)
        raise requests.HTTPError(f"404 (pas de fixture) {url}")

    sources._get = lambda url, **kw: lookup(url + ("?" + "&".join(f"{k}={v}" for k, v in kw.get("params", {}).items()) if kw.get("params") else ""))
    sources._post = lambda url, json: lookup(url)
