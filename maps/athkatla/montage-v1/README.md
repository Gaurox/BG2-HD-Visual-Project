# Athkatla · montage des cartes extérieures · étape 1

- `athkatla-montage-x1.png` · RGBA 18 268 × 17 276 · rendus jour natifs x1 · espaces intercartes transparents.
- `apercu-secteurs.jpg` · même placement, étiquettes de lecture.
- `reprises-de-decor.jpg` · extraits côte à côte, numéros ci-dessous.
- Bannière conservée · `interface/startup-splash/bg2hd-startup-splash-v4-athkatla-planar-sphere.png`.

## Placement

Source des huit ancres · `WORLDMAP.WMP` de BG2EE, `data/Default.bif`, fond `WORLDMAP`. Source des pixels · `maps/<AR>/rendus-x1/tuiles-principales/<AR>-tuiles-principales-x1.png`. Extensions intérieures et souterraines hors périmètre.

`centre PNG = 52 × (X, Y WMP) − (2240, 2308)` · écartement de montage choisi pour laisser du vide entre les rendus · orientation native, sans rotation ni changement d’échelle. Les ancres WMP donnent les positions relatives, les distances restent approximatives. Le pont se situe au centre-est entre les deux rives, les portes à l’est, la promenade côté sud-ouest en retrait des quais.

| Resref | Secteur | Ancre WMP X,Y | Origine PNG X,Y | Dimensions x1 |
|---|---|---:|---:|---:|
| `AR0900` | Quartier du Temple | 168, 85 | 3936, 192 | 5120 × 3840 |
| `AR1000` | Quartier du Gouvernement | 303, 95 | 10956, 712 | 5120 × 3840 |
| `AR0500` | Quartier du Pont | 294, 198 | 10488, 6068 | 5120 × 3840 |
| `AR0020` | Portes de la ville | 360, 218 | 15840, 8548 | 1280 × 960 |
| `AR0300` | Les Quais | 96, 248 | 192, 8668 | 5120 × 3840 |
| `AR0400` | Les Bas Quartiers | 271, 307 | 9932, 12120 | 3840 × 3072 |
| `AR0800` | Le Cimetière | 363, 324 | 15196, 13452 | 2880 × 2176 |
| `AR0700` | Promenade de Waukyne | 172, 336 | 4144, 13244 | 5120 × 3840 |

## Reprises de décor vérifiées

Comparaison des 28 paires par points caractéristiques SIFT, puis inspection visuelle des groupes retenus. `Δ = point dans A − point dans B`, en pixels locaux x1, arrondi. Décalages relevés séparément du placement WMP.

| Vue | A → B | Δ X,Y | Motif commun |
|---|---|---:|---|
| 1 | `AR0400` → `AR0900` | +2286, +1263 | Toitures, passerelle et terrain des bas quartiers dans l’angle haut gauche du Temple, derrière le mur |
| 2 | `AR0400` → `AR0900` | +2160, −2967 | Autre groupe de maisons des bas quartiers au bord inférieur gauche du Temple |
| 3 | `AR0400` → `AR0800` | −1632, +2415 | Groupe de maisons et de tourelles repris en haut à droite du Cimetière |
| 4 | `AR0500` → `AR1000` | −1294, +1530 | Ensemble de maisons repris en haut à droite du Gouvernement |
| 5 | `AR0500` → `AR0700` | +2408, +2385 | Bâtiment isolé |
| 6 | `AR0800` → `AR1000` | −3815, −642 | Bâtiment isolé |
| 7 | `AR0400` → `AR0500` | −742, +1695 | Toiture et façade |
| 8 | `AR0300` → `AR0400` | +346, −51 | Pan de mur |

Les deux reprises Temple/Bas Quartiers exigent des décalages incompatibles. Les autres extraits retenus montrent des décors réutilisés avec un voisinage différent. Aucun raccord géométrique entre deux cartes entières confirmé. Le montage conserve les huit rendus et les vides, sans génération.
