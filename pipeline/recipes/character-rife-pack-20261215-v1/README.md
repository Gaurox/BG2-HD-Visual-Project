# Character RIFE 30 FPS · plan du pack jouable (78 IDs)

`plan.py` : inventaire des paires RIFE uniques des 78 modèles Character, avec un contrôle croisé de trois sources
(BAM vanilla relus dans le jeu, plan de déduplication du 2026-10-01, feuilles HD natives installées).
Il ne lance aucune inférence et n'écrit pas dans le jeu.

```powershell
py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/plan.py
```

Prérequis : catalogue Steam dev `1A4D001D…` installé, `processing-plan.sqlite` et `candidat.json` du lot xBR
du 2026-12-07, run `.work/character-rife-6110-complet-20261214-v1` (périmètre et paires déjà calculées).
Sorties : `.work/character-rife-pack-20261215-v1/{plan.sqlite,summary.json,checks.json}`.
Résultats et contrat de production : [mesures](../../../docs/measurements/sprite-rife-characters-pack-plan-20261215-v1/README.md).

## Production : `produce.py`

Le cache persistant `.work/character-rife-pack-20261215-v1/pair-cache.sqlite` (`results(left,right,desc,payload,origin)`)
garde chaque paire déjà encodée en V7 : descripteur de 568 o et plans compressés. `desc` NULL signifie que la silhouette
est perdue et que le slot reste natif. Toutes les phases sont reprenables.

```powershell
$env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
$env:OPENBLAS_NUM_THREADS="1"; $env:OMP_NUM_THREADS="1"
$pack="pipeline/recipes/character-rife-pack-20261215-v1/produce.py"
py -3.11 -B $pack harvest   # résultats 0x6110 repris des feuilles et oracles, sans GPU (~1 min)
py -3.11 -B $pack pairs     # paires manquantes, groupées par resref représentatif (~45 min GPU estimées)
py -3.11 -B $pack sheets    # une feuille par resref + oracle + rapport dans per-ref/
py -3.11 -B $pack status
```

- `pairs` et `sheets` acceptent `--refs`, et `pairs` accepte aussi `--limit N`. Les moteurs TensorRT et le code RIFE/fit/finish
  sont ceux de la recette `0x6110`, chargés par chemin.
- `sheets` reprend les descripteurs, plans et cycles natifs de la feuille de référence octet pour octet. Il vérifie chaque slot contre
  les clés HD natives et compare les resrefs `0x6110` à leurs feuilles validées.
- Assemblage du catalogue (routes partagées par les 78 IDs), sonde et installation : à écrire.

Validation du 2026-12-14 :

| Test | Résultat |
|---|---|
| `harvest` | 113 435 paires = `done_6110` du plan. 48 132 réapparitions identiques, 0 conflit. Les ~6 000 recalculs du run `0x6110` (éviction LRU) sont identiques octet pour octet |
| `sheets` sur les 628 resrefs `0x6110` | 627/627 feuilles identiques octet pour octet aux feuilles validées en jeu. `CHFB1G11` : 936 frames décodées identiques. Le pilote avait recompressé 90 plans natifs, le pack garde ceux de la référence |
| `pairs` recalculées depuis le nouveau chemin (`CHFB1CA`, `CHFB1G12`, `CHFB1G17`, cache copié) | 690/690 paires identiques octet pour octet aux résultats `0x6110` |
| `pairs --limit 2` | 234 paires réelles (`CDFB1A1`, `CDFB1A2`) en 10,5 s, chargement des moteurs compris, conservées dans le cache |
| `pairs` complet (2026-12-14) | 556 834 paires sur 3 017 resrefs représentatifs en **1 891,5 s (31 min 31 s)**, RTX 5090, 0 erreur. 517 367 calculées, 39 467 gardées au natif (silhouette perdue). Estimation précédente : 45 min |
| Cache après `pairs` | 670 503/670 503 paires du périmètre, dont 54 615 gardées au natif. Fichier de 2 434 629 632 o |
| `sheets` complet (2026-12-14) | 3 770 feuilles en 407,6 s, plus les 628 de `0x6110`, soit 4 398/4 398 resrefs du périmètre. 806 494 intercalées stockées, 1 045 516 slots intercalés. 2 386 191 722 o de feuilles |
| Plafond logique x2 Character | 8 feuilles > 128 Mio. `WQLFSOG1` = 200,5 Mio dépassait les 192 Mio de la DLL `710490EB…`. Suivent `WQSFSOG1` 177,0, `WQLFSG1` 172,2, `WQMFSOG1` 170,6, `WQNFSOG1` 169,3 |
| Frames par ressource | 5 feuilles > 4 096 frames : `WQLFSOG1` 5 046, `WQLF2OG1` 5 014, `WQLFSG1` 4 903, `WQLF2G1` 4 796, `WQSFSOG1` 4 121 |

## DLL du pack

