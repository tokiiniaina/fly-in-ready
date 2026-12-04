# Fly-in --- Audit réel du parsing et plan de refactoring

> **Document de référence du chantier de refactoring du parsing**
>
> **Base analysée :** `fly-in-parsing.zip` (contenu réel du projet)\
> **Spécification comparée :** `en.subject.pdf`, section VII.4 « Parser
> Constraints »\
> **État :** audit du ZIP effectué ; aucun code du ZIP n'a été modifié\
> **Périmètre :** fichiers Python du ZIP, exemples de cartes dans
> `maps/`\
> **Important :** ce document remplace le précédent plan qui avait été
> établi à partir de `BACKEND_CODES.md`. Pour le refactoring, c'est
> désormais le ZIP qui fait foi pour l'état réel du code.

------------------------------------------------------------------------

## 1. Objectif

Refactoriser le parsing existant sans réécrire inutilement
l'architecture.

Le travail doit améliorer :

1.  la conformité avec le sujet ;
2.  la simplicité du code ;
3.  la cohérence entre les différents parsers ;
4.  la lisibilité et la séparation des responsabilités ;
5.  la qualité des erreurs ;
6.  la couverture des tests et la prévention des régressions.

On ne cherche pas à réduire le nombre de lignes à tout prix. On cherche
un code plus simple à comprendre, à tester et à faire évoluer.

### Règles de travail

-   Le ZIP est la base de travail, pas `BACKEND_CODES.md`.
-   Ne pas modifier plusieurs composants à la fois sans tester.
-   Ne pas supprimer une validation avant d'avoir vérifié sa
    justification.
-   Ne pas ajouter de contraintes qui ne sont pas dans le sujet sans
    décision explicite.
-   Conserver les numéros de ligne physiques du fichier.
-   Expliquer les changements avant de les appliquer.
-   Après chaque étape, lancer les tests disponibles et les cartes
    d'exemple.

------------------------------------------------------------------------

## 2. Contenu réel du ZIP

Le ZIP contient les fichiers suivants :

### Code Python

  Fichier                   Rôle
  ------------------------- ---------------------------------------------------------
  `connection.py`           Modèle de données d'une connexion
  `connection_parser.py`    Parsing des déclarations de connexion
  `drone_count_parser.py`   Parsing de `nb_drones`
  `graph.py`                Construction du graphe et clé de connexion non orientée
  `line_reader.py`          Lecture/nettoyage des lignes du fichier
  `map_data.py`             Modèle global des données de carte
  `map_parser.py`           Orchestration du parsing complet
  `parse_error.py`          Exception de parsing
  `zone.py`                 Modèle de données d'une zone
  `zone_parser.py`          Parsing des déclarations de zones

### Cartes d'exemple

Le ZIP contient 11 cartes dans `maps/` :

-   `00_test_map.txt`
-   `01_dead_end_trap.txt`
-   `01_linear_path.txt`
-   `01_maze_nightmare.txt`
-   `01_the_impossible_dream.txt`
-   `02_capacity_hell.txt`
-   `02_circular_loop.txt`
-   `02_simple_fork.txt`
-   `03_basic_capacity.txt`
-   `03_priority_puzzle.txt`
-   `03_ultimate_challenge.txt`

### Ce qui n'est pas dans le ZIP

-   Aucun fichier de tests Python n'est présent dans l'archive.
-   Aucun `README`, `pyproject.toml`, `setup.cfg` ou configuration de
    lint/type-check n'est présent dans l'archive.

Cela ne signifie pas que le projet complet n'a pas de tests ailleurs ;
cela signifie seulement que les tests ne sont pas fournis dans ce ZIP.

------------------------------------------------------------------------

## 3. Résultat de la vérification initiale

J'ai exécuté le `MapParser` du ZIP sur les 11 cartes fournies.

**Résultat : les 11 cartes sont actuellement acceptées par le parser.**

  -----------------------------------------------------------------------
  Carte                               Résultat
  ----------------------------------- -----------------------------------
  `00_test_map.txt`                   OK --- 4 drones, 8 zones, 8
                                      connexions

  `01_dead_end_trap.txt`              OK --- 5 drones, 6 zones, 5
                                      connexions

  `01_linear_path.txt`                OK --- 2 drones, 4 zones, 3
                                      connexions

  `01_maze_nightmare.txt`             OK --- 8 drones, 17 zones, 22
                                      connexions

  `01_the_impossible_dream.txt`       OK --- 25 drones, 54 zones, 70
                                      connexions

  `02_capacity_hell.txt`              OK --- 12 drones, 15 zones, 21
                                      connexions

  `02_circular_loop.txt`              OK --- 6 drones, 7 zones, 7
                                      connexions

  `02_simple_fork.txt`                OK --- 4 drones, 5 zones, 5
                                      connexions

  `03_basic_capacity.txt`             OK --- 4 drones, 4 zones, 3
                                      connexions

  `03_priority_puzzle.txt`            OK --- 5 drones, 7 zones, 7
                                      connexions

  `03_ultimate_challenge.txt`         OK --- 15 drones, 31 zones, 37
                                      connexions
  -----------------------------------------------------------------------

