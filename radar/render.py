"""Génère la page web (site/index.html) à partir de data/jobs.json."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

TEMPLATE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Radar stages</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1c1c1a;--mute:#6b6b66;--line:#e4e2dc;
--ok:#1f7a4d;--okbg:#e5f3eb;--warn:#9a6200;--warnbg:#fbf0d9;--no:#a33a2b;--nobg:#f8e4e0;--acc:#24456b}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1e1e1c;--ink:#eceae4;--mute:#9a988f;--line:#2f2e2b;
--okbg:#163327;--ok:#7fd1a6;--warnbg:#3a2d12;--warn:#f0c46b;--nobg:#3d1e19;--no:#f09a8c;--acc:#9cc0ea}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}
header{padding:20px 16px 8px;max-width:860px;margin:auto}
h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mute);font-size:13px}
.stats{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 4px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px 12px;min-width:92px}
.stat b{display:block;font-size:20px}.stat span{font-size:12px;color:var(--mute)}
.filters{position:sticky;top:0;z-index:2;background:var(--bg);padding:10px 16px;max-width:860px;margin:auto;
display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid var(--line)}
.filters select,.filters input{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink)}
.filters input[type=search]{flex:1;min-width:140px}
label.chk{display:flex;align-items:center;gap:4px;font-size:13px;color:var(--mute)}
main{max-width:860px;margin:auto;padding:12px 16px 60px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:10px}
.job.done{opacity:.55}
.top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
.title{font-weight:600;font-size:16px;color:var(--ink);text-decoration:none}
.title:hover{text-decoration:underline}
.meta{color:var(--mute);font-size:13px;margin-top:2px}
.badge{font-size:12px;font-weight:600;padding:3px 8px;border-radius:99px;white-space:nowrap}
.eligible{background:var(--okbg);color:var(--ok)}.a_verifier{background:var(--warnbg);color:var(--warn)}
.non_eligible{background:var(--nobg);color:var(--no)}
.new{background:var(--acc);color:var(--card);font-size:11px;padding:2px 6px;border-radius:6px;margin-left:6px;vertical-align:2px}
ul.r{margin:8px 0 0;padding-left:18px;font-size:13px}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;align-items:center}
.btn{font:inherit;font-size:13px;padding:6px 10px;border-radius:8px;border:1px solid var(--line);
background:var(--card);color:var(--ink);text-decoration:none;cursor:pointer}
.btn.primary{background:var(--acc);border-color:var(--acc);color:var(--card)}
.dl{font-size:13px;font-weight:600}.dl.soon{color:var(--no)}
details{margin-top:8px;font-size:13px}details pre{white-space:pre-wrap;font:inherit;color:var(--mute);max-height:320px;overflow:auto}
.errors{background:var(--warnbg);color:var(--warn);border-radius:10px;padding:10px 12px;font-size:13px;margin-bottom:12px}
.empty{color:var(--mute);text-align:center;padding:40px 0}
</style>
</head>
<body>
<header>
  <h1>Radar stages — finance &amp; matières premières</h1>
  <div class="sub">Mis à jour le __LASTRUN__ · Suisse, Royaume-Uni, France</div>
  <div class="stats" id="stats"></div>
</header>
<div class="filters">
  <input type="search" id="q" placeholder="Rechercher (entreprise, titre…)">
  <select id="fv"><option value="">Tous les verdicts</option><option value="eligible">Éligible</option>
    <option value="a_verifier">À vérifier</option><option value="non_eligible">Non éligible</option></select>
  <select id="fc"><option value="">Tous les pays</option><option>CH</option><option>UK</option><option>EU</option><option>?</option></select>
  <select id="fs"><option value="">Tous secteurs</option><option value="commodities">Matières premières</option><option value="finance">Finance</option></select>
  <label class="chk"><input type="checkbox" id="fn"> Nouveautés</label>
  <label class="chk"><input type="checkbox" id="fa"> Masquer postulés</label>
  <label class="chk"><input type="checkbox" id="fx" checked> Masquer fermées</label>
</div>
<main>
  <div id="errors"></div>
  <div id="list"></div>
</main>
<script>
const DATA = __DATA__;
const TODAY = "__TODAY__";
const LABEL = {eligible:"Éligible", a_verifier:"À vérifier", non_eligible:"Non éligible"};
let applied = {};
try { applied = JSON.parse(localStorage.getItem("radar_applied") || "{}"); } catch(e) {}
function saveApplied(){ try { localStorage.setItem("radar_applied", JSON.stringify(applied)); } catch(e) {} }
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const days = d => d ? Math.round((new Date(d) - new Date(TODAY)) / 864e5) : null;
const isNew = j => j.first_seen >= DATA.new_since;

function render(){
  const q = document.getElementById("q").value.toLowerCase();
  const fv = document.getElementById("fv").value, fc = document.getElementById("fc").value,
        fs = document.getElementById("fs").value, fn = document.getElementById("fn").checked,
        fa = document.getElementById("fa").checked, fx = document.getElementById("fx").checked;
  const rank = {eligible:0, a_verifier:1, non_eligible:2};
  const jobs = DATA.jobs.filter(j =>
      (!q || (j.company+" "+j.title+" "+j.location).toLowerCase().includes(q)) &&
      (!fv || j.verdict === fv) && (!fc || j.country === fc) && (!fs || j.sector === fs) &&
      (!fn || isNew(j)) && (!fa || !applied[j.id]) && (!fx || j.active))
    .sort((a,b) => (isNew(b)-isNew(a)) || (rank[a.verdict]-rank[b.verdict]) ||
      ((a.deadline||"9999") < (b.deadline||"9999") ? -1 : 1));
  const el = document.getElementById("list");
  if (!jobs.length) { el.innerHTML = '<div class="empty">Aucune offre avec ces filtres.</div>'; return; }
  el.innerHTML = jobs.map(j => {
    const d = days(j.deadline);
    const dl = j.deadline ? `<span class="dl ${d!==null && d<=7 ? "soon":""}">Date limite : ${j.deadline.split("-").reverse().join(".")}${d!==null && d>=0 ? ` (J-${d})` : ""}</span>` : "";
    const reasons = (j.reasons||[]).map(r => `<li>${esc(r)}</li>`).join("");
    return `<div class="job ${applied[j.id] ? "done":""}">
      <div class="top"><div>
        <a class="title" href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a>${isNew(j) ? '<span class="new">NOUVEAU</span>':""}
        <div class="meta">${esc(j.company)} · ${esc(j.location || "lieu non indiqué")} · vue le ${esc(j.first_seen)}${j.active ? "" : " · fermée"}${j.checked_by==="claude" ? " · vérifiée par IA":""}</div>
      </div><span class="badge ${j.verdict}">${LABEL[j.verdict]||j.verdict}</span></div>
      ${reasons ? `<ul class="r">${reasons}</ul>` : ""}
      <div class="row">
        <a class="btn primary" href="${esc(j.url)}" target="_blank" rel="noopener">Postuler / voir l'offre</a>
        <button class="btn" data-id="${esc(j.id)}">${applied[j.id] ? "✓ Postulé" : "Marquer postulé"}</button>
        ${dl}
      </div>
      ${j.description ? `<details><summary>Description</summary><pre>${esc(j.description)}</pre></details>` : ""}
    </div>`;
  }).join("");
}
function stats(){
  const act = DATA.jobs.filter(j => j.active);
  const n = (f) => act.filter(f).length;
  document.getElementById("stats").innerHTML = [
    [n(isNew), "nouvelles"], [n(j => j.verdict==="eligible"), "éligibles"],
    [n(j => j.verdict==="a_verifier"), "à vérifier"], [Object.keys(applied).length, "postulées"]]
    .map(([v,l]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
  if (DATA.errors.length) document.getElementById("errors").innerHTML =
    `<div class="errors"><b>Sources en erreur aujourd'hui :</b><br>${DATA.errors.map(esc).join("<br>")}</div>`;
}
document.addEventListener("click", e => {
  const id = e.target.dataset && e.target.dataset.id; if (!id) return;
  if (applied[id]) delete applied[id]; else applied[id] = TODAY;
  saveApplied(); stats(); render();
});
document.querySelectorAll(".filters input,.filters select").forEach(x => x.addEventListener("input", render));
stats(); render();
</script>
</body>
</html>
"""


def write(path: Path, db: dict, today: dt.date, new_window_days: int = 3) -> None:
    keep = ("id", "company", "title", "location", "url", "verdict", "reasons", "deadline", "start",
            "first_seen", "active", "country", "sector", "checked_by", "description")
    jobs = [{k: j.get(k, "") for k in keep} for j in db["jobs"].values()]
    for j in jobs:
        j["description"] = (j["description"] or "")[:3000]
    data = {
        "jobs": jobs,
        "errors": db.get("errors", []),
        "new_since": (today - dt.timedelta(days=new_window_days - 1)).isoformat(),
    }
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (TEMPLATE.replace("__DATA__", payload)
            .replace("__TODAY__", today.isoformat())
            .replace("__LASTRUN__", db.get("last_run", "")))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
