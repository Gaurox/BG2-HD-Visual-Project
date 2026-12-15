# RIFE 30 fps — sprites découpés (owners 4 et 5), 2026-12-15 — installé sur Steam dev, QA en jeu à faire

Recette G (pack monstres) sur le sprite **assemblé** : pour chaque slot, toutes les parties d'un groupe natif
(`multipart_groups` des sélections Q3m quadrant / multi_new) sont posées sur un canevas commun (centre de chaque
partie, ordre natif, remplissage RGB après assemblage), un seul milieu RIFE, une seule finition recette G, puis
chaque partie est découpée dans son rectangle gauche natif. Aucun raccord ne peut s'ouvrir entre parties. Tenues de
2 slots ¼ ½ ¾ comme le pack (appliquées seulement si toutes les parties ont les trois frames).

Producteur : `produce.py plan|pairs|sheets|catalog|status` (docstring). Installation : `install.py` du pack monstres
(`--run .work/creature-rife-multipart-20261215-v1 --parent 96339626…`).

| Étape | Résultat |
|---|---|
| Plan | 17 animations, 613 groupes, 5 287 feuilles ; 5 026 paires (dont quarts), 23 237 slots, 4 300 tenues |
| Canevas | jusqu'à 1 408 px (dragons assemblés) ; au-delà de 768, tailles arrondies à 128 (moteurs 896…1408 construits à part) |
| Paires | pilote (wyverne, Démogorgon, dragon rouge) puis reste : 2 661 en 332 s, cache réutilisé |
| Feuilles | 5 228 écrites, 59 sans ajout ; 3 563 tenues appliquées, 737 écartées (une partie sans frame) |
| Catalogue | **`EDF4173C9149004283F8CBFAD28C4AC417AF7FDE4DF1BF5E650E860AB7EE9736`** (parent `96339626…`) |
| Sonde | 1 692 539 slots / 162 508 intercalées, 4 morceaux, OK ; lancement de contrôle OK (4 639 546 frames) |

Pièges rencontrés :
- OpenBLAS multithread appelé depuis le pool de finition : interblocage (CPU 0 %). Le producteur force
  `OPENBLAS/OMP/MKL_NUM_THREADS=1` avant numpy ; `RUN/stacks.log` reçoit les piles toutes les 10 min.
- Finition par partie = 9× le même travail sur 1 400² px : `finish_group` calcule une fois par paire (vérifié
  octet pour octet contre `mp.finish` par partie).
- `sheets` refuse de tourner sur un cache incomplet (les tenues seraient écartées pour de bon).

Défauts visibles au pilote (planches `.work/creature-rife-multipart-pilot-20261215/strip-*.png`) : sur les grands
battements d'ailes, fragments détachés et bouts d'aile coupés au bord du rectangle natif de la partie (limite de la
recette G : découpe dans le rectangle gauche). À juger en jeu.

Créatures de test copiées dans `override` (liste `RUN/qa-cre-installed.txt`) : `QQUA1000/1003/1004/1100/1102/1103/1104`,
`QMUL1200…1208`, `QMUL1300`.

Retour arrière, jeu fermé : `install.py restore --run .work/creature-rife-multipart-20261215-v1` (→ `96339626…`),
puis supprimer de `override` les CRE listés.