`source-patchee/src/iee/creature_sprite_x2.cpp` : `kMaximumCompactCharacterIndexBytes` 192 → **256 Mio**,
`kMaximumFramesPerResource` 4 096 → **8 192**. Les index de frames sont des `size_t` ; seule la valeur 0xFFFF est réservée (pas d'intercalée).
Build : `pipeline/recipes/creature-interp-30fps-20261214-v1/build.ps1 .work/character-rife-pack-20261215-v1/runtime`.
DLL `4EF8275D4755F6B1A96B256E0E1736C3E5F9FA31CE9ED8C0F335B90BA2E64BC9` (installée par `install.py`).

Remplacée dans les sources le 2026-12-14 par la DLL `42A1C68345208E10E6C7D1BB519F01B9C38244907B6A62DBBA7A63D8287B1892`
(build `.work/character-rife-pack-20261215-v1/runtime-limits`, installée sur Steam dev le 2026-12-14 par `install.py install-dll` ; retour : `install.py restore-dll`, à lancer avant `restore`) : limites converties en gardes de format,
catalogue dimensionné pour toutes les créatures. Décision et chiffres : [`sprite/INTERPOLATION_30FPS.md` · Contrat runtime](../../../sprite/INTERPOLATION_30FPS.md#contrat-runtime-dll).
Sonde du pack complet : 3 567 921 slots natifs, 1 045 516 intercalées vérifiés en 2 min 10 s.

- `iee_tests.exe` passe. Le lancer depuis `engine/InfinityEngine-Enhancer/source-patchee` : depuis un autre dossier,
  9 tests échouent sur des assets de shaders introuvables.
- `probe_large_sheets.py <resrefs>` construit un catalogue de sonde : catalogue installé, plus une route par resref déplacée vers sa feuille du pack.
  Sur les cinq feuilles hors limite : DLL `4EF8275D…` → **12 556 slots natifs, 11 323 intercalées vérifiés** en 1,9 s ;
  DLL `710490EB…` → catalogue rejeté (« invalid catalog component entry »).
## Assemblage : `assemble.py`

`py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/assemble.py` lit le catalogue Steam dev `1A4D001D…` et écrit
`.work/character-rife-pack-20261215-v1/assembled/` (catalogue, `report.json`, `probe-assets/` en liens physiques, `probe-oracle.txt`).
Il n'installe rien.

| Résultat (2026-12-14, 46 s) | Valeur |
|---|---|
| Catalogue | `7A981B137E1E72A9AFF068FBCE7DC12CA24A7B5081F13BEF7808DDA4A48A668F` |
| Routes Character vers le pack | 48 006 (78 modèles), dont 627 routes privées `0x6110` déjà identiques. Une feuille par resref, partagée par ses modèles |
| Autres routes (monstres, `WQ?H6*`, `WQ?ZW*`) | 15 023, sur les mêmes feuilles qu'avant |
| Composants | 10 559 gardés, 3 771 nouveaux, 4 399 retirés (feuilles natives Character et pilote de marche remplacés) |
| Limites | 14 330/16 384 feuilles, 3 602 381/4 194 304 frames, 63 029/262 144 appartenances |
| Sonde DLL `4EF8275D…` | **3 567 921 slots natifs, 1 045 516 intercalées vérifiés** en 1 min 57 s. Un modèle par resref, répartis sur les 78 |

- `CHFB1G11` passe de la feuille pilote `B34597F4…`, validée en jeu, à la feuille du pack `1DECD4A7…`.
  Le contenu décodé est identique, seul l'encodage des plans natifs diffère.

Contraintes du catalogue (pour les prochains assemblages) : retirer les composants et feuilles natifs devenus sans route. Les ajouter sans les retirer dépasserait
  `kMaximumCatalogShards` (16 384) et `kMaximumCatalogFrames` (4 194 304). Tout composant doit rester membre d'une animation,
  et le répertoire doit compter exactement les ressources de ses composants.

## Installation Steam dev : `install.py`

Installateur **dev seulement** : ce n'est pas l'installateur de release, et il ne touche ni payload, ni TP2, ni archive.
`install.py install|restore`, jeu et InfinityLoader fermés. Il exige le catalogue `1A4D001D…` et la DLL `710490EB…` actifs.
Il ajoute les feuilles absentes, puis installe la DLL `4EF8275D…` et le catalogue en une transaction. Les feuilles natives
remplacées restent sur disque. `restore` remet le catalogue et la DLL précédents, puis supprime les feuilles ajoutées.

Installé le 2026-12-14 en 2 min 24 s : 3 771 feuilles ajoutées, 10 559 déjà présentes. Relecture : 3 773/3 773 fichiers
conformes au reçu, toutes les feuilles du catalogue présentes, INI inchangé. Pointeur : `.work/character-rife-pack-20261215-v1/steam-dev-installation.json`.
Validé en jeu par l'utilisateur le 2026-12-15.

## Tenues de 2 slots (`holds.py`, 2026-12-15) — installé sur Steam dev, validé en jeu par l'utilisateur le 2026-12-15

Même règle que le pack monstres `--holds` (troll validé en jeu) : F,F→G devient F, ¼, ½ (copie native avant les
frames de table), ¾, G ; tenues ≥ 3 inchangées. Quarts = milieu RIFE (moteurs Motion 6110) de (F, M) et (M, G), M
décodé du cache du pack. Run `.work/character-rife-pack-holds-20261215` : 4 398 resrefs, 1 194 avec tenues,
284 728 tenues / 178 154 paires (2 810 au milieu natif ignorées) ; 355 698 quarts + 610 natifs en 1 019 s ;
1 178 feuilles réécrites, 284 635 tenues appliquées, 93 écartées par la limite de 128 Mio. Catalogue
`96339626EE094C0B…` = `holds.py catalog --base-catalog <catalogue monstres tenues>` (1 174 feuilles repointées).

```powershell
$env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/holds.py plan|quarters|sheets|status
py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/holds.py catalog --base-catalog <cat>
```
Installation, sonde et retour : README du pack monstres, section Généralisation.
