"""Vérification d'éligibilité.

1) Règles simples (toujours actives, gratuites).
2) Optionnel : lecture de l'annonce par Claude si ANTHROPIC_API_KEY est défini.

Verdicts : "eligible", "a_verifier", "non_eligible".
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re

UK_WORDS = r"\b(united kingdom|uk|england|london|manchester|leeds|bristol|edinburgh|scotland)\b"
CH_WORDS = r"\b(switzerland|suisse|schweiz|geneva|genève|geneve|zurich|zürich|lugano|baar|zug|lausanne|basel)\b"
EU_WORDS = r"\b(france|paris|germany|amsterdam|netherlands|madrid|spain|milan|italy|luxembourg|brussels|belgium|hamburg|frankfurt|rotterdam)\b"

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], 1)}

DEADLINE_RE = re.compile(
    r"(?:closing date|application closing date|deadline|apply by|applications close|closes)\s*(?:on)?\s*[:\-]?\s*"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})",
    re.I)
START_RE = re.compile(
    r"(?:start date|starting|commence|from)\s*[:\-]?\s*(?:monday|tuesday|wednesday|thursday|friday)?\s*,?\s*"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})",
    re.I)


def _date(d, m, y):
    try:
        return dt.date(int(y), MONTHS[m.lower()], int(d))
    except Exception:
        return None


def _parse_day(s):
    return dt.date.fromisoformat(str(s))


def country_of(job):
    text = f"{job.get('location', '')} {job.get('title', '')}".lower()
    if re.search(CH_WORDS, text):
        return "CH"
    if re.search(UK_WORDS, text):
        return "UK"
    if re.search(EU_WORDS, text):
        return "EU"
    return "?"


def rules(job, profile, today=None):
    today = today or dt.date.today()
    desc = (job.get("description") or "")
    low = desc.lower()
    title = job.get("title", "").lower()
    reasons, blocking, warnings = [], [], []

    country = country_of(job)
    job["country"] = country

    # --- Droit de travail
    if country == "UK" and not profile.get("droit_travail_uk"):
        if re.search(r"(will|can|able to)\s+(provide|offer)\s+(visa\s+)?sponsorship|sponsorship (is )?available", low):
            reasons.append("Royaume-Uni : sponsorship de visa mentionné")
        elif re.search(r"right to work|work permit|visa sponsorship|sponsor|no time restrictions", low):
            blocking.append("Royaume-Uni : droit de travail UK exigé (tu ne l'as pas)")
        else:
            warnings.append("Royaume-Uni : vérifier si un visa est sponsorisé")
    elif country == "?":
        warnings.append("Lieu non reconnu : vérifier le pays")

    # --- Année d'études
    my_years = [int(y) for y in profile.get("annees_diplome_possibles", [str(profile["diplome_bachelor"])[:4]])]
    year_m = re.search(r"\b(20\d\d)\b", title)
    prog_year = int(year_m.group(1)) if year_m else None
    if "penultimate" in low or "second to last year" in low:
        # Stage de l'été Y -> avant-dernière année = diplôme en Y+1
        if prog_year and (prog_year + 1) not in my_years:
            blocking.append(f"Avant-dernière année exigée : il faudrait un diplôme en {prog_year + 1} (le tien : {'/'.join(map(str, my_years))})")
        elif not prog_year:
            warnings.append("Avant-dernière année exigée : vérifier l'année du programme")
    grad = re.search(r"graduat\w*\s+(?:in|between|by|from)?\s*(?:\w+\s+)?(20\d\d)(?:\s*(?:and|or|-|–|to)\s*(?:\w+\s+)?(20\d\d))?", low)
    if grad:
        lo = int(grad.group(1)); hi = int(grad.group(2) or lo)
        if not any(lo <= y <= hi for y in my_years):
            warnings.append(f"Diplôme attendu {lo}{'–' + str(hi) if hi != lo else ''} (le tien : {'/'.join(map(str, my_years))})")
    if re.search(r"exclusively available to students from|only open to students of", low):
        blocking.append("Réservé aux étudiants d'une autre université")
    if "phd" in title or "postdoc" in title:
        blocking.append("Réservé aux doctorants")

    # --- Langues
    if profile.get("langues", {}).get("allemand") != "natif":
        if re.search(r"(fluent|fluency|excellent|native)[^.]{0,40}german|german[^.]{0,30}(fluent|required|mandatory|native)|verhandlungssicher|fliessend deutsch|fließend deutsch", low):
            warnings.append("Allemand courant demandé (ton oral est limité)")

    # --- Programmes off-cycle / dates
    if re.search(r"\b(6|six)[- ]month|\b6 mois|off[- ]cycle", f"{title} {low}"):
        warnings.append("Stage de 6 mois / off-cycle : possible surtout en janv.–juin 2029, ou pendant une césure")

    deadline = None
    m = DEADLINE_RE.search(desc)
    if m:
        deadline = _date(*m.groups())
    start = None
    m = START_RE.search(desc)
    if m:
        start = _date(*m.groups())
    if start:
        for p in profile.get("indisponible", []):
            if _parse_day(p["du"]) <= start <= _parse_day(p["au"]):
                warnings.append(f"Début le {start:%d.%m.%Y} : pendant « {p['raison']} »")
    if deadline and deadline < today:
        blocking.append(f"Date limite passée ({deadline:%d.%m.%Y})")

    if job.get("source") == "page":
        verdict = "a_verifier"
        warnings = ["Page modifiée : ouvre-la pour voir ce qui a changé"]
    elif blocking:
        verdict = "non_eligible"
    elif warnings:
        verdict = "a_verifier"
    else:
        verdict = "eligible"

    return {
        "verdict": verdict,
        "reasons": blocking + warnings + reasons,
        "deadline": deadline.isoformat() if deadline else "",
        "start": start.isoformat() if start else "",
        "checked_by": "regles",
    }


# ------------------------------------------------------------ Claude (option)
PROMPT = """Tu aides un étudiant à savoir s'il peut postuler à une offre de stage.