Ce test confirme que les exemples livrés dans le ZIP passent. Il ne
prouve pas que tous les cas invalides sont correctement rejetés : il
faut ajouter des tests négatifs.

------------------------------------------------------------------------

## 4. Règles du sujet à respecter

Référence : `en.subject.pdf`, section VII.4.

Le sujet demande :

1.  La première ligne doit définir le nombre de drones avec
    `nb_drones: <positive_integer>`.
2.  Le programme doit pouvoir gérer n'importe quel nombre de drones.
3.  Il doit y avoir exactement un `start_hub` et un `end_hub`.
4.  Les noms de zones doivent être uniques.
5.  Les coordonnées doivent être des entiers valides.
6.  Les noms de zones peuvent utiliser des caractères valides, sauf les
    tirets et les espaces.
7.  Une connexion ne peut relier que des zones déjà déclarées.
8.  Une connexion ne doit pas être déclarée deux fois ; `A-B` et `B-A`
    sont des doublons.
9.  Les blocs de métadonnées doivent être syntaxiquement valides.
10. Les types de zones autorisés sont `normal`, `blocked`, `restricted`,
    `priority`.
11. Les capacités applicables doivent être des entiers strictement
    positifs.
12. `max_drones` est ignoré sur `start_hub` et `end_hub`. Sa présence ne
    doit pas constituer une erreur de validation.
13. Une erreur doit arrêter le parsing et fournir une cause claire et la
    ligne concernée.

**Distinction importante :** une contrainte explicitement présente dans
le code ou dans une carte d'exemple n'est pas automatiquement une
contrainte du sujet. Les règles supplémentaires doivent être justifiées
séparément.

------------------------------------------------------------------------

## 5. Architecture actuelle du parsing

``` text
Fichier .txt
    |
    v
LineReader
    |
    v
MapParser
    |
    +---- DroneCountParser
    |
    +---- ZoneParser
    |
    +---- ConnectionParser
    |
    v
MapData
```

Les modèles utilisés sont :

-   `Zone` dans `zone.py` ;
-   `Connection` dans `connection.py` ;
-   `MapData` dans `map_data.py`.

`Graph` fournit notamment une clé stable pour une connexion non
orientée.

### Évaluation générale

L'architecture est déjà raisonnablement séparée. Il ne faut pas tout
fusionner.

Le rôle de chaque couche est compréhensible :

-   `LineReader` lit et nettoie ;
-   `MapParser` orchestre et vérifie les règles globales ;
-   les parsers spécialisés interprètent une déclaration ;
-   les modèles conservent les données ;
-   `ParseError` représente les erreurs du format.

Le principal axe structurel d'amélioration est la logique des
métadonnées, qui est dupliquée entre `zone_parser.py` et
`connection_parser.py`.

------------------------------------------------------------------------

## 6. Audit détaillé du code réel

### 6.1 `line_reader.py`

#### Fonctionnement réel

-   Ouvre le chemin avec `Path(file_path).open(...)`.
-   Utilise UTF-8.
-   Parcourt les lignes avec `enumerate(..., start=1)`.
-   Coupe chaque ligne au premier `#`.
-   Applique `strip()`.
-   Ignore les lignes vides.
-   Retourne une liste de `(numéro_de_ligne, texte)`.

#### Points forts

-   Très simple.
-   Conserve les numéros de ligne du fichier d'origine.
-   Utilise correctement `with`.
-   N'a pas de logique métier mélangée à la lecture.

#### Améliorations possibles

-   Annoter le chemin avec `str | Path` si les appels du projet le
    justifient.
-   Ajouter des tests pour commentaires, lignes vides et numéros de
    ligne.
-   Envisager un générateur seulement si le volume de fichiers le
    justifie.

#### Décision

**Conserver presque tel quel.** Le générateur n'est pas prioritaire :
`MapParser` utilise actuellement l'indexation `lines[0]` et parcourt
ensuite la liste. Passer au générateur obligerait à modifier aussi cette
logique.

------------------------------------------------------------------------

### 6.2 `map_parser.py`

#### Fonctionnement réel

`MapParser` :

-   instancie `LineReader`, `DroneCountParser`, `ZoneParser`,
    `ConnectionParser` ;
-   lit les lignes ;
-   contrôle la première déclaration ;
-   identifie le type de déclaration ;
-   enregistre les données dans `MapData` ;
-   détecte les doublons de zones et de connexions ;
-   vérifie les références de connexions ;
-   vérifie la présence d'un start et d'un end ;
-   contrôle aussi les chevauchements de coordonnées.

