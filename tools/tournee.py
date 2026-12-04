#!/usr/bin/env python3
"""Espace Tournée (page tournee.html) — même chiffrement qu'ORGA, fichier e/<fichier>.json.

Le dépôt est public : jamais de clé, de code équipe ni de donnée en clair ici.

  python3 -I tools/tournee.py creer <infos.json> <code équipe>   -> crée l'espace, affiche les liens (prod et équipe)
  python3 -I tools/tournee.py lire <fichier> <clé>                -> affiche le JSON en clair (vérification)
  python3 -I tools/tournee.py maj <fichier> <clé> <infos.json>    -> remplace le contenu (garde adminHash et type)
  python3 -I tools/tournee.py appliquer <fichier> <clé> <lignes.json>
        -> applique les réponses du formulaire (même Google Sheet qu'ORGA) et affiche les nouveautés en JSON.
           Points : « com:<date>:<champ> », « vis:<date> » (public / confidentiel), « ano:<série>:<id> » (valeur gardée).
           Une réponse de la prod reste « à vérifier » pour 10 Doigts (le formulaire est public).
"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from orga import b64, lire, ecrire, date_iso  # noqa: E402

CHAMPS = {"date_txt", "heure", "salle", "adresse", "page", "billetterie", "formule", "premiere", "notes"}


def creer(src, code):
    data = json.load(open(src, encoding="utf-8"))
    data["type"] = "tournee"
    data["adminHash"] = hashlib.sha256(code.encode()).hexdigest()
    fichier, cle = b64(os.urandom(12)), b64(os.urandom(32))
    ecrire(fichier, cle, data)
    base = "https://orga.10doigtsencavale.com/tournee.html#" + fichier + "." + cle
    print(json.dumps({"fichier": fichier, "cle": cle, "lien_prod": base, "lien_equipe": base + "!" + code}, ensure_ascii=False))


def maj(fichier, cle, src):
    old = lire(fichier, cle)
    data = json.load(open(src, encoding="utf-8"))
    data["type"], data["adminHash"] = "tournee", old.get("adminHash")
    data.setdefault("reponses", old.get("reponses", {}))
    ecrire(fichier, cle, data)
    print("ok")


def appliquer(fichier, cle, lignes_json):
    t = lire(fichier, cle)
    rows = json.load(open(lignes_json, encoding="utf-8"))
    vues = t.setdefault("reponses", {})
    dates = {d["id"]: d for d in t.get("dates", [])}
    series = {s["id"]: s for s in t.get("series", [])}
    nouveautes = []
    for r in rows[1:]:
        if len(r) < 4 or r[1] != fichier:
            continue
        horo, _, point, texte = r[:4]
        source = r[4] if len(r) > 4 else ""
        cle_vue = point + "|" + horo
        if cle_vue in vues:
            continue
        vues[cle_vue] = 1
        parts = point.split(":")
        n = {"point": point, "texte": texte, "quand": date_iso(horo), "source": "prod" if source.startswith("prod") else "10DEC"}
        if parts[0] == "com" and len(parts) == 3 and parts[1] in dates and parts[2] in CHAMPS:
            d = dates[parts[1]]
            n["avant"] = d.get(parts[2], "")
            d[parts[2]] = texte
            d["src"] = "Espace"
            if n["source"] == "prod":
                d.setdefault("a_verifier", []).append(parts[2])
        elif parts[0] == "vis" and len(parts) == 2 and parts[1] in dates and texte in ("public", "confidentiel"):
            dates[parts[1]]["vis"] = texte
        elif parts[0] == "ano" and len(parts) == 3 and parts[1] in series:
            for a in series[parts[1]].get("anomalies", []):
                if a.get("id") == parts[2]:
                    a["choix"] = texte
        else:
            n["ignore"] = True
        nouveautes.append(n)
    ecrire(fichier, cle, t)
    print(json.dumps(nouveautes, ensure_ascii=False))


if __name__ == "__main__":
    a = sys.argv[1:]
    {"creer": lambda: creer(*a[1:3]), "lire": lambda: print(json.dumps(lire(*a[1:3]), ensure_ascii=False, indent=1)),
     "maj": lambda: maj(*a[1:4]), "appliquer": lambda: appliquer(*a[1:4])}[a[0]]()
