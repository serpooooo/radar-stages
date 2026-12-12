"""Lance le radar : récupère les offres, vérifie l'éligibilité, génère la page.

Usage :
    python run.py                 # vrai run (internet nécessaire)
    python run.py --offline DIR   # test avec des réponses enregistrées
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import traceback
from pathlib import Path

import yaml

from radar import eligibility, render, sources, store

ROOT = Path(__file__).parent


def make_title_filter(profile):
    inc = [w.lower() for w in profile.get("inclure", [])]
    exc = [w.lower() for w in profile.get("exclure", [])]

    def ok(title: str) -> bool:
        t = title.lower()
        return any(w in t for w in inc) and not any(re.search(rf"\b{re.escape(w)}\b", t) for w in exc)
    return ok


def in_target_country(job, profile):
    if job.get("source") == "page":
        return True
    loc = f"{job.get('location', '')} {job.get('title', '')}".lower()
    return any(p.lower() in loc for p in profile.get("pays_cibles", []))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", help="dossier de fixtures pour tester sans internet")
    ap.add_argument("--today", help="date forcée AAAA-MM-JJ (tests)")
    args = ap.parse_args(argv)

    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    profile = yaml.safe_load((ROOT / "config/profile.yaml").read_text(encoding="utf-8"))
    companies = yaml.safe_load((ROOT / "config/companies.yaml").read_text(encoding="utf-8"))["companies"]
    title_ok = make_title_filter(profile)

    if args.offline:
        from tests.offline import patch_network
        patch_network(Path(args.offline))

    db_path = ROOT / "data/jobs.json"
    db = store.load(db_path)
    fresh, errors, ok_companies = [], [], set()
    for c in companies:
        fetch = sources.FETCHERS.get(c.get("type"))
        if not fetch:
            errors.append(f"{c.get('name')}: type inconnu « {c.get('type')} »")
            continue
        try:
            items = fetch(c, title_ok)
            for it in items:
                it["sector"] = c.get("sector", "")
            fresh += [it for it in items if in_target_country(it, profile)]
            ok_companies.add(c["name"])
            print(f"  ✓ {c['name']}: {len(items)} offre(s)")
        except Exception as e:
            errors.append(f"{c['name']}: {type(e).__name__} — {str(e)[:160]}")
            print(f"  ✗ {c['name']}: {e}", file=sys.stderr)
            if args.offline:
                traceback.print_exc()

    new_ids = store.merge(db, fresh, lambda j: eligibility.check(j, profile, today), today)
    store.mark_inactive(db, ok_companies, {j["id"] for j in fresh}, {c["name"] for c in companies})
    db["errors"] = errors
    db["last_run"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    store.save(db_path, db)

    render.write(ROOT / "site/index.html", db, today)
    eligible_new = [i for i in new_ids if db["jobs"][i]["verdict"] == "eligible"]
    print(f"\n{len(new_ids)} nouvelle(s) offre(s), dont {len(eligible_new)} éligible(s). Page : site/index.html")


if __name__ == "__main__":
    main()