Profil de l'étudiant :
{profile}

Offre :
Entreprise : {company}
Titre : {title}
Lieu : {location}
Description :
{description}

Réponds UNIQUEMENT avec un objet JSON, sans texte autour :
{{"verdict": "eligible" | "a_verifier" | "non_eligible",
  "raisons": ["courtes raisons en français, max 4"],
  "date_limite": "AAAA-MM-JJ ou vide",
  "debut": "AAAA-MM-JJ ou vide",
  "duree": "ex. 10 semaines, 6 mois, ou vide",
  "secteur": "matieres_premieres | banque | gestion_actifs | autre"}}

Règles : non_eligible seulement si une condition explicite l'exclut (droit de travail UK exigé,
avant-dernière année non respectée, réservé à une autre école, date limite passée au {today}).
a_verifier si une information importante manque ou pose question."""


def claude_check(job, profile, today=None):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or job.get("source") == "page":
        return None
    try:
        import anthropic
    except ImportError:
        return None
    client = anthropic.Anthropic(api_key=key)
    msg = client.messages.create(
        model=os.environ.get("RADAR_MODEL", "claude-haiku-5-5"),
        max_tokens=600,
        messages=[{"role": "user", "content": PROMPT.format(
            profile=json.dumps(profile, ensure_ascii=False, default=str),
            company=job["company"], title=job["title"], location=job.get("location", ""),
            description=(job.get("description") or "")[:12000],
            today=(today or dt.date.today()).isoformat())}],
    )
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    data = json.loads(m.group(0))
    return {
        "verdict": data.get("verdict", "a_verifier"),
        "reasons": data.get("raisons", []),
        "deadline": data.get("date_limite", ""),
        "start": data.get("debut", ""),
        "duration": data.get("duree", ""),
        "sector_ai": data.get("secteur", ""),
        "checked_by": "claude",
    }


def check(job, profile, today=None):
    base = rules(job, profile, today)
    try:
        ai = claude_check(job, profile, today)
    except Exception as e:  # l'IA est un bonus : en cas d'erreur, on garde les règles
        base["reasons"].append(f"(vérification IA indisponible : {type(e).__name__})")
        ai = None
    if ai:
        # Les blocages trouvés par les règles restent prioritaires.
        if base["verdict"] == "non_eligible":
            ai["verdict"] = "non_eligible"
            ai["reasons"] = base["reasons"] + [r for r in ai["reasons"] if r not in base["reasons"]]
        ai["deadline"] = ai.get("deadline") or base["deadline"]
        ai["start"] = ai.get("start") or base["start"]
        return ai
    return base
