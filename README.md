# Territoires Access — Projet géospatial TTAH

**Cartographie, appariement bilingue et analyse de l’accessibilité territoriale**

> Région Tanger–Tétouan–Al Hoceïma, Maroc · Équipe **SYNEX**

![Python](https://img.shields.io/badge/Python-3-blue?logo=python&logoColor=white) ![OpenStreetMap](https://img.shields.io/badge/OpenStreetMap-Géospatial-green?logo=openstreetmap) ![Équipe](https://img.shields.io/badge/Équipe-SYNEX-174A70)

## Table des matières

- [Présentation](#présentation)
- [Objectifs](#objectifs)
- [Sources de données](#sources-de-données)
- [Méthodologie](#méthodologie)
- [Architecture du projet](#architecture-du-projet)
- [Installation et démarrage](#installation-et-démarrage)
- [Gestion et traçabilité des données](#gestion-et-traçabilité-des-données)
- [Documentation technique](#documentation-technique)
- [Équipe et auteurs](#équipe-et-auteurs)

## Présentation

**Territoires Access** est un projet d’analyse géospatiale consacré à l’accessibilité des équipements scolaires et sanitaires dans la région Tanger–Tétouan–Al Hoceïma (TTAH).

Il repose sur le croisement des registres institutionnels, des données OpenStreetMap (OSM) et des référentiels géographiques des huit provinces de la région. Il associe audit des données, appariement bilingue arabe/français, validation spatiale et évaluation de l’accessibilité afin de contribuer à une meilleure compréhension des disparités territoriales.

## Objectifs

- Centraliser et structurer les données géographiques et institutionnelles.
- Nettoyer et harmoniser les référentiels scolaires et sanitaires.
- Apparier les établissements à partir de leurs dénominations en arabe et en français.
- Vérifier la cohérence géographique des équipements recensés.
- Évaluer l’accessibilité territoriale aux services essentiels.
- Produire des cartes, des tableaux et des rapports exploitables pour l’aide à la décision.
- Garantir la traçabilité des traitements et la reproductibilité des analyses.

## Sources de données

| Source | Description | Utilisation |
| --- | --- | --- |
| HCP / RGPH | Haut-Commissariat au Plan et Recensement général de la population et de l’habitat | Référentiels démographiques et territoriaux |
| MENPS | Ministère de l’Éducation nationale, du Préscolaire et des Sports | Registres des établissements scolaires |
| MSPS | Ministère de la Santé et de la Protection sociale | Registres des équipements sanitaires |
| OpenStreetMap (OSM) | Données géographiques collaboratives | Localisation et rapprochement spatial |
| Référentiel provincial | Limites géographiques des huit provinces de TTAH | Contrôle de cohérence spatiale |

## Méthodologie

```mermaid
flowchart TD
    A[Collecte des données] --> B[Audit et nettoyage]
    B --> C[Harmonisation des référentiels]
    C --> D[Appariement bilingue arabe / français]
    D --> E[Validation spatiale]
    E --> F[Analyse de l'accessibilité]
    F --> G[Cartes, tableaux et rapports]
```

Les traitements visent à préserver les sources originales, à identifier les incohérences et à documenter les opérations de rapprochement et de validation avant l’exploitation analytique des données.

## Architecture du projet

```text
projet/
├── config/              # Configuration centralisée (settings.py)
├── data/
│   ├── raw/             # Sources brutes originales immuables
│   ├── interim/         # Données intermédiaires
│   ├── processed/       # Référentiels nettoyés et structurés
│   └── external/        # Référentiels géographiques externes
├── notebooks/           # Exploration et préparation des données
├── src/                 # Modules Python réutilisables
├── scripts/             # Scripts exécutables en ligne de commande
├── tests/               # Tests unitaires automatisés
├── outputs/             # Cartes HTML et tableaux Excel
├── reports/             # Rapports d'avancement et rapports interactifs
├── docs/                # Documentation technique
└── archive/             # Archives et sauvegardes isolées
```

## Installation et démarrage

### 1. Prérequis

- Python 3 et pip.
- Une copie locale du projet et les données nécessaires aux traitements.

Exécuter les commandes suivantes depuis la racine du projet.

### 2. Installation des dépendances

```bash
python -m pip install -r requirements.txt
```

### 3. Exécution des tests unitaires

```bash
python -m unittest discover tests/
```

### 4. Exécution du contrôle géographique spatial

```bash
python scripts/controle_geographique_709_google.py --boundary data/external/provinces_ttah.geojson
```

### 5. Consultation des livrables

| Emplacement | Contenu |
| --- | --- |
| `outputs/maps/` | Cartes géographiques HTML |
| `outputs/tables/` | Tableaux Excel |
| `reports/` | Rapports d’avancement et rapport interactif |
| `data/processed/` | Référentiels traités, notamment `referentiels_geo/` et `official_list/` |

## Gestion et traçabilité des données

- `data/` constitue l’emplacement canonique des données actives.
- Les sources brutes de `data/raw/` doivent rester immuables.
- Les doublons exacts vérifiés de `data-hcp/` ont été déplacés vers `archive/data-hcp/`.
- Les empreintes et chemins des fichiers déplacés sont consignés dans [`archive/duplicate_file_migration.csv`](archive/duplicate_file_migration.csv).
- Les fichiers divergents ou uniques restent dans `data-hcp/` tant que leur statut n’a pas été arbitré.
- Les scripts actifs utilisent `data/raw/education/verification/` pour les sources de vérification scolaires.

## Documentation technique

| Document | Contenu |
| --- | --- |
| [Audit du projet](docs/audit_projet.md) | État des lieux et audit |
| [Architecture du projet](docs/architecture_projet.md) | Organisation technique |
| [Nettoyage des données](docs/nettoyage_donnees.md) | Préparation et harmonisation |
| [Historique des modifications](docs/historique_modifications.md) | Suivi des évolutions |
| [Prochaines étapes](docs/prochaines_etapes.md) | Perspectives de développement |
| [Rapport interactif](reports/rapport_audit_architecture.html) | Audit et architecture au format HTML |

## Équipe et auteurs

### SYNEX

| Auteur |
| --- |
| **EL KARKOUB AYOUB** |
| **Hajar Lebyed** |
| **Aya Majjati** |

## Remerciements

L’équipe SYNEX remercie les organismes producteurs des données institutionnelles ainsi que les contributeurs OpenStreetMap pour les ressources mobilisées dans ce projet.

---

**SYNEX — Territoires Access** · La donnée géospatiale au service de l’aide à la décision territoriale.
