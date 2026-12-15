#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mini-serveur de fichiers pour le TP « Publier une orthophoto comme un service cloud ».

Il fait ce que fait un stockage objet (S3, MinIO, Ceph...) pour un fichier COG :
il sait renvoyer UN MORCEAU de fichier quand le client le demande (requête HTTP
« Range »). Le serveur fourni avec Python (python -m http.server) ne sait pas le
faire : il renvoie toujours le fichier entier.

Pour chaque requête, il affiche les octets demandés et le total transféré par
fichier : c'est la preuve par le réseau.

Utilisation (dans le dossier du TP) :
    python serveur_cog.py              accessible depuis ce poste uniquement
    python serveur_cog.py --reseau     accessible depuis les autres postes de la salle
    python serveur_cog.py --port 8080  autre port (8000 par défaut)

Remettre les compteurs à zéro : ouvrir http://localhost:8000/_raz
Arrêter le serveur : Ctrl+C

Aucune installation : bibliothèque standard de Python uniquement.
Outil pédagogique : pas d'authentification, pas de chiffrement. Ne placez dans ce
dossier que les fichiers du TP.
"""
import argparse
import datetime
import os
import re
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

RACINE = os.path.dirname(os.path.abspath(__file__))
TYPES = {
    ".tif": "image/tiff; application=geotiff",
    ".tiff": "image/tiff; application=geotiff",
    ".json": "application/json; charset=utf-8",
    ".geojson": "application/geo+json; charset=utf-8",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
}
BLOC = 256 * 1024
verrou = threading.Lock()
compteurs = {}          # nom du fichier -> [nombre de requêtes, octets envoyés]


def lisible(n):
    """Taille en octets -> texte court (Ko, Mo, Go)."""
    for unite in ("o", "Ko", "Mo", "Go"):
        if n < 1024 or unite == "Go":
            return f"{n:.0f} {unite}" if unite == "o" else f"{n:.1f} {unite}".replace(".", ",")
        n /= 1024


def journal(texte):
    heure = datetime.datetime.now().strftime("%H:%M:%S")
    with verrou:
        print(f"{heure}  {texte}", flush=True)


class Gestionnaire(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"       # connexions réutilisées, comme un vrai stockage objet
    server_version = "ServeurCOG/1.0"

    def log_message(self, *args):       # on remplace le journal par défaut par le nôtre
        pass

    # ---------------------------------------------------------------- utilitaires
    def _texte(self, code, corps):
        donnees = corps.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(donnees)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(donnees)

    def _chemin(self):
        """Chemin local du fichier demandé, ou None s'il sort du dossier du TP."""
        relatif = unquote(urlsplit(self.path).path).lstrip("/")
        chemin = os.path.realpath(os.path.join(RACINE, relatif))
        if chemin != RACINE and not chemin.startswith(RACINE + os.sep):
            return None
        return chemin

    def _liste(self):
        lignes = ["Fichiers publiés par ce serveur :", ""]
        for nom in sorted(os.listdir(RACINE)):
            chemin = os.path.join(RACINE, nom)
            if os.path.isfile(chemin) and not nom.startswith("."):
                lignes.append(f"  {nom:<32} {lisible(os.path.getsize(chemin)):>10}")
        lignes += ["", "Compteurs à zéro : /_raz"]
        self._texte(200, "\n".join(lignes) + "\n")

    # ---------------------------------------------------------------- requêtes
    def do_HEAD(self):
        self._repondre()

    def do_GET(self):
        self._repondre()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Range")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _repondre(self):
        route = urlsplit(self.path).path
        if route == "/_raz":
            with verrou:
                compteurs.clear()
            journal("---- compteurs remis à zéro ----")
            return self._texte(200, "Compteurs remis à zéro.\n")

        chemin = self._chemin()
        if chemin is None:
            return self._texte(403, "Accès refusé.\n")
        if chemin == RACINE:
            return self._liste()
        if not os.path.isfile(chemin):
            return self._texte(404, "Fichier introuvable.\n")

        nom = os.path.relpath(chemin, RACINE).replace(os.sep, "/")
        taille = os.path.getsize(chemin)
        debut, fin, code = 0, taille - 1, 200

        # Requête partielle : « Range: bytes=debut-fin ». C'est tout le secret du COG.
        plage = self.headers.get("Range", "")
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", plage.strip())
        if m and (m.group(1) or m.group(2)) and taille > 0:
            if m.group(1):
                debut = int(m.group(1))
                fin = min(int(m.group(2)), taille - 1) if m.group(2) else taille - 1
            else:                                   # « bytes=-N » : les N derniers octets
                debut = max(taille - int(m.group(2)), 0)
            if debut > fin or debut >= taille:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{taille}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code = 206

        longueur = fin - debut + 1
        extension = os.path.splitext(chemin)[1].lower()
        self.send_response(code)
        self.send_header("Content-Type", TYPES.get(extension, "application/octet-stream"))
        self.send_header("Content-Length", str(longueur))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, Accept-Ranges")
        if code == 206:
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        self.end_headers()

        if self.command == "HEAD":
            journal(f"{self.client_address[0]:<15} {nom:<24} en-tête seul (taille du fichier : {lisible(taille)})")
            return

        envoyes = 0
        try:
            with open(chemin, "rb") as f:
                f.seek(debut)
                reste = longueur
                while reste > 0:
                    morceau = f.read(min(BLOC, reste))
                    if not morceau:
                        break
                    self.wfile.write(morceau)
                    envoyes += len(morceau)
                    reste -= len(morceau)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True            # le client a coupé : rien de grave

        with verrou:
            c = compteurs.setdefault(nom, [0, 0])
            c[0] += 1
            c[1] += envoyes
            requetes, total = c
        quoi = f"octets {debut}-{fin}" if code == 206 else "FICHIER ENTIER"
        part = f"{100 * total / taille if taille else 0:.1f}".replace(".", ",")
        journal(f"{self.client_address[0]:<15} {nom:<24} {quoi:<30} {lisible(envoyes):>9}"
                f"   | cumul : {requetes} requête(s), {lisible(total)} sur {lisible(taille)} ({part} %)")


def adresse_locale():
    """Adresse IP de ce poste sur le réseau de la salle (sans rien envoyer)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    p = argparse.ArgumentParser(description="Mini-serveur de fichiers avec requêtes partielles (TP COG).")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reseau", action="store_true",
                   help="rendre le dossier accessible aux autres postes de la salle")
    a = p.parse_args()

    hote = "0.0.0.0" if a.reseau else "127.0.0.1"
    try:
        serveur = ThreadingHTTPServer((hote, a.port), Gestionnaire)
    except OSError as e:
        sys.exit(f"Impossible d'ouvrir le port {a.port} ({e}). Essayez : python serveur_cog.py --port 8080")
    serveur.daemon_threads = True

    print(f"Dossier publié : {RACINE}")
    print(f"Sur ce poste   : http://localhost:{a.port}/")
    if a.reseau:
        ip = adresse_locale()
        print(f"Dans la salle  : http://{ip}:{a.port}/" if ip else "Dans la salle  : adresse IP introuvable (voir ipconfig)")
    else:
        print("Dans la salle  : non partagé (relancer avec --reseau pour partager)")
    print("Arrêt : Ctrl+C\n")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nServeur arrêté.")


if __name__ == "__main__":
    main()
