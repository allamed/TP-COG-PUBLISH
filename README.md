# Cas pratique — Publier une orthophoto comme un service cloud

Formation CRTS · Le cloud au service de la télédétection et des SIG · Session ANCFCC

**Durée :** 35 min · **Outils :** QGIS, terminal OSGeo4W Shell, Firefox · **Niveau :** copier-coller de commandes, aucune programmation

## Le besoin

Lors de la session 1, vous étiez **utilisateur** : vous avez ouvert en quelques secondes une image de 348 Mo publiée par quelqu'un d'autre.

Aujourd'hui, vous êtes **le producteur**. Votre service vient de livrer une orthophoto. Jusqu'ici, on la diffusait par copie de fichiers : disque, partage réseau, téléchargement complet. On vous demande :

**« Peut-on la mettre à disposition comme le font les grandes plateformes, pour que chacun l'ouvre depuis son SIG sans la copier ? »**

Vous allez le faire en cinq étapes, sur votre poste.

| Étape | Ce que vous faites | Durée |
|---|---|---|
| A | Récupérer une orthophoto « livrée à l'ancienne » | 5 min |
| B | La convertir au format COG | 5 min |
| C | La publier avec un mini-serveur | 3 min |
| D | Mesurer ce qui transite par le réseau | 7 min |
| E | L'ouvrir dans QGIS, puis chez votre voisin | 5 min |
| F | Rédiger sa fiche de catalogue (STAC) | 8 min |

## Avant de commencer

- Téléchargez ce dépôt (**Code > Download ZIP**) et décompressez-le dans `C:\tp_cog`. Le dossier doit contenir `serveur_cog.py` et `fiche_stac.json`.
- Ouvrez ce fichier à l'écran : vous copierez les commandes, ne les retapez pas.
- Aucun compte n'est nécessaire.
- **Ne placez aucune donnée de l'Agence dans ce dossier.** Tout ce qu'il contient sera publié sur le réseau de la salle à l'étape E.

### La donnée utilisée

Une orthophoto aérienne à **10 cm** du centre de Berne, extraite de SWISSIMAGE, produit de l'Office fédéral de topographie suisse (swisstopo).

Ce choix n'est pas un hasard : swisstopo est un homologue de l'ANCFCC (cadastre, géodésie, cartographie nationale). Il diffuse son orthophoto nationale exactement sous la forme que vous allez construire : des fichiers COG décrits par un catalogue STAC.

```
https://data.geo.admin.ch/ch.swisstopo.swissimage-dop10/swissimage-dop10_2018_2600-1199/swissimage-dop10_2018_2600-1199_0.1_2056.tif
```

