# Radar stages

Chaque matin, le radar :

1. lit les offres publiées par les entreprises de `config/companies.yaml` ;
2. garde les stages (intern, summer, off-cycle, graduate, stage…) en Suisse, au Royaume-Uni et en France ;
3. vérifie ton éligibilité avec `config/profile.yaml` :
   - droit de travail UK et visa ;
   - année d'études ;
   - allemand ;
   - dates (examens, échange) ;
   - date limite ;
4. met à jour une page web avec trois verdicts (**Éligible / À vérifier / Non éligible**), le lien pour postuler et un bouton « Marquer postulé ».

Il ne postule pas à ta place : les portails l'interdisent, ont des CAPTCHA, et certaines entreprises (ex. Zeus) refusent les réponses écrites par IA.

---

## Mise en ligne (≈ 15 min, une seule fois)

1. Crée un compte sur **github.com**.
2. Crée un **nouveau dépôt** (ex. `radar-stages`).
   - En **Public**, GitHub Pages est gratuit.
   - Ton profil ne contient rien de sensible : nationalités, année de diplôme, périodes d'indisponibilité.
   - Si tu préfères **Private**, lance le radar sur ton ordi (voir plus bas).
3. Dans le dépôt : **Add file → Upload files**, glisse **tout le contenu** du dossier (y compris le dossier `.github`), puis **Commit**.
   - Sur Mac, le dossier `.github` est caché : appuie sur `Cmd + Shift + .` pour l'afficher.
4. **Settings → Pages → Source : GitHub Actions**.
5. **Actions** → active les workflows si GitHub le demande → **Radar stages → Run workflow**.
6. Après environ 2 minutes, ta page est sur `https://<ton-pseudo>.github.io/radar-stages/`. Ajoute-la à l'écran d'accueil de ton téléphone.

Ensuite, le radar tourne seul tous les jours vers 6h.

### Option : vérification par IA (plus précise)

Les règles automatiques lisent les phrases les plus courantes. Pour qu'une IA lise chaque nouvelle annonce en entier :

1. Crée une clé API sur **console.anthropic.com** (quelques centimes par jour).
2. Dans le dépôt : **Settings → Secrets and variables → Actions → New repository secret**.
3. Nom : `ANTHROPIC_API_KEY` ; valeur : ta clé.

Sans clé, tout fonctionne avec les règles seules.

### Option : notification sur ton téléphone

**Watch → Custom → Actions** sur le dépôt : GitHub t'envoie un mail si le radar plante. Pour un mail à chaque nouvelle offre éligible, demande-moi la v2.

---

## Ajouter une entreprise

Ouvre une annonce de l'entreprise, clique sur **Apply** et regarde l'adresse du site :

| L'adresse contient… | Ligne à ajouter |
|---|---|
| `greenhouse.io/engelhart` | `type: greenhouse` + `id: engelhart` |
| `jobs.lever.co/xyz` | `type: lever` + `id: xyz` |
| `smartrecruiters.com/XYZ` | `type: smartrecruiters` + `id: XYZ` |
| `xyz.wd3.myworkdayjobs.com/Site` | `type: workday` + `url:` l'adresse jusqu'à `/Site` |
| autre chose | `type: page` + `url:` la page carrière (alerte quand elle change) |

Exemple (identifiant à vérifier) dans `config/companies.yaml` :

```yaml
  - name: Castleton Commodities
    type: greenhouse
    id: castletoncommodities
    sector: commodities
```

Les lignes marquées `# A VERIFIER` sont des adresses que je n'ai pas pu tester. Si l'une plante, elle apparaît en orange en haut de la page ; corrige l'adresse.

## Modifier ton profil

Édite `config/profile.yaml` :

- dates d'examens ou d'échange ;
- mots-clés à inclure ou exclure ;
- pays ciblés.

Change aussi ce fichier si tu obtiens un jour le droit de travailler au Royaume-Uni.

## Lancer sur ton ordi (sans GitHub)

```bash
pip install -r requirements.txt
python run.py
open site/index.html     # Windows : start site\index.html
```

## Tester sans internet

```bash
python run.py --offline tests/fixtures --today 2026-12-12
```

## Limites

- Les règles sont prudentes : en cas de doute, l'offre est classée **À vérifier**, pas éliminée.
- Lis toujours l'annonce avant de postuler.
- Les grands noms qui n'utilisent pas ces systèmes ne sont suivis que par surveillance de page : la page signale un changement, pas l'offre précise. C'est le cas de Goldman (Oracle), de certaines banques et de Gunvor.
- Les sites de recrutement changent parfois leur format : si une source tombe en erreur plusieurs jours, il faudra adapter le code.
- La liste « postulé » est enregistrée dans ton navigateur : elle n'est pas partagée entre ton téléphone et ton ordi.
