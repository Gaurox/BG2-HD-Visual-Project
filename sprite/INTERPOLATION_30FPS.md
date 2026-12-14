# Sprites créature — interpolation 30 fps, recette G

> Statut 2026-12-14 : candidate hors jeu. Rendu jugé sans défaut visible en vidéo par l'utilisateur
> (marche + attaque MGO1). **Aucun support runtime, aucune installation, aucune QA ingame.**
> Mesures et scripts : [`../docs/measurements/sprite-interp-g-mgo1-20261214-v1/`](../docs/measurements/sprite-interp-g-mgo1-20261214-v1/README.md).

## Recette G (automatique, aucun paramètre par asset)

Entrée : feuille Q3m V7 x2 installée (`I`, `F`, géométrie, cycles), profil et palette du BAM.

1. Décoder chaque frame (`profile.decode`, palette `fitting[0]`, index 0 → α0, index 1 → α127).
2. Par cycle non vide : canevas commun centré sur l'ancre, ancre paire, marge 48 px, minimum 160 px.
   RGB caché = `nearest-opaque-dilate`. Boucle : ajouter la frame 0 en fin. Cycle simple : rien.
3. Topaz `tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2`, entrée 15 fps. Sortie `2k` = ancre
   (ignorée), `2k+1` = intermédiaire `k→k+1`.
4. Corps intermédiaire (α255) = `(0,5·SDF(corps_k) + 0,5·SDF(corps_k+1)) < 0`.
5. Ombre (α127) = ombre de la frame native la plus proche du RGB Topaz (erreur OKLab moyenne sur
   l'union des silhouettes), hors corps.
6. Couleur du corps = paire `(I, code)` canonique la plus proche en OKLab parmi toutes les paires
   matériau du profil (`classes ≥ 3`, 4 partenaires × fractions 0–7 ; KD-tree). Index spéciaux 0/1/2 jamais créés hors ombre.
7. Recadrer sur α>0 avec parité préservée ; `dep = profile.dependencies`, `guide = I`.
8. Feuille V7 via `palette_partner_registry.write` : frames natives inchangées + intermédiaires ;
   cycle = timeline `n0, m0, n1, m1 …` (boucle : intermédiaire de fermeture en fin).

Bouclage supposé : `WK SC SD TW` bouclent ; `A1 A2 DE GH GU SL` simples. Non vérifié dans le moteur.

## Production en série

- Un seul appel Topaz par lot : tous les cycles bout à bout, canevas commun = plus grand du lot ;
  phases de jonction entre cycles ignorées. Topaz est déterministe (écart 0 sur deux appels identiques).
- Grouper par créature ou classe de taille : le plus grand sprite impose son canevas à tout le lot.
- Cache de candidats couleur **par palette** (`fitting[0]` + `table`), jamais par `profile.id` :
  toutes les actions MGO1 partagent l'id 8 avec des palettes différentes (bug du run 1 : points orange).

## Mesures MGO1 (`0xE400`, 20 BAM, 80 cycles)

| | Upscalé seul | + interpolation G | Rapport |
|---|---|---|---|
| Frames | 1 528 | 3 008 | ×1,97 |
| Disque (feuilles V7) | 8 040 067 o | 15 780 005 o | **×1,96** |
| Mémoire (`index_bytes`) | 9 801 008 o | 19 152 960 o | ×1,95 |

- Contrôle du writer : réécriture sans interpolation = octets d'origine exacts, 20/20 feuilles.
- Extrapolation non vérifiée : pack Q3m x2 Icewind 852 327 391 o (1 115 feuilles) → ≈ 1,67 Go.
- Temps : Topaz cycle par cycle 387 s (≈ 4,8 s/appel, fixe) ; groupé 18,6 s (1 560 entrées, canevas
  210×214). Préparation 6 s, encodage 19 s, chargement catalogue ≈ 34 s fixe. Total 79 s.
- Groupé vs cycle par cycle : RGB intermédiaire MAE moyen 5,3/255, p95 9,0, max 15,7 ; identique en
  début/milieu/fin de cycle → effet du canevas, pas de contamination entre cycles. Visuel équivalent.

## Pistes testées

| Variante | Alpha intermédiaire | Résultat |
|---|---|---|
| A | α de la frame gauche (recette zones) | bords décalés, taches de fond |
| B | A + couleurs runtime | palette OK, défauts de A |
| C | α Topaz seuillé {0,127,255} | contours déchiquetés, points noirs |
| D | α de la frame la plus proche | propre ; contour à 15 fps (droite choisie 81/85 sur WK) |
| E/F | fondu SDF corps + ombre (t=0,5 / t Topaz≈0,55) | contour 30 fps ; îles d'ombre |
| **G** | **fondu SDF corps + ombre de D** | **retenue** |
| H | G + couleurs natives sur pixels gagnés (3–7 %) | coutures, aucun gain |

Limites connues de G (zoom ×4 fixe) : hache et pieds flous (Topaz) ; au milieu de l'attaque A1
(transitions 6–14), membres plus rapides que leur épaisseur → bras/tête/hache absents ou bouillie.
Interpolation sélective (transitions lentes seules) abandonnée : exige une analyse par animation.

## Avant tout usage en jeu

- DLL : `creature_sprite_x2::resolve_frame` mappe 1:1 `(cycle, slot natif)` ; aucune phase créature.
  Nécessite une horloge par instance (modèle `AreaAnimationTimelineClock`, déjà généralisée aux effets)
  et un format de catalogue à phases.
- Cadence créature variable (hâte, lenteur, vitesse du jeu, pause) : l'horloge zones suppose un
  `nativeFps` constant.
- Marche : glissement possible si la position monde avance par pas discrets ; non mesuré.
- Mémoire : ×1,95 contre le plafond du catalogue x2.