#### Points forts

-   Bonne place pour les règles globales.
-   Vérifie les connexions vers des zones déjà connues.
-   Utilise un `set` pour les connexions déjà rencontrées.
-   La clé de `Graph.key()` permet de détecter `A-B` et `B-A` comme
    doublons.

#### Problèmes et améliorations

**A. Validation de première ligne et fichier vide**

`_check_first_line()` utilise `ValueError` pour fichier vide et absence
de `nb_drones`, mais `ParseError` si la déclaration existe à une autre
position.

Il faut harmoniser le contrat d'erreur, tout en conservant la
distinction entre une erreur globale et une erreur liée à une ligne.

**B. Détection de déclaration répétée**

Le code utilise `if data.nb_drones:`. Cela fonctionne avec la valeur par
défaut `0`, mais exprime indirectement l'absence de déclaration par une
valeur qui n'est pas valide.

Une valeur optionnelle `None` serait plus explicite, sous réserve de
vérifier les consommateurs de `MapData`.

**C. Ajout de zone avant toutes les validations**

Dans `_add_zone()`, la zone est ajoutée à `data.zones` avant de vérifier
si `start_hub` ou `end_hub` a déjà été défini.

Le parsing s'arrête ensuite en cas d'erreur, donc l'objet n'est
normalement pas retourné. Malgré cela, l'ordre est moins propre qu'il
pourrait l'être.

Amélioration : effectuer toutes les validations de doublons et de rôle
avant de modifier `MapData`.

**D. Chevauchement de coordonnées**

`_check_zone_overlap()` interdit deux zones aux mêmes coordonnées.

Cette règle n'apparaît pas dans la section VII.4 du sujet consultée.
Elle peut être une règle de projet ou une décision volontaire, mais elle
ne doit pas être présentée comme une exigence de VII.4 sans autre
source.

Décision : rechercher si une autre partie du sujet ou une règle de
projet l'impose. Sinon, demander si cette contrainte est voulue avant de
la supprimer.

**E. Couplage à `Graph.key()`**

`MapParser` importe `Graph` uniquement pour normaliser une paire de
noms.

Cela crée une dépendance du parsing vers le graphe. Une fonction de
normalisation indépendante pourrait réduire le couplage, mais
`Graph.key()` est déjà une méthode simple et réutilisable.

Décision : amélioration secondaire. Ne pas créer une abstraction
supplémentaire si cela ne simplifie pas réellement le projet.

**F. `_read_line()`**

La méthode extrait `keyword = line.split(":", 1)[0].strip()` puis
appelle séparément `is_declaration()` pour `nb_drones`.

Les règles de reconnaissance sont réparties entre `MapParser`,
`DroneCountParser`, `ZoneParser` et `ConnectionParser`.

Décision : définir un contrat cohérent pour la reconnaissance des
préfixes. Ne pas ajouter automatiquement un nouveau fichier
`declaration_parser.py`.

**G. `_check_complete()`**

La vérification start/end est claire. Elle peut rester dans `MapParser`,
car c'est une règle globale qui ne concerne pas une ligne isolée.

#### Décision

Conserver `MapParser` comme orchestrateur. Refactoriser l'ordre des
validations, la gestion de l'état et la cohérence de reconnaissance.

------------------------------------------------------------------------

### 6.3 `zone_parser.py`

#### Fonctionnement réel

Le parser :

1.  sépare le préfixe et le contenu ;
2.  insère un espace avant le premier `[` avec
    `content.replace("[", " [", 1)` ;
3.  valide le préfixe ;
4.  découpe le contenu ;
5.  vérifie que le nom ne contient pas de tiret ;
6.  lit les coordonnées ;
7.  lit les métadonnées ;
8.  refuse certaines métadonnées pour start/end ;
9.  valide le type de zone ;
10. construit `Zone` ;
11. lit `max_drones`.

#### Points forts

-   Les préfixes, types et clés autorisées sont regroupés en constantes.
-   Le parser est spécialisé dans les zones.
-   `fullmatch()` est utilisé pour valider les coordonnées et les
    éléments de métadonnées.
-   La construction de `Zone` est lisible.

#### Problèmes et améliorations

**A. Bornes de coordonnées codées en dur**

Le fichier contient :

``` python
MIN_X, MAX_X = 0, 23
MIN_Y, MAX_Y = -2, 2
```

Le commentaire dit que ces bornes correspondent aux dimensions de
`maps/01_the_impossible_dream.txt`.

La section VII.4 du sujet demande des coordonnées entières valides, mais
ne donne pas ces bornes dans cette section.

Cela signifie que le parser transforme une caractéristique d'une carte
de stress-test en règle générale de validation.

