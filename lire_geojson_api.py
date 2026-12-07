"""
Lecture d'un GeoJSON depuis une API (URL) ou un fichier local.

Utilisation :
    py lire_geojson_api.py <url_ou_chemin> [--sortie fichier.geojson]

Exemples :
    py lire_geojson_api.py "https://france-geojson.gregoiredavid.fr/repo/regions.geojson"
    py lire_geojson_api.py donnees.geojson
    py lire_geojson_api.py "https://..." --sortie export.geojson

Aucune dépendance externe : uniquement la bibliothèque standard Python
(fonctionne aussi dans la console Python de QGIS).

Rappel : qu'est-ce qu'un GeoJSON ?
----------------------------------
C'est un fichier texte au format JSON qui décrit des objets géographiques.
Sa structure la plus courante ressemble à ceci :

    {
      "type": "FeatureCollection",          <- une collection d'entités
      "features": [                          <- la liste des entités
        {
          "type": "Feature",                 <- une entité (ex : une région)
          "geometry": {                      <- sa forme géographique
            "type": "Point",
            "coordinates": [2.35, 48.85]     <- [longitude, latitude]
          },
          "properties": {                    <- ses attributs (table attributaire)
            "nom": "Paris"
          }
        }
      ]
    }
"""

# ---------------------------------------------------------------------------
# IMPORTS : les modules de la bibliothèque standard dont on a besoin
# ---------------------------------------------------------------------------
import argparse          # lire les arguments tapés dans le terminal (URL, --sortie...)
import json              # convertir le texte JSON en objets Python (dict, list) et inversement
import os                # vérifier qu'un fichier existe, obtenir un chemin complet
import sys               # écrire les erreurs et quitter le programme avec un code d'erreur
import urllib.request    # envoyer une requête HTTP à une API
import urllib.error      # récupérer les erreurs HTTP (404, 500...) ou réseau


# ---------------------------------------------------------------------------
# 1) CHARGER LE GEOJSON
# ---------------------------------------------------------------------------
def charger_geojson(source, timeout=30):
    """
    Récupère le GeoJSON et le renvoie sous forme de dictionnaire Python.

    Paramètres :
        source  : une URL (qui commence par http:// ou https://)
                  OU le chemin d'un fichier sur le disque.
        timeout : nombre de secondes max à attendre la réponse de l'API.

    Retour :
        un dictionnaire Python de type "FeatureCollection".
    """

    # --- Cas 1 : la source est une URL -> on interroge l'API ---------------
    if source.lower().startswith(("http://", "https://")):

        # On prépare la requête. Les "headers" sont des informations envoyées
        # au serveur : ici on lui dit qu'on souhaite recevoir du GeoJSON/JSON.
        requete = urllib.request.Request(
            source,
            headers={"Accept": "application/geo+json, application/json",
                     "User-Agent": "lecteur-geojson/1.0"},
        )
        try:
            # On envoie la requête et on lit la réponse.
            # .read() donne des octets, .decode("utf-8") les transforme en texte
            # (utf-8 permet de bien gérer les accents : é, è, à...).
            with urllib.request.urlopen(requete, timeout=timeout) as reponse:
                contenu = reponse.read().decode("utf-8")

        # Le serveur a répondu, mais avec une erreur (ex : 404 = page introuvable).
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Erreur HTTP {e.code} : {e.reason}") from e

        # Le serveur n'a pas pu être joint (pas d'internet, mauvaise adresse...).
        except urllib.error.URLError as e:
            raise RuntimeError(f"Impossible de joindre l'API : {e.reason}") from e

    # --- Cas 2 : la source est un fichier local ---------------------------
    else:
        # On vérifie d'abord que le fichier existe vraiment.
        if not os.path.isfile(source):
            raise FileNotFoundError(f"Fichier introuvable : {source}")

        # On ouvre le fichier en lecture ("r") et on lit tout son texte.
        with open(source, "r", encoding="utf-8") as f:
            contenu = f.read()

    # --- Conversion du texte en objet Python ------------------------------
    # json.loads transforme le texte JSON en dictionnaire / listes Python.
    # Si le texte n'est pas du JSON valide, on affiche une erreur claire.
    try:
        donnees = json.loads(contenu)
    except json.JSONDecodeError as e:
        raise ValueError(f"Le contenu n'est pas un JSON valide : {e}") from e

    # On s'assure que le résultat a toujours la même forme (FeatureCollection).
    return normaliser(donnees)


