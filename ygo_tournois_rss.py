#!/usr/bin/env python3
"""Génère un flux RSS des decks de tournoi YGOPRODeck (TCG et OCG).

Usage : python ygo_tournois_rss.py
Puis s'abonner à http://127.0.0.1:8765/ygo_tournois.xml
L'API utilisée n'est pas documentée officiellement : elle peut changer.
"""
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

API = "https://ygoprodeck.com/api/decks/getDecks.php"
CATEGORIES = ["Tournament Meta Decks", "Tournament Meta Decks OCG"]
NOMBRE = 30  # decks demandés par catégorie
SORTIE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ygo_tournois.xml")
PORT = 8765
HEURES = 12  # délai entre deux mises à jour


def recuperer(categorie):
    params = urllib.parse.urlencode(
        {"_sft_category": categorie, "offset": 0, "limit": NOMBRE})
    requete = urllib.request.Request(
        f"{API}?{params}", headers={"User-Agent": "lecteur-rss-personnel/1.0"})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def vers_item(deck, categorie):
    # On écarte tout deck sans tournoi ou sans adresse.
    if not deck.get("tournamentName") or not deck.get("pretty_url"):
        return None
    lien = f"https://ygoprodeck.com/deck/{deck['pretty_url']}"
    titre = " | ".join(str(v) for v in (
        deck.get("deck_name"),
        deck.get("tournamentPlacement"),
        deck.get("tournamentName")) if v)
    details = " | ".join(str(v) for v in (
        categorie,
        f"Joueur : {deck.get('tournamentPlayerName') or 'inconnu'}",
        f"Participants : {deck.get('tournamentPlayerCount') or 'inconnu'}",
        f"Publié : {deck.get('submit_date') or 'inconnu'}"))
    return (f"<item><title>{escape(titre)}</title><link>{escape(lien)}</link>"
            f"<guid>{escape(lien)}</guid>"
            f"<description>{escape(details)}</description></item>")


def main():
    items = []
    for categorie in CATEGORIES:
        decks = recuperer(categorie)
        if not isinstance(decks, list):
            raise SystemExit(f"Réponse inattendue : {str(decks)[:300]}")
        items += [i for d in decks if (i := vers_item(d, categorie))]
        time.sleep(2)  # ménage le serveur
    if not items:
        raise SystemExit("Aucun deck trouvé : le fichier n'est pas modifié.")
    flux = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            "<title>Yu-Gi-Oh! decks de tournoi</title>"
            "<link>https://ygoprodeck.com</link>"
            "<description>Decks de tournoi TCG et OCG</description>\n"
            + "\n".join(items) + "\n</channel></rss>\n")
    with open(SORTIE, "w", encoding="utf-8") as fichier:
        fichier.write(flux)
    print(f"{len(items)} decks écrits dans {SORTIE}")


def actualiser():
    while True:
        try:
            main()
            delai = HEURES * 3600
        except (Exception, SystemExit) as erreur:
            print(f"Échec de la mise à jour : {erreur}")
            delai = 900  # nouvel essai dans 15 minutes
        time.sleep(delai)


class Flux(BaseHTTPRequestHandler):
    def do_GET(self):
        # Seul le fichier du flux est servi, rien d'autre du dossier.
        if self.path.split("?")[0] != "/ygo_tournois.xml" or not os.path.exists(SORTIE):
            self.send_error(404)
            return
        with open(SORTIE, "rb") as fichier:
            contenu = fichier.read()
        self.send_response(200)
        self.send_header("Content-Type", "application/rss+xml; charset=utf-8")
        self.send_header("Content-Length", str(len(contenu)))
        self.end_headers()
        self.wfile.write(contenu)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    # 127.0.0.1 : accessible uniquement depuis cet ordinateur.
    serveur = ThreadingHTTPServer(("127.0.0.1", PORT), Flux)
    threading.Thread(target=actualiser, daemon=True).start()
    print(f"Flux : http://127.0.0.1:{PORT}/ygo_tournois.xml  (Ctrl+C pour arrêter)")
    serveur.serve_forever()