Décision : vérifier dans les autres sections du sujet si une taille de
carte est imposée. Si aucune limite n'est spécifiée, ces bornes ne
doivent pas être appliquées comme contrainte générale.

**B. Gestion des métadonnées attachées aux coordonnées**

La ligne :

``` python
content = content.replace("[", " [", 1)
```

permet de parser des métadonnées collées à la coordonnée, par exemple
`0 0[color=green]`.

C'est une correction de séparation assez implicite. Il faut documenter
la grammaire acceptée et tester les deux formes : -
`0 0 [color=green]` - `0 0[color=green]`

Ne pas garder une manipulation de chaîne sans tests qui expliquent
pourquoi elle existe.

**C. Métadonnées start/end**

Le code autorise uniquement `color` pour `start_hub` et `end_hub` :

``` python
if prefix != "hub" and any(key != "color" for key in metadata):
    raise ParseError(...)
```

Cela signifie que `[max_drones=...]` est rejeté sur start/end.

Or le sujet VII.4 dit explicitement que `max_drones` est ignoré sur
start/end et que sa présence n'est pas une erreur de validation.

C'est une divergence directe à corriger.

Attention : l'ignorance de la valeur `max_drones` ne signifie pas que
tout bloc de métadonnées mal formé doit être accepté. La syntaxe
générale du bloc doit rester contrôlée. Il faut distinguer : - syntaxe
du bloc ; - clé autorisée ; - validation métier de la capacité ; -
application de la capacité à la zone.

**D. Regex de métadonnées probablement erronée**

Le code contient :

``` python
text = re.sub(r"\s*=\*", "=", text)
```

Cette regex recherche des espaces éventuels, suivis de `=` puis d'un
astérisque littéral `*`. Elle ne correspond pas à une normalisation des
espaces autour du signe égal.

Il est probable que cette ligne soit une tentative inachevée ou une
faute de frappe. En l'état, elle ne normalise pas `color = green` comme
on pourrait le croire.

Décision : supprimer cette ligne si elle est inutile, ou la remplacer
par une règle de grammaire clairement définie et testée. Ne pas faire de
remplacement regex à l'aveugle.

**E. Validation de `max_drones`**

La validation numérique est claire : - ASCII uniquement ; - chiffres ; -
entier strictement positif.

Mais elle doit être appliquée seulement aux zones auxquelles cette
capacité s'applique. Pour start/end, la valeur est ignorée selon le
sujet.

**F. Valeur par défaut de capacité**

`Zone.max_drones` vaut `1` par défaut, ce qui correspond au comportement
actuel du parser pour les hubs ordinaires sans métadonnée.

#### Décision

C'est l'un des fichiers prioritaires. Corriger d'abord les divergences
de règles, puis extraire la syntaxe commune des métadonnées.

------------------------------------------------------------------------

### 6.4 `connection_parser.py`

#### Fonctionnement réel

-   Utilise une regex pour reconnaître `connection: A-B` avec un bloc
    optionnel.
-   Utilise `fullmatch()`.
-   Refuse les connexions d'une zone vers elle-même.
-   Met la capacité à `1` par défaut.
-   Valide les crochets du bloc.
-   Utilise `re.findall()` pour repérer les clés et doublons.
-   Vérifie que seule la clé `max_link_capacity` est utilisée.
-   Valide la capacité comme entier positif.
-   Construit `Connection`.

#### Points forts

-   La regex principale utilise `fullmatch()`.
-   Les noms de zones ne peuvent pas contenir d'espace ou de tiret dans
    une connexion.
-   La connexion réflexive est rejetée.
-   La capacité par défaut est explicite.
-   La capacité positive est vérifiée.

#### Problèmes et améliorations

**A. Parsing des métadonnées dupliqué**

La logique de validation des blocs de métadonnées est distincte de celle
de `ZoneParser`.

C'est la meilleure candidate pour une factorisation commune.

**B. Espaces autour de `=`**

La détection des clés utilise :

``` python
re.findall(r"([a-z_]+)\s*=", text)
```

mais la validation finale utilise :

``` python
re.fullmatch(r"max_link_capacity=([^\s=\[\]]+)", text)
```

La première regex tolère des espaces avant `=`, la seconde les refuse.

Le comportement est donc incohérent à l'intérieur du même parser.

**C. Regex principale**

``` python
r"connection:\s*([^\s\-]+)-([^\s\-]+)(?:\s+(.*))?"
```

La regex est raisonnablement lisible : - préfixe `connection:`; -
espaces éventuels ; - nom de la première zone ; - tiret séparateur ; -
nom de la seconde zone ; - bloc optionnel.

Elle pourrait être décomposée ou commentée, mais ne nécessite pas
forcément une réécriture complète.

**D. Responsabilités**

