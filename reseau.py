"""Réseau nicolaguel.fr : les liens entre sites par sujets communs.

Fichier identique dans chaque dépôt du réseau (Acta, Aiôn, Kaléido, Silva, Thauma…).
Le modifier ici, puis le recopier tel quel dans les autres dépôts.

Principe
- Un contenu déclare ses sujets dans son en-tête, avec l'identifiant Wikidata
  entre parenthèses :  sujets: ["Plutarque (Q41523)", "Isis (Q…)"]
  L'identifiant fait le lien ; le nom sert de libellé à la page « Sujets » du hub.
- Chaque build publie /reseau.json : ses pages, leurs sujets et le nom de ces sujets.
- Chaque build lit le reseau.json des autres sites et ajoute, en bas des pages
  qui partagent un sujet, un bloc « Ailleurs sur nicolaguel.fr ».
- Si un site ne répond pas, le build continue sans ses liens : le réseau
  n'empêche jamais une publication.

Aperçu local sans réseau : RESEAU_LOCAL=/dossier/des/depots python3 build.py
(lit <dossier>/<site>/public/reseau.json au lieu de l'adresse en ligne).

Temps de lecture (commun depuis le 20 décembre 2026) : mention_lecture(texte) donne
« environ 20 min de lecture » pour les pages longues, rien pour les autres. Même calcul,
même seuil et même formulation sur tous les sites.
"""

import html
import json
import os
import re
import urllib.request
from pathlib import Path

SITES = {
    "acta": ("Acta", "https://acta.nicolaguel.fr"),
    "aion": ("Aiôn", "https://aion.nicolaguel.fr"),
    "kaleido": ("Kaléido", "https://kaleido.nicolaguel.fr"),
    "silva": ("Silva", "https://silva.nicolaguel.fr"),
    "thauma": ("Thauma", "https://thauma.nicolaguel.fr"),
}

TITRE_BLOC = "Ailleurs sur nicolaguel.fr"
ID_WIKIDATA = re.compile(r"\((Q\d+)\)\s*$")
NOMS = {}  # identifiant -> nom, rempli par lire_sujets
AGENT = "nicolaguel-reseau/1.0 (https://nicolaguel.fr)"


def lire_sujets(meta: dict, fichier: str = "") -> list:
    """Les identifiants Wikidata d'un en-tête. Une entrée sans identifiant arrête le build."""
    sujets = []
    for entree in meta.get("sujets") or []:
        m = ID_WIKIDATA.search(str(entree))
        if not m:
            raise SystemExit(f"Sujet sans identifiant Wikidata ({fichier}) : « {entree} ». "
                             f"Écrire par exemple « Plutarque (Q41523) ».")
        sujets.append(m.group(1))
        NOMS.setdefault(m.group(1), str(entree)[:m.start()].strip())
    return sujets


def exporter(site: str, pages: list, sortie: Path) -> None:
    """Écrit /reseau.json. pages : dicts avec url, titre, type, sujets (seulement les pages publiées)."""
    nom, url = SITES[site]
    donnees = {
        "site": site, "nom": nom, "url": url,
        "pages": [{"url": p["url"], "titre": p["titre"], "type": p["type"], "sujets": p["sujets"]}
                  for p in pages if p["sujets"]],
    }
    donnees["noms"] = {q: NOMS[q] for p in donnees["pages"] for q in p["sujets"] if q in NOMS}
    (sortie / "reseau.json").write_text(json.dumps(donnees, ensure_ascii=False, indent=1),
                                        encoding="utf-8")


def _lire_un(site: str):
    local = os.environ.get("RESEAU_LOCAL")
    if local:
        chemin = Path(local) / site / "public" / "reseau.json"
        return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None
    requete = urllib.request.Request(SITES[site][1] + "/reseau.json", headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=8) as reponse:
        return json.load(reponse)


def charger_autres(site: str) -> list:
    """Les pages des autres sites du réseau, chacune avec site, nom_site et url absolue."""
    autres = []
    for cle in SITES:
        if cle == site:
            continue
        try:
            donnees = _lire_un(cle)
        except Exception as erreur:  # site injoignable : on publie quand même
            print(f"  réseau : {SITES[cle][0]} injoignable ({erreur.__class__.__name__}), liens ignorés")
            continue
        if not donnees:
            print(f"  réseau : pas de reseau.json pour {SITES[cle][0]}, liens ignorés")
            continue
        for q, nom_sujet in donnees.get("noms", {}).items():
            NOMS.setdefault(q, nom_sujet)
        for p in donnees.get("pages", []):
            autres.append({**p, "site": cle, "nom_site": SITES[cle][0],
                           "url": SITES[cle][1] + p["url"]})
    return autres


def ailleurs(sujets: list, autres: list) -> list:
    """Les pages des autres sites qui partagent au moins un sujet, par site puis par titre."""
    if not sujets:
        return []
    communs = [p for p in autres if set(p["sujets"]) & set(sujets)]
    ordre = list(SITES)
    return sorted(communs, key=lambda p: (ordre.index(p["site"]), p["titre"]))


def bloc_html(liees: list) -> str:
    """Le bloc « Ailleurs sur nicolaguel.fr » dans le balisage du socle commun (socle.css) :
    une section à placer dans <div class="autour">, après le contenu. Vide s'il n'y a rien."""
    if not liees:
        return ""
    e = html.escape
    items = "".join(
        f'<li><a href="{e(x["url"])}"><span class="t">{e(x["titre"])}</span>'
        f'<span class="m">{e(x["nom_site"])} · {e(x["type"].lower())}</span></a></li>'
        for x in liees)
    return (f'<section class="ailleurs" aria-labelledby="ailleurs"><h2 id="ailleurs">{TITRE_BLOC}</h2>'
            f'<ul class="liens">{items}</ul></section>')


# ---------------------------------------------------------------- temps de lecture

MOTS_PAR_MINUTE = 220   # lecture attentive, en français
SEUIL_LECTURE = 6       # en dessous, la durée n'apprend rien : on ne l'affiche pas


def compter_mots(texte: str) -> int:
    """Les mots du texte principal, en Markdown ou en HTML : sans balises, commentaires,
    adresses de liens, ni textes repliés (<details>)."""
    texte = re.sub(r"<!--.*?-->|<details\b.*?</details>|<script\b.*?</script>|<style\b.*?</style>",
                   " ", texte, flags=re.S)
    texte = re.sub(r"\]\([^)]*\)", "]", texte)           # [texte](adresse)
    texte = re.sub(r"<[^>]+>", " ", texte)
    return len(re.findall(r"\w+", html.unescape(texte)))


def minutes_lecture(mots: int) -> int:
    """Durée arrondie : à la minute jusqu'à 10, puis aux 5 minutes (« 20 » plutôt que « 19 »)."""
    m = mots / MOTS_PAR_MINUTE
    return max(1, round(m)) if m < 10 else 5 * round(m / 5)


def mention_lecture(texte_ou_mots) -> str:
    """« environ 20 min de lecture » si la page est longue, sinon une chaîne vide.
    Accepte le texte (Markdown ou HTML) ou un nombre de mots déjà compté."""
    mots = texte_ou_mots if isinstance(texte_ou_mots, int) else compter_mots(texte_ou_mots)
    if mots / MOTS_PAR_MINUTE < SEUIL_LECTURE:
        return ""
    return f"environ {minutes_lecture(mots)}\u00a0min de lecture"
