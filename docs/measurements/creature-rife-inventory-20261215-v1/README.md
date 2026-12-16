# Inventaire RIFE 30 fps — créatures non-Character (2026-12-15)

Lecture seule, aucune inférence. Script : `py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/inventory.py`
(51 s, 16 workers). Sorties complètes `.work/creature-rife-inventory-20261215-v1/` (dont `resources.json`, 8 868 lignes).

Sources croisées : catalogue Steam dev `7A981B13…` + 9 820 shards installés (SHA/CRC/taille vérifiés, 0 écart) ;
BAM vanilla du jeu (override puis KEY/BIF) ; palette de décodage de la recette G (index xBR puis plan source ;
kind 1 = palette REF partagée).

## Périmètre

253 animations non-Character · 8 868 resrefs · 1 183 883 frames natives · 2 968 532 slots.
Identité de paire = (palette, profil, frame HD gauche, frame HD droite) ; frames HD identiques jamais calculées
(305 697 slots). Naïf par resref 345 820 → **219 714 paires uniques**.

| Statut | Animations | Paires | Slots | GPU estimé* |
|---|---:|---:|---:|---:|
| à faire (recette G) | 230 | 188 094 | 411 088 | ~29 min |
| fait (MGO1 `0xE400`, MGLC `0x7F07`, tables 30 fps détectées dans les shards) | 2 | 2 464 | 3 121 | — |
| multipart (owners 4 et 5) | 17 | 21 198 | 149 051 | ~8 min |
| réservé (Solar `0x7F3B`, Deva `0x7F3C`) | 2 | 7 958 | 14 713 | — |
| format non lu (Doom Guard `0x6405/0x6406`, feuilles V9) | 2 | — | — | — |

*Débit du pack Character (6 850 359 px de canevas/s, finition comprise). Le surcoût par animation de la recette G
(décodage, ajustement couleur) n'est pas mesuré sur ce volume.

## Par owner (animations à faire / paires dont l'animation est premier propriétaire)

| Owner | Profil | Anim. | Paires | Remarque |
|---|---|---:|---:|---|
| 2 | monster_icewind | 39 | 62 149 | fermeture WK/SC/SD/TW interpolée |
| 3 | monster | 74 | 91 565 | |
| 6 | character (PNJ : Drizzt, moine, squelette, Sarevok, Elminster, Doom Guard) | 5 | 25 074 | feuilles Character kind 1 avec fractions : relève plutôt du producteur Character que de la recette G |
| 7 | monster (anciennes familles 0x7xxx) | 46 | 6 751 | |
| 8–15 | familles 2000/8000, 3000 (ankheg), 9000, A000, C000, B000, 4000, D000 | 66 | 18 977 | aucun CRE de test connu |
| 4 | monster_quadrant | — | 3 625 | multipart |
| 5 | multi_new (dragons, Démogorgon) | — | 17 573 | multipart, 519 867 frames natives |

Taille de feuille après interpolation : max 2 792 frames (`0x7F3D`), sous l'alerte de 8 192.
Aucun shard partagé avec les personnages : rien du pack Character n'est recalculé.

## Contrôles (`checks.json`)

- 0 vanilla manquant, 0 shard divergent du catalogue.
- 370 BAM vanilla refusés par le décodeur strict (« cycle references missing frame ») ; 3 070 cycles dans
  59 animations pointent au-delà de la table de frames, côté vanilla comme côté HD. Le producteur doit les laisser
  natifs : la recette G actuelle planterait (`r['frames'][fi]`).
- 48 resrefs kind 0 sans palette BAM dans l'index (`CSHD*` de `0x6400`, `SSHD*` de `0x6404`) : à résoudre avant
  owner 6.
- 54 frames vanilla identiques produisent deux frames HD différentes : calculées deux fois, sans risque.
- 725 123 frames HD partagées par des frames vanilla de RGB différent : attendu, les plans HD sont des index ;
  la palette fait partie de l'identité de paire.

## Avant production

1. Producteur monstres : runner RIFE généralisé (sélection d'IDs, tailles moteur 128→704) + cache global par
   paire, sur le modèle du pack Character ; cycles invalides laissés natifs.
2. Owner 6 : choisir producteur Character vs recette G ; palettes `CSHD/SSHD` ; format V9 Doom Guard.
3. Multipart (owners 4/5) : assembler les parties avant interpolation ([pipeline multipart](../../../pipeline/SPRITES_Q3M_MULTIPART.md)) ; lot séparé.
4. Solar/Deva : hors lot.

## Audit du jeu installé (2026-12-16, catalogue `A48EECFE…`)

`py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/audit_installed.py` (lecture seule, ~1 min) →
`.work/creature-rife-audit-<date>/{summary.json,animations.csv,shards-flagged.csv}`. Animations affichables = CRE
(KEY/BIF + override, offset 0x28) + opcode 53 des SPL/ITM/EFF ; feuille interpolée = dernier cycle
`[0xFFFF, 0xF30F, nc]` ; une feuille sans table est expliquée par le run qui l'a produite.

| Résultat | Valeur |
|---|---|
| Animations utilisées par le jeu | 288 : **280 agrandies + interpolées**, 7 sans sprite stock (MDK2 ×3, LIZARD_KING, FIRE_RING_BRIGHT, 0x0002, CHUNKS), 0x0000 |
| Catalogue | 331/331 agrandies + interpolées ; 14 330 feuilles : 13 809 avec table, 7 statiques, 514 sans table expliquées |
| Sans table : paires toutes sans silhouette (natif gardé) | 246 |
| Sans table : images HD successives identiques | 156 |
| Sans table : calques Character `WQ?H6*` / `WQ?ZW*` jamais affichés | 56 + 56 — H6 = armes naturelles de 59 objets portés par des animations monstre ; ZW = `WINGS01`, référencé seulement par `WINGS01B`, aucun CRE/script/sort |
| Inexpliquées | **0** |
