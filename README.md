# Trafic routier en Ille-et-Vilaine

## Objectif

Ce projet construit un fichier GeoJSON unique qui rassemble les données ouvertes de trafic routier en Ille-et-Vilaine, afin de produire une image géographique avec des couleurs qui représentent les différentes situations de trafic.

## Résultat

Le fichier final se trouve dans le dossier `data/Output`, mais il n'est pas sur le dépôt Git, conformément à la consigne donnée de ne pas envoyer ce fichier sur Git.

Le GeoJSON est visualisé avec QGIS, et j'ai également fait une capture d'écran.

Voici les colonnes que contient mon fichier final :

- `source`
- `type_objet`
- `id`
- `route`
- `libelle`
- `commune`
- `date`
- `tmja` : trafic moyen journalier annuel
- `pct_poids_lourds`
- `vitesse_moyenne`
- `etat_trafic`
- `niveau_trafic`
- `couleur`

## Sources des données

J'ai trouvé mes données sur les sites suivants :

- https://data.ille-et-vilaine.fr
- https://www.data.gouv.fr/
- https://www.ign.fr/

## Démarche

Au départ, mon idée était de traiter les fichiers séparément avant de les joindre à la fin. Mais je me suis rendu compte que les traitements devaient être différents et longs pour chaque fichier.

J'ai donc préféré extraire de chaque fichier les données dont j'avais besoin, puis les combiner avant de faire les traitements.

### Traduction de l'état du trafic et couleurs

À vue d'œil, on comprend directement que plus on se rapproche de la ville, plus le trafic augmente.

## Comment générer le fichier

Pour lancer la génération du fichier, il faut installer Python avec les bibliothèques suivantes :

- geopandas
- pandas
- requests
- json
- os

Ensuite, exécuter le notebook en entier.

## Limites connues

Je n'ai pas pu bien traiter mes informations, parce que je n'avais pas la logique métier pour les routes qui ont des données dans les deux sens : comment les gérer, par exemple ?
il ya encore des choses a faire pour les stations repertorier et les vehicule poid lourd
L'état du trafic n'existe que sur Rennes Métropole.

Temps réel passé 3 heures