`ConnectionParser` doit conserver les validations propres aux connexions
: - deux extrémités distinctes ; - capacité par défaut ; - capacité
positive.

La syntaxe générique du bloc doit être déléguée au composant commun.

#### Décision

Priorité élevée après `MetadataParser` : factoriser la lecture du bloc,
puis garder les règles spécifiques dans `ConnectionParser`.

------------------------------------------------------------------------

### 6.5 `drone_count_parser.py`

#### Fonctionnement réel

-   `is_declaration()` reconnaît la clé avant `:`.
-   `parse()` extrait la valeur après `:`.
-   `re.fullmatch(r"[0-9]+", value)` impose des chiffres ASCII.
-   La valeur doit être positive.
-   Une limite `MAX_DRONES = 100` est imposée.

#### Points forts

-   Validation entière stricte.
-   Vérification de positivité explicite.
-   Séparation entre reconnaissance et parsing.

#### Problème de conformité

Le sujet dit que le programme doit gérer « any number of drones ».

Le code impose pourtant `MAX_DRONES = 100`.

Le ZIP contient des cartes allant jusqu'à 25 drones, donc les cartes
fournies ne révèlent pas cette divergence.

Décision : ne pas supposer que 100 est correct. Vérifier s'il existe une
contrainte de performance ou de projet qui impose cette limite. Si
aucune limite n'existe, retirer le plafond du parser. La performance de
la simulation doit être traitée dans les composants concernés, pas par
une limite arbitraire dans la syntaxe.

#### Autres améliorations possibles

-   Éviter de découper la même ligne plusieurs fois.
-   Garder des messages d'erreur homogènes.
-   Ajouter des tests pour `0`, valeurs négatives, chaînes, vide, et
    grands entiers.

------------------------------------------------------------------------

### 6.6 `parse_error.py`

#### Fonctionnement réel

`ParseError` hérite de `ValueError` et formate le message comme :

``` text
Line <numéro>: <cause>
```

#### Points forts

-   Simple.
-   Facile à afficher.
-   Hérite de `ValueError`.

#### Amélioration possible

Stocker les informations structurées :

``` python
self.line_number = line_number
self.cause = cause
```

Cela permettrait aux tests de vérifier les données sans analyser le
texte de l'exception.

#### Décision

Petite amélioration utile, sans changer inutilement le format affiché.

------------------------------------------------------------------------

### 6.7 `map_data.py`

#### Fonctionnement réel

`MapData` contient : - `nb_drones: int = 0` - `zones: dict[str, Zone]` -
`connections: list[Connection]` - `start_hub: str | None` -
`end_hub: str | None`

Les listes et dictionnaires utilisent correctement `default_factory`.

#### Amélioration envisagée

Utiliser `nb_drones: int | None = None` pour représenter explicitement
l'absence de déclaration avant parsing.

Avantage : `None` représente « pas encore défini », alors que `0` est
une valeur interdite.

Impact : vérifier tous les usages de `nb_drones` dans le projet complet
avant de changer le modèle. Le ZIP ne contient pas les autres modules du
projet qui pourraient consommer `MapData`.

#### Décision

Amélioration potentielle, mais pas prioritaire tant que les
consommateurs externes ne sont pas inspectés.

------------------------------------------------------------------------

### 6.8 `graph.py`

#### Rôle dans le parsing

Le parsing utilise `Graph.key(first, second)` pour obtenir une clé
identique quel que soit l'ordre des deux zones.

La méthode :

``` python
return (first, second) if first < second else (second, first)
```

est simple et permet de reconnaître les connexions inversées.

#### Évaluation

Le comportement est correct pour la détection de doublons non orientés.

Le seul point architectural est que `map_parser.py` importe `Graph` pour
une fonction utilitaire.

#### Décision

Ne pas refactoriser `Graph` pour le plaisir. Éventuellement déplacer la
fonction de normalisation dans un module neutre si cela réduit
réellement le couplage.

------------------------------------------------------------------------

### 6.9 `zone.py` et `connection.py`

Ce sont des modèles de données simples basés sur `dataclass`.

`Zone` contient notamment : - nom ; - coordonnées ; - type ; - couleur
; - capacité de zone.

`Connection` contient : - les deux noms de zones ; - la capacité de
lien, par défaut `1`.

#### Décision

Pas de refactoring majeur prévu dans ces modèles. Vérifier seulement la
cohérence entre leurs valeurs par défaut et les valeurs que les parsers
produisent.

------------------------------------------------------------------------

