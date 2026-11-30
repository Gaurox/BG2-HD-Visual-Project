# Suivi des animations personnalisées de carte

[Documentation](README.md) · [Index de production](index.json) · [Inventaire des candidats](inventaire-candidats-20261129.html)

Mettre à jour la ligne de l’asset au changement d’état. Le statut **Validé** indique une acceptation utilisateur dans le périmètre du reçu QA. L’index référence la production et, selon l’asset, le candidat release.

## Validés en jeu

| Zone | Objet WED | Périmètre validé | QA utilisateur |
|---|---|---|---|
| AR0204 | `BRIDGE01` | Tablier, son, blocage du déplacement, cadrage et HUD | [Vidéo](../AR0204/qa/ar0204-bridge-video-20261129-v1.json) · [Déplacement](../AR0204/qa/ar0204-bridge-movement-20261129-v1.json) · [Cadrage](../AR0204/qa/ar0204-bridge-framing-20261129-v1.json) |
| AR1300 | `BRIDGE01` | Pont-levis de de’Arnise v2 | [QA](../AR1300/qa/ar1300-bridge-video-20261128-v2.json) |
| AR1504 | `TRAP01` | Ouverture et fermeture du mur | [QA](../AR1504/qa/ar1504-trap-video-20261129-v1.json) |
| AR1512 | `TRAP01` | Fermeture et ouverture des deux rangées de blocs · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar1512-trap-release-candidate.json) | [QA](../AR1512/qa/ar1512-trap-video-20261129-v1.json) |
| AR1514 | `TRAP01` | Fermeture et réouverture du mur via la console · [Production v1](../AR1514/runs/ar1514-trap-video-20261129-v1/media.json) · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar1514-trap-release-candidate.json) | [QA](../AR1514/qa/ar1514-trap-video-20261129-v1.json) |
| AR2800 | `GATE02` | Grille du palais v2 | [QA](../AR2800/qa/ar2800-gate02-video-20261129-v2.json) |
| AR2806 | `VINE 2` | SeedVR2 vidéo x4, 4096 × 1792 à 24 i/s, 7,98 Mo avec WAV, fondus 0,5 s · Steam dev | [QA](../AR2806/qa/ar2806-vine2-x4-20261130-v1.json) |
| AR2806 | `VINE 3` | Croissance de la branche-pont · version du 29 novembre | [QA](../AR2806/qa/ar2806-vine3-video-20261129-v1.json) |
| AR2806 | `CREAT 1` | Parasite 1, attente et mort | [Attente](../AR2806/qa/ar2806-parasites-idle-validated-20261129-v1.json) · [Mort](../AR2806/qa/ar2806-parasite1-death-20261129-v1.json) |
| AR2806 | `CREAT 2`, `CREAT 3` | Parasites 2 et 3, attente et mort | [Attente](../AR2806/qa/ar2806-parasites-idle-validated-20261129-v1.json) · [Mort](../AR2806/qa/ar2806-parasites23-death-20261129-v1.json) |
| AR2900 | `EYE01` à `EYE05` | Pétrifications sous les sprites, fondus elliptiques · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar2900-eyes-release-candidate.json) | [QA](../AR2900/qa/ar2900-eyes-video-20261130-v1.json) |
| AR3017 | `GLASS01` | Bris de la cloche de Carston | [QA](../AR3017/qa/ar3017-glass01-video-20261129-v1.json) |
| AR3021 | `EGG01`, `EGG02` | Ouverture des capsules sous les sprites, Huile rouge (`PLOT04B`) · [Candidat release](../../releases/BG2-HD-Upscale/manifests/ar3021-eggs-release-candidate.json) | [QA](../AR3021/qa/ar3021-eggs-video-20261129-v1.json) |

## En cours et candidats

| État | Zone | Objet WED | Décor ou événement |
|---|---|---|---|
| Production v2, QA à consigner | AR2100 | `TRAP` | [Piège de l’Ombreterre](../AR2100/runs/ar2100-trap-video-20261129-v2/media.json) |
| À ne pas traiter | AR3000 | `DOME01` | Coupole de la Tour de Garde déjà animée par `AM3000A.BAM`, HD x4 à 30 i/s [validée en jeu](../../animations/index/qa-decisions/AM3000A/2026-09-18-accepted-am3000a-ar3000-fade36-straightrgb.json) · [Deux poses WED](../AR3000/runs/dome01-faisabilite-20261129-v1/AR3000-DOME01-ouvert-ferme.png) |
| Écarté | AR1401 | `CRYSTAL` | Extinction native jugée suffisante · [Références préparées v2](../AR1401/animations/CRYSTAL/references/ar1401-crystal-minimax-20261129-v2) · FL2VA, `4:3 (Standard)`, `3.8` MP, multiple `32`, `2304 × 1728` · rectangle x1 `(462, 1030, 576, 432)` en x, y, l, h |
| Présélection | AR1404 | `CRYSTAL` | Éclairage du cristal dans les ruines du temple |
| Présélection | AR2800 | `GATE01` | Autre grille du palais |
| Présélection | AR2804, AR2805 | `TREE01` | Apparition des fruits de l’Arbre de Vie |
| À faire sur demande · lot x4 | AR2806 | `VINE 1`, `VINE 3`, `VINE 4` | Reprendre en un lot le procédé validé sur VINE 2 · SeedVR2 vidéo x4, mêmes réglages d’encodage avec poids rapporté au clip, fondus 0,5 s · [Recette de reprise](../AR2806/README.md#reprise-vine-1-3-et-4-en-x4) |
| Présélection | AR3017 | `DOOR01` à `DOOR06` | Grilles du niveau de Carston |
| Présélection | AR3019 | `DOOR01` à `DOOR06` | Grilles des derniers sceaux |
| Présélection | AR4500 | `ROOM 1` à `ROOM 5` | Transformations des salles du Plan de Poche |
| Présélection | AR6200 | `DOOR01` à `DOOR03` | Vasques du Trône de Bhaal |
| Présélection | OH4220 | `LIFT` | Ascenseur |
| Présélection | OH7000 | `DOOR04` | Paroi violette de la quête d’Hexxat |
| Présélection | OH8100 | `DOOR0023` | Porte du coffre des Fosses Noires |

Décision utilisateur · écran de la Sphère planaire hors périmètre.
