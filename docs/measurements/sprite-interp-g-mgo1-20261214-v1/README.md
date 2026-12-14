# Interpolation 30 fps recette G — gobelin MGO1 (`0xE400`)

Recette et décisions : [`../../../sprite/INTERPOLATION_30FPS.md`](../../../sprite/INTERPOLATION_30FPS.md).
Source : génération Q3m V7 x2 Icewind `docs/measurements/q3m-icewind-full-x2-20261006-v1/` (lecture seule).
Hors jeu ; aucun fichier du jeu, catalogue, index ou release modifié.

## Fichiers

| Fichier | Contenu |
|---|---|
| `report-per-cycle.json` | run cycle par cycle, 20 BAM : octets/frames natif vs G ; `topaz_s=0` = sorties Topaz réutilisées du run 1 (387,2 s mesurés) |
| `report-batched.json` | run groupé un appel Topaz : temps, octets, écart RGB vs cycle par cycle |
| `wk-variant-d-picks.json` | MGO1WK : frame native la plus proche par transition (L/R, erreurs OKLab) |
| `wk-variant-h-stats.json` | MGO1WK : part du corps Topaz / une native / aucune |
| `a1-variant-g-report.json` | MGO1A1 : côté le plus proche, MAE max des ancres Topaz |
| `previews/` | zooms ×4 : `wk-cycle2-ABC`, `wk-cycle2-DEF`, `wk-cycle0-DEG`, `wk-cycle2-DGH`, `a1-cycle{0,2}-G`, `batched-vs-per-cycle-wk-cycle2`, relecture feuille `leaf-readback-sde-cycle6` |
| `scripts/` | copies des scripts exécutés depuis `.work/sprite-interp-*-20261214/` (chemins `.work` codés en dur) |

## Scripts

| Script | Rôle |
|---|---|
| `interp_test.py` | extraction WK, Topaz, variantes A/B/C, helpers OKLab/requant (table b=0 seulement) |
| `variant_d.py`, `variant_e.py`, `variant_g.py`, `variant_h.py`, `zoom.py` | variantes D–H et zooms |
| `run_g_a1.py` | G sur MGO1A1 (cycle simple) |
| `run_all.py` | G sur les 20 BAM, encodage V7 complet (4 partenaires), écriture feuilles natives + interp |
| `run_batched.py` | idem, un appel Topaz ; écart vs cycle par cycle |
| `check_leaf.py`, `cmp_batched.py` | relecture/décodage des feuilles écrites |

Python : `config://chainner_python`, `PYTHONPATH=pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1`.
Feuilles produites (≈ 16 Mo) non suivies : `.work/sprite-interp-mgo1-full-20261214/{leaves,batched/leaves}/`.
`report-run1-cachebug.json` (non copié) = run avec cache palette par `profile.id`, invalide.