# ---------------------------------------------------------------------------
# 2) NORMALISER : toujours obtenir une FeatureCollection
# ---------------------------------------------------------------------------
def normaliser(donnees):
    """
    Un GeoJSON peut contenir 3 niveaux différents :
      - une FeatureCollection (plusieurs entités)  -> on la garde telle quelle
      - une seule Feature (une entité)             -> on la met dans une collection
      - une simple géométrie (Point, Polygon...)   -> on l'emballe dans une Feature,
                                                      puis dans une collection
    Ainsi, le reste du programme n'a qu'un seul format à traiter.
    """

    # On lit la clé "type" (seulement si les données sont bien un dictionnaire).
    type_geo = donnees.get("type") if isinstance(donnees, dict) else None

    # Déjà une collection : rien à faire.
    if type_geo == "FeatureCollection":
        return donnees

    # Une seule entité : on la place dans une liste "features".
    if type_geo == "Feature":
        return {"type": "FeatureCollection", "features": [donnees]}

    # Une géométrie seule : on crée une entité sans attributs autour d'elle.
    if type_geo in ("Point", "MultiPoint", "LineString", "MultiLineString",
                    "Polygon", "MultiPolygon", "GeometryCollection"):
        return {"type": "FeatureCollection",
                "features": [{"type": "Feature", "geometry": donnees, "properties": {}}]}

    # Sinon, ce n'est pas du GeoJSON : on arrête avec un message d'erreur.
    raise ValueError(f"Ce n'est pas un GeoJSON reconnu (type = {type_geo!r})")


# ---------------------------------------------------------------------------
# 3) CALCULER L'EMPRISE (le rectangle qui englobe toutes les entités)
# ---------------------------------------------------------------------------
def calculer_emprise(features):
    """
    Parcourt toutes les coordonnées de toutes les géométries et renvoie
    le rectangle englobant : (xmin, ymin, xmax, ymax).
    C'est l'équivalent de "Zoomer sur la couche" dans QGIS.

    Renvoie None s'il n'y a aucune coordonnée.
    """
    xs = []   # toutes les longitudes (X) rencontrées
    ys = []   # toutes les latitudes  (Y) rencontrées

    def parcourir(coords):
        """
        Les coordonnées sont des listes imbriquées dont la profondeur varie :
          Point        -> [x, y]
          LineString   -> [[x, y], [x, y], ...]
          Polygon      -> [[[x, y], ...], ...]
          MultiPolygon -> [[[[x, y], ...], ...], ...]
        Cette fonction descend dans les listes (elle s'appelle elle-même :
        c'est une fonction "récursive") jusqu'à trouver un couple [x, y].
        """
        if not coords:                                 # liste vide : on ignore
            return
        if isinstance(coords[0], (int, float)):        # on est sur un point [x, y]
            xs.append(coords[0])
            ys.append(coords[1])
        else:                                          # sinon on descend d'un niveau
            for c in coords:
                parcourir(c)

    def geom(g):
        """
        Traite une géométrie. Cas particulier : une GeometryCollection
        n'a pas de "coordinates" mais une liste "geometries" à parcourir.
        """
        if not g:                                      # entité sans géométrie
            return
        if g.get("type") == "GeometryCollection":
            for sous in g.get("geometries", []):
                geom(sous)
        else:
            parcourir(g.get("coordinates"))

    # On applique le traitement à chaque entité de la collection.
    for f in features:
        geom(f.get("geometry"))

    if not xs:
        return None
    # Le rectangle englobant = les valeurs min et max de X et de Y.
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------------------
# 4) AFFICHER UN RÉSUMÉ dans le terminal
# ---------------------------------------------------------------------------
def afficher_resume(fc):
    """
    Affiche les informations principales de la FeatureCollection :
    nombre d'entités, types de géométrie, liste des attributs,
    emprise, et les attributs des 5 premières entités.
    """
    features = fc.get("features", [])
    print(f"Nombre d'entités : {len(features)}")

    # --- Compter les types de géométrie -----------------------------------
    # On utilise un dictionnaire : {"Polygon": 9, "MultiPolygon": 9, ...}
    types = {}
    for f in features:
        # "or {}" évite une erreur si la géométrie vaut null.
        t = (f.get("geometry") or {}).get("type", "Aucune")
        types[t] = types.get(t, 0) + 1     # +1 pour ce type
    print("Types de géométrie :")
    for t, n in types.items():
        print(f"  - {t} : {n}")

    # --- Lister les attributs (colonnes de la table attributaire) ---------
    # Toutes les entités n'ont pas forcément les mêmes attributs, donc on
    # les parcourt toutes et on ajoute chaque nom de champ une seule fois.
    champs = []
    for f in features:
        for k in (f.get("properties") or {}):
            if k not in champs:
                champs.append(k)
    print(f"Attributs ({len(champs)}) : {', '.join(champs) if champs else 'aucun'}")

    # --- Afficher l'emprise ------------------------------------------------
    emprise = calculer_emprise(features)
    if emprise:
        print("Emprise : xmin=%.6f ymin=%.6f xmax=%.6f ymax=%.6f" % emprise)

    # --- Aperçu des 5 premières entités -----------------------------------
    # features[:5] = les 5 premiers éléments de la liste.
    # enumerate(..., start=1) donne un numéro à chaque entité (1, 2, 3...).
    print("\nAperçu des 5 premières entités :")
    for i, f in enumerate(features[:5], start=1):
        # ensure_ascii=False garde les accents lisibles (é au lieu de é).
        print(f"  [{i}] {json.dumps(f.get('properties') or {}, ensure_ascii=False)}")


