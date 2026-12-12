"""Récupération des offres depuis les systèmes de recrutement publics.

Chaque fonction renvoie une liste de dicts au format commun :
    {id, company, title, location, url, posted, description, source}
"""
from __future__ import annotations

import hashlib
import html
import re
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (job-radar personnel; contact via GitHub)"}
TIMEOUT = 30


def _get(url, **kw):
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, **kw)
    r.raise_for_status()
    return r


def _post(url, json):
    r = requests.post(url, headers={**HEADERS, "Content-Type": "application/json"}, json=json, timeout=TIMEOUT)
    r.raise_for_status()
    return r


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    raw = html.unescape(raw)
    text = BeautifulSoup(raw, "html.parser").get_text("\n")
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


# ---------------------------------------------------------------- Greenhouse
def fetch_greenhouse(c, title_ok):
    url = f"https://boards-api.greenhouse.io/v1/boards/{c['id']}/jobs?content=true"
    data = _get(url).json()
    out = []
    for j in data.get("jobs", []):
        if not title_ok(j.get("title", "")):
            continue
        out.append({
            "id": f"gh-{c['id']}-{j['id']}",
            "company": c["name"],
            "title": j.get("title", ""),
            "location": (j.get("location") or {}).get("name", ""),
            "url": j.get("absolute_url", ""),
            "posted": (j.get("updated_at") or "")[:10],
            "description": html_to_text(j.get("content", "")),
            "source": "greenhouse",
        })
    return out


# --------------------------------------------------------------------- Lever
def fetch_lever(c, title_ok):
    url = f"https://api.lever.co/v0/postings/{c['id']}?mode=json"
    data = _get(url).json()
    out = []
    for j in data:
        if not title_ok(j.get("text", "")):
            continue
        cats = j.get("categories") or {}
        parts = [j.get("descriptionPlain", "")]
        for lst in j.get("lists", []) or []:
            parts.append(lst.get("text", ""))
            parts.append(html_to_text(lst.get("content", "")))
        parts.append(j.get("additionalPlain", ""))
        created = j.get("createdAt")
        out.append({
            "id": f"lv-{c['id']}-{j['id']}",
            "company": c["name"],
            "title": j.get("text", ""),
            "location": cats.get("location", ""),
            "url": j.get("hostedUrl", ""),
            "posted": time.strftime("%Y-%m-%d", time.gmtime(created / 1000)) if created else "",
            "description": "\n".join(p for p in parts if p),
            "source": "lever",
        })
    return out


# ----------------------------------------------------------- SmartRecruiters
def fetch_smartrecruiters(c, title_ok):
    base = f"https://api.smartrecruiters.com/v1/companies/{c['id']}/postings"
    out, offset = [], 0
    while True:
        data = _get(base, params={"limit": 100, "offset": offset}).json()
        items = data.get("content", [])
        for j in items:
            if not title_ok(j.get("name", "")):
                continue
            loc = j.get("location") or {}
            detail = {}
            try:
                detail = _get(f"{base}/{j['id']}").json()
            except Exception:
                pass
            sections = ((detail.get("jobAd") or {}).get("sections") or {})
            desc = "\n\n".join(
                html_to_text((sections.get(k) or {}).get("text", ""))
                for k in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
            )
            out.append({
                "id": f"sr-{c['id']}-{j['id']}",
                "company": c["name"],
                "title": j.get("name", ""),
                "location": ", ".join(x for x in [loc.get("city"), loc.get("country")] if x),
                "url": f"https://jobs.smartrecruiters.com/{c['id']}/{j['id']}",
                "posted": (j.get("releasedDate") or "")[:10],
                "description": desc,
                "source": "smartrecruiters",
            })
        offset += len(items)
        if not items or offset >= data.get("totalFound", 0) or offset > 2000:
            break
    return out


# ------------------------------------------------------------------- Workday
def _workday_parts(url):
    """https://tenant.wd3.myworkdayjobs.com/en-US/Site -> (host, tenant, site)"""
    p = urlparse(url)
    host = p.netloc
    tenant = host.split(".")[0]
    segs = [s for s in p.path.split("/") if s and not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", s)]
    if not segs:
        raise ValueError(f"Adresse Workday incomplète : {url}")
    return host, tenant, segs[0]


def fetch_workday(c, title_ok, search_terms=("intern", "graduate", "trainee")):
    host, tenant, site = _workday_parts(c["url"])
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    seen, out = set(), []
    for term in search_terms:
        offset = 0
        while True:
            data = _post(f"{api}/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": term}).json()
            posts = data.get("jobPostings", [])
            for j in posts:
                path = j.get("externalPath", "")
                if path in seen or not title_ok(j.get("title", "")):
                    continue
                seen.add(path)
                info = {}
                try:
                    info = _get(f"{api}{path}").json().get("jobPostingInfo", {})
                except Exception:
                    pass
                out.append({
                    "id": f"wd-{tenant}-{path.rsplit('_', 1)[-1]}",
                    "company": c["name"],
                    "title": j.get("title", ""),
                    "location": info.get("location") or j.get("locationsText", ""),
                    "url": info.get("externalUrl") or f"https://{host}/{site}{path}",
                    "posted": j.get("postedOn", ""),
                    "description": html_to_text(info.get("jobDescription", "")),
                    "source": "workday",
                })
            offset += len(posts)
            if not posts or offset >= data.get("total", 0) or offset > 400:
                break
    return out


# ------------------------------------------------------- Surveillance de page
def fetch_page(c, title_ok):
    """Pas d'offres individuelles : on signale quand le texte de la page change."""
    r = _get(c["url"])
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    key = hashlib.md5(c["url"].encode()).hexdigest()[:10]
    return [{
        "id": f"page-{key}-{digest}",
        "group": f"page-{key}",
        "company": c["name"],
        "title": "Page carrière modifiée — à vérifier",
        "location": "",
        "url": c["url"],
        "posted": "",
        "description": text[:4000],
        "source": "page",
    }]


FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "smartrecruiters": fetch_smartrecruiters,
    "workday": fetch_workday,
    "page": fetch_page,
}
