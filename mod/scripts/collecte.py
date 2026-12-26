"""Additionne les tokens des journaux de Claude Code, par heure UTC et par modele.

Lit seulement ce qui a ete ajoute depuis le dernier passage. Garde son propre
registre : un journal efface par Claude Code reste donc compte.
Reglages dans ~/.claude/compteur-tokens/config.json : voir config.exemple.json.
Usage : python -I collecte.py [--racine DOSSIER] [--etat FICHIER]
"""
import json
import os
import sys
import time

# Nano-dollars par token : entree, cache 5 min, cache 1 h, relecture, sortie.
OPUS = (4000, 5000, 8000, 200, 20000)
SONNET = (2000, 2500, 4000, 100, 10000)
TARIFS = {
    "claude-opus-5-6": ("o6", OPUS),
    "claude-opus-5-5": ("o5", OPUS),
    "claude-sonnet-5-6": ("s6", SONNET),
    "claude-sonnet-5-5": ("s5", SONNET),
    "claude-fable-5-2": ("f5", (8000, 10000, 16000, 200, 40000)),
}
HAIKU_BAS = (100, 125, 200, 10, 500)
HAIKU_HAUT = (500, 625, 1000, 50, 2500)  # prompt de plus de 100 000 tokens


def option(nom, defaut):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else defaut


def compteurs(u):
    cc = u.get("cache_creation") or {}
    c1 = cc.get("ephemeral_1h_input_tokens") or 0
    c5 = cc.get("ephemeral_5m_input_tokens")
    if c5 is None:
        c5 = (u.get("cache_creation_input_tokens") or 0) - c1
    return [u.get("input_tokens") or 0, c5, c1,
            u.get("cache_read_input_tokens") or 0, u.get("output_tokens") or 0]


def lire(chemin, depart, messages):
    """Ajoute les lignes completes a partir de depart ; rend la nouvelle position."""
    with open(chemin, "rb") as f:
        f.seek(depart)
        for ligne in f:
            if not ligne.endswith(b"\n"):
                break
            depart += len(ligne)
            if b'"usage"' not in ligne:
                continue
            try:
                o = json.loads(ligne)
            except ValueError:
                continue
            m = o.get("message") if o.get("type") == "assistant" else None
            if not isinstance(m, dict) or not m.get("usage") or not o.get("timestamp"):
                continue
            cle = m.get("id") or o.get("uuid")
            v = compteurs(m["usage"])
            deja = messages.get(cle)
            if deja is None:
                messages[cle] = [o["timestamp"], m.get("model") or "?", v]
            else:
                deja[0] = min(deja[0], o["timestamp"])
                if v[4] >= deja[2][4]:
                    deja[1], deja[2] = m.get("model") or "?", v
    return depart


def tarif(modele, v):
    if modele.startswith("claude-haiku-5-5"):
        return "h5", HAIKU_HAUT if sum(v[:4]) > 100000 else HAIKU_BAS
    return TARIFS.get(modele, (modele.replace(".", "-").replace("/", "-"), None))


def totaliser(messages, debut):
    heures, sans_tarif = {}, set()
    for t, modele, v in messages.values():
        if t < debut or sum(v) == 0:
            continue
        code, prix = tarif(modele, v)
        if prix is None:
            sans_tarif.add(modele)
        ligne = heures.setdefault(t[:13], {}).setdefault(code, [0] * 7)
        for i in range(5):
            ligne[i] += v[i]
        ligne[5] += sum(a * b for a, b in zip(v, prix)) if prix else 0
        ligne[6] += 1
    return heures, sorted(sans_tarif)


def main():
    maison = os.path.join(os.path.expanduser("~"), ".claude")
    racine = option("--racine", os.path.join(maison, "projects"))
    etat = option("--etat", os.path.join(maison, "compteur-tokens", "registre.json"))
    try:
        with open(os.path.join(os.path.dirname(etat), "config.json"), encoding="utf-8-sig") as f:
            config = json.load(f)
    except FileNotFoundError:
        print(json.dumps({"sansReglages": True}))
        return
    if os.name == "nt" and not racine.startswith("\\\\?\\"):
        racine = "\\\\?\\" + os.path.abspath(racine)

    verrou = etat + ".verrou"
    try:
        os.close(os.open(verrou, os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        if time.time() - os.path.getmtime(verrou) < 600:
            print(json.dumps({"occupe": True}))
            return
        os.utime(verrou)  # un passage precedent s'est arrete en route
    try:
        try:
            with open(etat, encoding="utf-8") as f:
                registre = json.load(f)
        except FileNotFoundError:
            registre = {"fichiers": {}, "messages": {}}
        fichiers, messages = registre["fichiers"], registre["messages"]
        change = False
        for dossier, _, noms in os.walk(racine):
            for nom in noms:
                if not nom.endswith(".jsonl"):
                    continue
                chemin = os.path.join(dossier, nom)
                cle = os.path.relpath(chemin, racine)
                try:
                    taille = os.path.getsize(chemin)
                    depart = fichiers.get(cle, 0)
                    if taille == depart:
                        continue
                    # Fichier raccourci : on relit tout, les messages deja vus ne recomptent pas.
                    fichiers[cle] = lire(chemin, 0 if taille < depart else depart, messages)
                    change = True
                except OSError:
                    continue
        if change:
            with open(etat + ".tmp", "w", encoding="utf-8") as f:
                json.dump(registre, f, separators=(",", ":"))
            os.replace(etat + ".tmp", etat)
        heures, sans_tarif = totaliser(messages, config["debut"])
        print(json.dumps({"page": config["page"], "data": {
            "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "hours": heures, "unpriced": sans_tarif}}, separators=(",", ":")))
    finally:
        os.remove(verrou)


if __name__ == "__main__":
    main()