Source : © swisstopo, géodonnées libres (conditions : https://www.swisstopo.admin.ch/ogd-conditions).

### Ouvrir le terminal

1. Menu Démarrer > dossier **QGIS** > **OSGeo4W Shell**.
2. Placez-vous dans le dossier du TP et vérifiez la version de GDAL (3.1 au minimum) :

```
cd /d C:\tp_cog
gdalinfo --version
```

---

## A. Récupérer une orthophoto « livrée à l'ancienne »

**Durée :** 5 min

**Objectif :** disposer d'un GeoTIFF classique, tel qu'un prestataire le livre souvent : non compressé, rangé ligne par ligne, sans aperçus.

1. Copiez la commande suivante (une seule ligne). Elle extrait un carré de 500 m de côté autour du Palais fédéral et l'enregistre au format classique :

```
gdal_translate -projwin 2600200 1199800 2600700 1199300 -b 1 -b 2 -b 3 -co TILED=NO -co COMPRESS=NONE /vsicurl/https://data.geo.admin.ch/ch.swisstopo.swissimage-dop10/swissimage-dop10_2018_2600-1199/swissimage-dop10_2018_2600-1199_0.1_2056.tif ortho_classique.tif
```

2. Lisez la carte d'identité du fichier :

```
gdalinfo ortho_classique.tif
```

3. Relevez :

| À chercher | Ligne de `gdalinfo` | Votre valeur |
|---|---|---|
| Dimensions en pixels | `Size is` | …………… |
| Taille du pixel au sol | `Pixel Size` | …………… |
| Rangement interne | `Block=` (sur la ligne `Band 1`) | …………… |
| Aperçus | ligne `Overviews:` | présente / absente |
| Taille du fichier | commande `dir ortho_classique.tif` | …………… Mo |

**À observer**

- `Block=5000x1` : le fichier est rangé par lignes entières. Pour afficher un quartier, il faut lire toutes les lignes qui le traversent, sur toute leur largeur.
- Il n'y a pas de ligne `Overviews` : pour afficher une vue d'ensemble, il faut parcourir tout le fichier.

**À retenir :** ce fichier est parfait pour l'archivage et le travail en local. Il n'est pas fait pour être lu à distance.

> Vous venez aussi de refaire le cas A de la session 1, en ligne de commande : le fichier source fait un kilomètre de côté, vous n'en avez transféré que le quart utile.

---

## B. Convertir au format COG

**Durée :** 5 min

**Objectif :** produire la version « prête pour le cloud » de la même image.

1. Lancez la conversion :

```
gdal_translate ortho_classique.tif ortho_cog.tif -of COG -co COMPRESS=JPEG -co QUALITY=85
```

2. Lisez la carte d'identité du nouveau fichier :

```
gdalinfo ortho_cog.tif
```

3. Comparez avec l'étape A :

| | `ortho_classique.tif` | `ortho_cog.tif` |
|---|---|---|
| `Block=` | 5000x1 | …………… |
| `Overviews:` | absente | …………… |
| `LAYOUT=` (rubrique *Image Structure Metadata*) | absente | …………… |
| Taille du fichier (`dir ortho_*.tif`) | …………… Mo | …………… Mo |

**À observer**

- `Block=512x512` : l'image est découpée en **tuiles**. Pour afficher un quartier, on ne lit que les tuiles qui le couvrent.
- `Overviews: 2500x2500, 1250x1250, ...` : le fichier contient des **aperçus** à plusieurs échelles. Une vue d'ensemble se lit dans le plus petit.
- `LAYOUT=COG` : la table des matières est placée au début du fichier. Un logiciel sait où se trouve chaque tuile après une seule petite lecture.

**Une décision de producteur : avec ou sans perte ?**

La compression JPEG allège beaucoup le fichier, mais elle modifie légèrement les pixels. C'est acceptable pour la **diffusion** (visualisation, fond de plan, photo-interprétation). L'**archive de référence** se conserve sans perte. Pour produire un COG sans perte, la commande devient :

```
gdal_translate ortho_classique.tif ortho_cog_sans_perte.tif -of COG -co COMPRESS=DEFLATE -co PREDICTOR=2
```

Comparez la taille des trois fichiers avec `dir ortho_*.tif`.

**À retenir :** un COG reste un GeoTIFF. Tous vos logiciels l'ouvrent comme avant. Seul le rangement interne a changé.

---

## C. Publier

**Durée :** 3 min

**Objectif :** rendre le fichier accessible par une adresse web, comme sur un stockage cloud.

Un stockage cloud (S3, MinIO, Ceph…) sait répondre à la question « envoie-moi seulement les octets 16 384 à 98 303 de ce fichier ». Le script `serveur_cog.py` fait la même chose sur votre poste, et affiche chaque demande reçue.

1. Ouvrez une **deuxième** fenêtre OSGeo4W Shell. Gardez les deux fenêtres visibles côte à côte.
2. Dans cette deuxième fenêtre, lancez le serveur :

```
cd /d C:\tp_cog
python serveur_cog.py
```

3. Dans Firefox, ouvrez l'adresse suivante. La liste de vos fichiers publiés s'affiche :

```
http://localhost:8000/
```

Votre orthophoto a maintenant une adresse : `http://localhost:8000/ortho_cog.tif`. Pour l'instant, elle n'est visible que depuis votre poste.

> Ne cliquez pas sur le nom d'un fichier `.tif` dans le navigateur : il le téléchargerait en entier.

---

## D. La preuve par le réseau

**Durée :** 7 min

**Objectif :** mesurer ce que le serveur envoie réellement, pour le COG puis pour le fichier classique.

La fenêtre du serveur affiche une ligne par demande. À droite de chaque ligne, le **cumul** indique le volume envoyé pour ce fichier depuis la dernière remise à zéro.

Les commandes ci-dessous se lancent dans la **première** fenêtre. Avant chaque mesure, remettez les compteurs à zéro en ouvrant cette adresse dans Firefox :

```
http://localhost:8000/_raz
```

**Mesure 1 — Lire la description du COG**

```
gdalinfo /vsicurl/http://localhost:8000/ortho_cog.tif
```

**Mesure 2 — Demander une vue d'ensemble du COG** (500 pixels de côté)

```
gdal_translate -outsize 500 500 /vsicurl/http://localhost:8000/ortho_cog.tif vue_cog.png
```

**Mesure 3 — Demander la même vue d'ensemble au fichier classique**

```
gdal_translate -outsize 500 500 /vsicurl/http://localhost:8000/ortho_classique.tif vue_classique.png
```

Relevez le cumul affiché par le serveur après chaque mesure :

| Mesure | Nombre de requêtes | Volume envoyé | Part du fichier |
|---|---|---|---|
| 1. Description du COG | …………… | …………… | …………… % |
| 2. Vue d'ensemble, COG | …………… | …………… | …………… % |
| 3. Vue d'ensemble, fichier classique | …………… | …………… | …………… % |

Ouvrez `vue_cog.png` et `vue_classique.png` : les deux images sont les mêmes.

**À observer**

- Combien d'octets ont suffi pour connaître les dimensions, la projection et l'emplacement de toutes les tuiles du COG ?
- Pour une même image à l'arrivée, quel est le rapport entre les mesures 2 et 3 ?
- Que deviendrait ce rapport pour une dalle de 2 Go, ou pour un département entier ?

**À retenir :** ce n'est pas le serveur qui est intelligent, c'est le fichier qui est bien rangé. Le même serveur, face au fichier classique, doit en envoyer une grande partie.

---

## E. Ouvrir dans QGIS, puis chez votre voisin

**Durée :** 5 min

**Objectif :** utiliser votre orthophoto comme n'importe quelle image du cloud.

### Sur votre poste

1. Remettez les compteurs à zéro (`http://localhost:8000/_raz`).
2. Dans QGIS, ouvrez le **Gestionnaire des sources de données** (Ctrl+L), onglet **Raster**.
3. Type de source : **Protocole : HTTP(S), cloud, etc.** Type : **HTTP/HTTPS/FTP**.
4. Dans **URI**, collez l'adresse ci-dessous, puis **Ajouter** :

```
http://localhost:8000/ortho_cog.tif
```

5. Zoomez sur le Palais fédéral, déplacez-vous, revenez à la vue d'ensemble. **Regardez la fenêtre du serveur pendant que vous zoomez.**
6. Chargez de la même façon `http://localhost:8000/ortho_classique.tif` et recommencez.

**À observer**

- À chaque zoom, quelles lignes apparaissent dans la fenêtre du serveur ?
- Lequel des deux fichiers s'affiche le plus vite ? Lequel fait grimper le cumul ?

### Sur le réseau de la salle

1. Dans la fenêtre du serveur, arrêtez-le avec **Ctrl+C**, puis relancez-le en mode partagé :

```
python serveur_cog.py --reseau
```

2. Le serveur affiche une ligne `Dans la salle : http://…:8000/`. C'est l'adresse de votre poste. Si Windows demande une autorisation de pare-feu, acceptez pour les réseaux privés.
3. Donnez cette adresse à votre voisin. Il ajoute dans son QGIS la couche `http://VOTRE_ADRESSE:8000/ortho_cog.tif`.
4. Regardez votre fenêtre de serveur : l'adresse de son poste apparaît en début de ligne.

Vous êtes devenu, pour la durée du TP, un fournisseur de données en ligne.

> Si le pare-feu de l'Agence bloque le partage, restez sur `localhost` : le formateur fera la démonstration du partage à l'écran.

---

## F. Rédiger la fiche de catalogue (STAC)

**Durée :** 8 min

**Objectif :** décrire votre orthophoto pour qu'un logiciel puisse la trouver, comme vous aviez trouvé l'image de Rabat lors de la session 1.

Une adresse suffit à ouvrir une image. Elle ne dit pas où se trouve l'image, de quand elle date, ni quelle est sa résolution. C'est le rôle de la fiche STAC : un petit fichier texte, au format JSON, posé à côté de l'image.

1. Dans l'Explorateur, faites un clic droit sur `C:\tp_cog\fiche_stac.json` > **Ouvrir avec > Bloc-notes**.
2. Remplacez les cinq valeurs à compléter. Gardez les guillemets, sauf pour `gsd` qui est un nombre.

| Champ | Ce qu'il faut écrire | Exemple |
|---|---|---|
| `id` | Un identifiant unique, sans espace | `"ortho-berne-2018-poste07"` |
| `title` | Un titre lisible | `"Orthophoto 10 cm, Berne centre"` |
| `datetime` | La date de prise de vue | `"2018-01-01T00:00:00Z"` |
| `gsd` | La taille du pixel en mètres, relevée à l'étape A | `0.1` |
| `href` | L'adresse de votre COG | `"http://VOTRE_ADRESSE:8000/ortho_cog.tif"` |

Les champs `bbox` et `geometry` sont déjà remplis : c'est l'emprise de l'image en longitude et latitude. La commande `gdalinfo -json ortho_cog.tif` la fournit dans la rubrique `wgs84Extent`.

3. Enregistrez, puis ouvrez la fiche dans Firefox :

```
http://localhost:8000/fiche_stac.json
```

Firefox affiche la fiche sous forme d'arborescence. S'il signale une erreur de syntaxe, il manque en général une virgule ou un guillemet.

4. Échangez avec votre voisin : il ouvre **votre** fiche (`http://VOTRE_ADRESSE:8000/fiche_stac.json`), y cherche `assets` > `visual` > `href`, copie le lien et l'ajoute dans son QGIS.

**À observer**

- Comparez votre fiche à celle de l'image Sentinel-2 du cas B de la session 1 : quels champs retrouvez-vous ?
- De quelles informations votre voisin a-t-il eu besoin, en dehors de l'adresse de la fiche ?

**À retenir :** un fichier COG et sa fiche STAC, posés sur un serveur qui sait envoyer des morceaux de fichier : c'est la brique de base de toutes les plateformes vues en session 1. Vous venez de la construire.

---

## Et à l'Agence ?

Ce que vous avez fait sur un poste se transpose tel quel. Seuls l'échelle et le cadre changent.

| Dans le TP | En production |
|---|---|
| Un carré de 500 m | Des milliers de dalles : un COG par dalle, une fiche STAC par dalle, regroupées en une collection |
| `serveur_cog.py` sur un poste | Un stockage objet, dans le datacenter de l'Agence ou chez un prestataire cloud qualifié |
| Aucune protection | HTTPS, comptes, droits par profil, liens à durée limitée |
| Compression JPEG | Archive de référence sans perte en interne, copie compressée pour la diffusion |
| Une fiche écrite à la main | Des fiches produites automatiquement en fin de chaîne de production |
| Une image libre de droits | Une donnée classifiée **avant** toute publication : la règle de tri de la session 1 s'applique d'abord |

**Trois questions à discuter**

1. Parmi les produits de l'Agence (orthophotos, cartes scannées, modèles numériques de terrain, plans), lesquels gagneraient à être servis ainsi, et à qui : services internes, conservations foncières, partenaires publics ?
2. Qu'est-ce que ce mode de diffusion ne remplace pas ? Pensez aux flux WMS et WMTS, et aux données vectorielles.
3. Qui, à l'Agence, décide de ce qui peut être publié, et sur quel hébergement ?

## À retenir

1. **Un COG est un GeoTIFF bien rangé** : des tuiles, des aperçus, une table des matières au début.
2. **La conversion tient en une commande** et ne demande aucun logiciel nouveau.
3. **Le serveur n'a rien de spécial** : il lui suffit de savoir envoyer un morceau de fichier.
4. **La fiche STAC rend l'image trouvable** par les logiciels, avec les mêmes mots que chez tous les fournisseurs.
5. **Publier est une décision avant d'être une technique** : on classe la donnée, puis on choisit l'hébergement.

---

## En cas de difficulté

| Symptôme | Solution |
|---|---|
| `python` n'est pas reconnu | Essayez `python3 serveur_cog.py`. Vérifiez que vous êtes bien dans OSGeo4W Shell et non dans l'invite de commandes Windows. |
| `Impossible d'ouvrir le port 8000` | Un autre programme l'utilise : `python serveur_cog.py --port 8080`, puis remplacez 8000 par 8080 dans toutes les adresses. |
| L'étape A échoue ou reste bloquée | Le poste n'atteint pas le serveur suisse. Demandez au formateur le fichier `ortho_classique.tif` et copiez-le dans `C:\tp_cog`. |
| Les commandes de l'étape D échouent sur `localhost` | Un proxy intercepte la requête. Tapez `set NO_PROXY=localhost,127.0.0.1` puis relancez. |
| `gdal_translate` refuse `-of COG` | GDAL est antérieur à la version 3.1 : mettez QGIS à jour. |
| Le voisin n'accède pas à votre poste | Pare-feu Windows. Restez en `localhost` et suivez la démonstration du formateur. |
| La fenêtre du serveur n'affiche plus rien quand vous zoomez dans QGIS | QGIS garde en mémoire ce qu'il a déjà lu. Zoomez sur une zone que vous n'avez pas encore affichée. |