## 7. Problèmes prioritaires confirmés

  -------------------------------------------------------------------------------
  Priorité          Fichier                   Problème          Motif
  ----------------- ------------------------- ----------------- -----------------
  Haute             `zone_parser.py`          `max_drones`      Contradiction
                                              refusé sur        avec VII.4
                                              start/end         

  Haute             `drone_count_parser.py`   Plafond de 100    Le sujet dit «
                                              drones            any number »

  Haute             `zone_parser.py`          Bornes X/Y codées Pas de fondement
                                              depuis une carte  dans VII.4
                                              de test           

  Haute             `zone_parser.py`          Regex de          Ne fait pas ce
                                              normalisation     que son
                                              `r"\s*=\*"`       emplacement
                                              suspecte          semble suggérer

  Moyenne           `zone_parser.py` /        Parsing de        Risque de
                    `connection_parser.py`    métadonnées       comportements
                                              dupliqué et       différents
                                              incohérent        

  Moyenne           `map_parser.py`           Validation de     Ordre des
                                              start/end après   mutations à
                                              insertion de zone améliorer

  Moyenne           `map_parser.py`           Règle de          Confirmer sa
                                              chevauchement non source avant
                                              justifiée par     décision
                                              VII.4             

  Moyenne           `map_parser.py` / parsers Reconnaissance    Contrat à
                                              des préfixes      clarifier
                                              dispersée         

  Basse             `map_data.py`             `nb_drones=0`     `None` serait
                                              comme sentinelle  plus explicite

  Basse             `parse_error.py`          Pas d'attributs   Amélioration de
                                              structurés        testabilité

  Basse             `line_reader.py`          Retourne une      Suffisant pour le
                                              liste             volume actuel
  -------------------------------------------------------------------------------

------------------------------------------------------------------------

## 8. Refactoring recommandé : `metadata_parser.py`

### Pourquoi ?

`ZoneParser` et `ConnectionParser` réalisent chacun une partie du même
travail : - vérifier les crochets ; - extraire le contenu ; - découper
les éléments ; - valider `key=value` ; - refuser les valeurs vides ; -
détecter les clés répétées ; - refuser les clés inconnues ; - retourner
un dictionnaire.

Cette logique doit être centralisée.

### Responsabilité proposée

Créer un fichier `metadata_parser.py` avec une classe `MetadataParser`.

Son rôle doit être uniquement la syntaxe générique des métadonnées.

Interface indicative :

``` python
class MetadataParser:
    def parse(
        self,
        block: str,
        allowed_keys: set[str],
        line_number: int,
    ) -> dict[str, str]:
        ...
```

### Ce qu'il ne doit pas faire

Il ne doit pas : - connaître les types de zones ; - convertir les
capacités en entiers ; - décider si une capacité est positive ; -
connaître `start_hub` ou `end_hub` ; - construire `Zone` ou
`Connection`.

Ces règles restent dans les parsers métier.

### Convention à décider

Il faut décider si `MetadataParser` reçoit : - le bloc complet, par
exemple `[color=green]` ; - ou uniquement son contenu, par exemple
`color=green`.

Je recommande de lui transmettre le bloc complet afin qu'il soit
responsable aussi de la vérification des crochets. Il faut toutefois
définir clairement comment le bloc est extrait de la ligne avant
l'appel.

### Grammaire à clarifier

Le code actuel n'est pas cohérent sur les espaces autour de `=`.

Il faut choisir une règle explicite et tester : - `color=green` -
`color =green` - `color= green` - `color = green`

Ne pas accepter ou refuser ces variantes par accident.

------------------------------------------------------------------------

## 9. Reconnaissance des déclarations

Aujourd'hui : - `DroneCountParser` possède `is_declaration()` ; -
`MapParser` utilise `split(":", 1)` pour déterminer le mot-clé ; -
`ZoneParser` vérifie lui-même le préfixe ; - `ConnectionParser` inclut
`connection:` dans sa regex.

Cela fonctionne sur les cartes livrées, mais les responsabilités ne sont
pas uniformes.

### Proposition

Choisir un contrat simple :

-   `MapParser` identifie le type de déclaration et choisit le parser ;
-   chaque parser reçoit la ligne complète ou le contenu, mais le choix
    doit être uniforme.

Ne pas créer un `DeclarationParser` séparé tant que le besoin n'est pas
démontré.

------------------------------------------------------------------------

## 10. Plan de tests à ajouter

Aucun test Python n'étant présent dans le ZIP, il faut créer une suite
ciblée avant ou pendant le refactoring.

### 10.1 Tests de `LineReader`

-   ligne simple ;
-   ligne vide ;
-   commentaire seul ;
-   commentaire après une déclaration ;
-   plusieurs lignes vides ;
-   numéros de ligne physiques conservés ;
-   fichier inexistant.

### 10.2 Tests de `DroneCountParser`

-   entier positif ;
-   `0` refusé ;
-   valeur négative refusée ;
-   texte refusé ;
-   chaîne vide refusée ;
-   caractères non ASCII refusés si la grammaire reste ASCII ;
-   grand entier : comportement conforme à « any number ».

