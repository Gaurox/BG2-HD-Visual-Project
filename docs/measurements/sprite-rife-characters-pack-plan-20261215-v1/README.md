# RIFE 30 FPS · plan dédupliqué des 78 personnages jouables

Préparation du 2026-12-14 (dossier daté du 15) : inventaire seul, sans inférence, installation ni QA.
Script : [`plan.py`](../../../pipeline/recipes/character-rife-pack-20261215-v1/plan.py), 23 s.
Plan : `.work/character-rife-pack-20261215-v1/plan.sqlite`, 159 866 880 o,
SHA-256 `f4492acf3dd4202005c518de7a6a0dafec318f8c27c9e7b085c27e0de2b70054`, local et non suivi.
[`summary.json`](summary.json) · [`checks.json`](checks.json).

## Identité d'une paire

- Unité de calcul RIFE = paire ordonnée de frames HD natives. Une frame HD = `descripteur[:5]` (l, h, centres,
  transparent) + plans `I` + `F`. C'est la clé du cache de `produce.py` (recette `0x6110`).
- Le résultat ne dépend que de la paire : palettes de fit communes REF/DEFAULT/LATIN1–4 et moteur fixe.
  La palette du BAM n'intervient qu'à l'écriture de la feuille. Une paire calculée une fois sert donc à tous
  les resrefs, modèles et slots qui la portent.
- Règles de slots reprises de `produce.py` : fermeture des cycles de marche/repos, frame vide ou placeholder
  → natif, frames identiques → natif.

## Vérifications vanilla (trois sources, 4 510 BAM, 1 564 054 frames, 3 599 209 slots)

| Contrôle | Résultat |
|---|---|
| BAM relus dans le jeu (`chitin.key`/BIF, override contrôlé) | 4 510/4 510, aucun override. SHA brut et canonique = plan du 2026-10-01 |
| Centres, nombre de frames, cycles : jeu = plan SQLite = feuilles HD | 0 écart |
| Géométrie HD = géométrie vanilla, identité source HD = BAM vanilla | 0 écart |
| Relations modèle ↔ BAM : catalogue installé `1A4D001D…` = `model_resources` du plan | 0 écart. Routes hors `0x6110` toutes sur la feuille native de référence |
| BAM entièrement identiques sous des resrefs différents | 737 groupes, 1 752 ressources, 1 015 copies. Mêmes groupes en vanilla et en HD (= plan d'octobre) |
| Une frame HD issue de deux plans d'indices vanilla différents | **0** |
| Frames HD fusionnant des frames vanilla qui ne diffèrent que par le RGB natif | 853 (76 paires) : indices et centres identiques, Q3M identique. Fusion sûre : RIFE ne lit que la frame HD |
| Frames vanilla à indices identiques mais RGB différent restées distinctes en HD | 781 : gardées séparées |

## Volumes

| Base | Paires |
|---|---:|
| Chaque modèle traite ses BAM | 12 625 211 |
| Chaque resref traité une fois | 909 499 |
| **Paires uniques, tous BAM** | **673 313** |
| Dans le périmètre monde (hors `WQ?H6*`, `WQ?ZW*`) | 670 503 |
| Déjà calculées par `0x6110` | 113 435 |
| **Restant à calculer** | **557 068** |
| Paires portées seulement par les codes exclus | 2 810 |

- Économie : −94,7 % contre un traitement par modèle, −26,3 % contre un traitement par resref.
- Restant par canevas : 176 145 × 128, 353 001 × 192, 16 153 × 256, 11 769 × 384 (dont 320 arrondi).
  Les quatre moteurs du run `0x6110` couvrent toutes les tailles.
- Restant par couche : 248 623 paires de corps (~22,6 min), 308 445 paires d'équipement (~22,8 min).
- Estimation : **~45,5 min de GPU** au débit mesuré sur `0x6110` (6,85 Mpx de canevas/s, finition comprise),
  hors assemblage, sonde et QA.
- Partage entre modèles des paires du périmètre : 1 modèle 5 760 · 2–6 modèles 254 630 · 13–16 modèles 308 038 ·
  22–36 modèles 102 075 (36 = équipements `WQS*` des petites races nain/halfelin/gnome, toutes classes et alias LOW).
- 987 resrefs du périmètre n'apportent aucune paire nouvelle : toutes leurs paires sont déjà portées par un autre BAM.

## Contrat pour la production du pack

1. Calculer chaque `pairs.pair_id` du périmètre une seule fois, dans un **cache persistant** sur disque indexé par
   `(hd_left, hd_right)`. Le run `0x6110` avait un cache mémoire LRU de 16 000 paires : 119 395 calculs GPU pour
   113 435 paires uniques, soit environ 6 000 recalculs.
2. Paires `done_6110 = 1` : les reprendre dans les feuilles `0x6110` installées via les oracles
   `per-shard/*.oracle` (`ref cycle slot natif intercalée`), ou les recalculer (~8,7 min) si la reprise coûte plus.
3. Écrire ensuite une feuille par resref depuis `slots(resref, cycle, slot, pair_id)`. Les feuilles et routes sont
   partagées par tous les modèles qui portent le resref. Les routes privées `0x6110` existantes restent valides.
4. La DLL `710490EB…` (plafond logique Character de 192 Mio) reste requise. Le plafond des autres grandes feuilles
   d'armes n'a pas encore été mesuré sur tout le pack.

## Tables de `plan.sqlite`

| Table | Contenu |
|---|---|
| `pairs` | `pair_id`, clés HD et vanilla gauche/droite, canevas, `in_scope`, `done_6110`, nombres de resrefs/modèles/slots, modèles, représentant (`rep_resref`, frames) |
| `resources` | resref, périmètre, modèles, frames, slots, paires uniques, paires dont il est le premier porteur, feuille HD, SHA vanilla |
| `slots` | `(resref, cycle, slot) → pair_id`, 1 167 625 slots intercalables |
