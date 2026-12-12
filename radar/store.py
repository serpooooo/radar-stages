"""Mémoire des offres déjà vues (data/jobs.json)."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path


def load(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"jobs": {}, "errors": [], "last_run": ""}


def save(path: Path, db: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")


def merge(db: dict, fresh: list[dict], checker, today: dt.date | None = None) -> list[str]:
    """Ajoute les nouvelles offres, met à jour les anciennes. Renvoie les ids nouveaux."""
    today = (today or dt.date.today()).isoformat()
    jobs = db["jobs"]
    new_ids = []
    seen_now = set()
    for job in fresh:
        jid = job["id"]
        seen_now.add(jid)
        # Une seule entrée par page surveillée : on remplace l'ancienne version.
        if job.get("group"):
            for old in [k for k, v in jobs.items() if v.get("group") == job["group"] and k != jid]:
                del jobs[old]
        if jid in jobs:
            jobs[jid]["last_seen"] = today
            jobs[jid]["active"] = True
            continue
        job["first_seen"] = today
        job["last_seen"] = today
        job["active"] = True
        job.update(checker(job))
        job["description"] = (job.get("description") or "")[:6000]
        jobs[jid] = job
        new_ids.append(jid)
    return new_ids


def mark_inactive(db: dict, companies_ok: set[str], seen_ids: set[str], configured: set[str]) -> None:
    """Une offre qui n'apparaît plus (entreprise bien lue, ou retirée de la liste) est marquée fermée."""
    for jid, j in db["jobs"].items():
        if j["company"] not in configured or (j["company"] in companies_ok and jid not in seen_ids):
            j["active"] = False