### 10.3 Tests de `ZoneParser`

-   chacun des trois préfixes ;
-   coordonnées positives, nulles, négatives ;
-   coordonnées signées ;
-   coordonnées décimales refusées ;
-   coordonnées non numériques refusées ;
-   noms avec tiret refusés ;
-   noms avec espace refusés ;
-   caractères autorisés selon le sujet ;
-   type par défaut `normal` ;
-   les quatre types autorisés ;
-   type inconnu refusé ;
-   métadonnées valides ;
-   bloc vide ou crochet manquant ;
-   clé inconnue ;
-   clé dupliquée ;
-   capacité non numérique, nulle ou négative ;
-   `max_drones` ignoré sur start/end ;
-   coordonnées en dehors de `0..23` ou `-2..2` : ne pas rejeter si
    aucune limite générale n'est spécifiée.

### 10.4 Tests de `ConnectionParser`

-   connexion sans métadonnée ;
-   capacité par défaut `1` ;
-   capacité positive ;
-   connexion vers soi-même refusée ;
-   nom avec espace ou tiret refusé ;
-   bloc mal formé ;
-   bloc vide ;
-   clé inconnue ;
-   clé dupliquée ;
-   capacité nulle, négative ou non numérique ;
-   variantes d'espaces autour de `=` selon la grammaire décidée.

### 10.5 Tests de `MapParser`

-   fichier vide ;
-   `nb_drones` absent ;
-   `nb_drones` en deuxième position ;
-   `nb_drones` dupliqué ;
-   start absent ;
-   end absent ;
-   deux start ;
-   deux end ;
-   nom de zone dupliqué ;
-   chevauchement de coordonnées selon la décision projet ;
-   connexion vers une zone inconnue ;
-   connexion déclarée avant une zone ;
-   connexion dupliquée ;
-   doublon inversé ;
-   déclaration inconnue ;
-   carte minimale valide ;
-   commentaires et lignes vides.

### 10.6 Tests d'intégration

Les 11 cartes du ZIP doivent rester acceptées après refactoring, sauf
décision explicite justifiée.

Le test d'intégration doit vérifier : - nombre de drones ; - nombre de
zones ; - nombre de connexions ; - hubs de départ et d'arrivée ; - types
et capacités des zones ; - capacités des connexions.

------------------------------------------------------------------------

## 11. Ordre de réalisation

### Phase 0 --- Baseline

-   [x] Extraire et inspecter le ZIP.
-   [x] Lire les fichiers Python de parsing et leurs modèles.
-   [x] Examiner les cartes d'exemple.
-   [x] Exécuter le parser sur les 11 cartes.
-   [ ] Créer les tests unitaires de référence.
-   [ ] Vérifier les autres sections du sujet pour les règles de
    coordonnées et de chevauchement.

### Phase 1 --- Corrections de conformité

-   [ ] Corriger `max_drones` sur start/end.
-   [ ] Décider et traiter la limite `MAX_DRONES = 100`.
-   [ ] Vérifier les bornes X/Y et les retirer si elles ne sont pas
    spécifiées.
-   [ ] Examiner la règle de chevauchement.
-   [ ] Corriger ou supprimer la regex `r"\s*=\*"` après tests.

### Phase 2 --- Métadonnées

-   [ ] Définir la grammaire exacte des blocs.
-   [ ] Définir le contrat de `MetadataParser`.
-   [ ] Écrire les tests de `MetadataParser`.
-   [ ] Créer `metadata_parser.py`.
-   [ ] Adapter `ZoneParser`.
-   [ ] Relancer les tests et les 11 cartes.
-   [ ] Adapter `ConnectionParser`.
-   [ ] Relancer les tests et les 11 cartes.

### Phase 3 --- Orchestration et modèle

-   [ ] Réordonner les validations dans `_add_zone()`.
-   [ ] Harmoniser la reconnaissance des déclarations.
-   [ ] Harmoniser les erreurs.
-   [ ] Vérifier les consommateurs de `MapData` dans le projet complet.
-   [ ] Décider si `nb_drones` doit passer à `int | None`.
-   [ ] Évaluer le couplage à `Graph.key()`.

### Phase 4 --- Finalisation

-   [ ] Tous les tests unitaires passent.
-   [ ] Les 11 cartes restent acceptées.
-   [ ] Les tests négatifs rejettent les entrées invalides.
-   [ ] Les erreurs sont compréhensibles et localisées.
-   [ ] Aucun comportement supplémentaire n'a été introduit sans
    justification.
-   [ ] Relire les responsabilités de chaque classe.

------------------------------------------------------------------------

## 12. Décisions à ne pas prendre sans vérification

1.  **Limite de drones :** le sujet dit « any number », le code
    impose 100. Vérifier les autres contraintes avant de décider.