# ---------------------------------------------------------------------------
# 5) SAUVEGARDER le GeoJSON dans un fichier
# ---------------------------------------------------------------------------
def sauvegarder(fc, chemin):
    """
    Écrit la FeatureCollection dans un fichier .geojson.
    Ce fichier peut ensuite être glissé-déposé dans QGIS.
    """
    # "w" = écriture (le fichier est créé ou remplacé).
    with open(chemin, "w", encoding="utf-8") as f:
        # indent=2 rend le fichier lisible (retours à la ligne + indentation).
        json.dump(fc, f, ensure_ascii=False, indent=2)
    print(f"\nGeoJSON enregistré dans : {os.path.abspath(chemin)}")


# ---------------------------------------------------------------------------
# 6) PROGRAMME PRINCIPAL
# ---------------------------------------------------------------------------
def main():
    """
    Point d'entrée du script : lit les arguments du terminal,
    charge le GeoJSON, affiche le résumé et l'enregistre si demandé.
    """

    # --- Définition des arguments acceptés --------------------------------
    parser = argparse.ArgumentParser(description="Lire un GeoJSON depuis une API ou un fichier.")
    # Argument obligatoire : l'URL ou le chemin du fichier.
    parser.add_argument("source", help="URL de l'API ou chemin d'un fichier .geojson")
    # Argument facultatif : fichier de sortie (--sortie ou -o).
    parser.add_argument("--sortie", "-o", help="Enregistrer le résultat dans ce fichier")
    # Argument facultatif : délai d'attente de l'API.
    parser.add_argument("--timeout", type=int, default=30, help="Délai max en secondes (défaut : 30)")
    args = parser.parse_args()   # lit ce que l'utilisateur a tapé

    # --- Chargement -------------------------------------------------------
    # En cas de problème (réseau, fichier absent, JSON invalide...), on
    # affiche l'erreur et on quitte avec le code 1 (= échec).
    try:
        fc = charger_geojson(args.source, timeout=args.timeout)
    except Exception as e:
        print(f"Erreur : {e}", file=sys.stderr)
        sys.exit(1)

    # --- Affichage du résumé ----------------------------------------------
    afficher_resume(fc)

    # --- Sauvegarde (seulement si --sortie a été donné) -------------------
    if args.sortie:
        sauvegarder(fc, args.sortie)


# Cette condition est vraie uniquement quand on lance le fichier directement
# (py lire_geojson_api.py ...). Si le fichier est importé depuis un autre
# script, main() ne se lance pas automatiquement : on peut alors réutiliser
# les fonctions une par une, par exemple : charger_geojson("https://...").
if __name__ == "__main__":
    main()