2.  **Bornes de coordonnées :** elles sont déduites d'une carte, pas de
    VII.4. Chercher une autre règle du sujet.
3.  **Chevauchement de zones :** présent dans le code, pas dans VII.4.
    Confirmer si c'est une règle voulue.
4.  **Espaces autour de `=` :** définir une grammaire cohérente, ne pas
    laisser les regex décider implicitement.
5.  **Métadonnées start/end :** `max_drones` doit être ignoré
    conformément au sujet.
6.  **`nb_drones=None` :** vérifier tous les consommateurs dans le
    projet complet.
7.  **Générateur de lignes :** pas nécessaire pour l'instant.
8.  **`DeclarationParser` :** pas nécessaire sans gain démontré.

------------------------------------------------------------------------

## 13. Prochaine étape exacte

Avant toute réécriture :

1.  créer des tests unitaires pour figer le comportement actuel ;
2.  vérifier dans le reste du sujet s'il existe des contraintes
    supplémentaires sur les coordonnées et les chevauchements ;
3.  définir la grammaire des métadonnées ;
4.  concevoir et tester `MetadataParser` ;
5.  adapter `ZoneParser`, puis `ConnectionParser` ;
6.  traiter les divergences de conformité identifiées.

**Premier fichier à travailler : `metadata_parser.py`**, mais seulement
après avoir écrit les tests qui définissent précisément le format
attendu.

Ce document est la référence du chantier. À chaque étape, mettre à jour
les cases et ajouter les décisions prises pour éviter de perdre le fil.

---

## 14. Journal d'exécution — mise à jour du 4 décembre 2026

Le travail est maintenant effectué sur une copie extraite de `fly-in-parsing.zip`. Le ZIP d'origine n'a pas été modifié directement.

### Étapes réalisées

- [x] Extraction et inspection du ZIP réel.
- [x] Vérification initiale : les 11 cartes d'exemple sont acceptées par le parser.
- [x] Ajout de tests de référence pour `LineReader`, les parsers spécialisés et les cartes d'exemple.
- [x] Création de `metadata_parser.py` et tests de syntaxe des métadonnées.
- [x] Intégration de `MetadataParser` dans `ZoneParser`.
- [x] Intégration de `MetadataParser` dans `ConnectionParser`.
- [x] Correction de l'ignorance de la valeur `max_drones` sur `start_hub` et `end_hub`.
- [x] Suppression des limites de coordonnées déduites d'une carte d'exemple : le sujet demande des coordonnées entières, sans plage chiffrée dans les passages vérifiés.
- [x] Suppression du plafond arbitraire de 100 drones dans le parser : le sujet indique « any number of drones ».
- [x] Retrait de l'interdiction de partager des coordonnées entre zones : aucune règle de coordonnées uniques n'a été trouvée dans les passages vérifiés du sujet ; les noms doivent être uniques.
- [x] Validation des doublons start/end avant l'insertion de la zone dans `MapData`.
- [x] Passage de `MapData.nb_drones` de `0` à `None` pour représenter l'absence de valeur parsée.
- [x] Ajout de `line_number` et `cause` comme attributs de `ParseError`.
- [x] Simplification de l'extraction du bloc de métadonnées dans `ZoneParser` avec `partition("[")`.
- [x] Ajout de tests pour les connexions inversées, les références à des zones non encore déclarées, les doublons de zones/start et les cas particuliers précédents.

### État des tests

À la dernière exécution : **36 tests passent** avec `python -m unittest discover -s tests -v`.

Les 11 cartes d'exemple passent également après les changements.

### Points encore à vérifier

- [ ] Le modèle `Zone.max_drones` conserve actuellement la valeur `1` par défaut pour start/end, même si la valeur de métadonnée fournie est ignorée. Le sujet indique que start/end n'ont pas de limite de capacité. Vérifier les consommateurs de `Zone` dans le projet complet avant de choisir une représentation explicite de l'absence de limite (`None`, traitement spécial, etc.).
- [ ] Le ZIP ne contient pas le simulateur ni les autres consommateurs de `MapData`; vérifier la compatibilité de `nb_drones: int | None` lors de l'intégration au projet complet.
- [ ] Décider si les erreurs globales sans numéro de ligne doivent garder `ValueError` ou adopter un type dédié.
- [ ] Examiner si les espaces autour du séparateur `:` doivent être acceptés de façon uniforme. Les exemples du sujet utilisent la forme sans espace avant `:`.
- [ ] Faire une passe finale de lisibilité/style et vérifier les imports inutilisés.

### Résultat actuel

Le refactoring est en cours. Les modifications ci-dessus sont présentes dans la copie de travail, pas dans l'archive originale. Le ZIP de travail doit être régénéré après chaque étape validée.
