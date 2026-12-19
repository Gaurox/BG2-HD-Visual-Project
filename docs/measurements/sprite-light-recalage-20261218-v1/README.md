# Pixels clairs intermittents — recalage HD et garde ciblée, Steam dev

- Symptôme QA V07/V08 : `C610 SARPROVF` (NPROHG1/E), `CB00 PRIS02` (NSLVHG1/E). Session 17:51–17:53 : 28/28 IDs HD ×2 et 30 i/s, aucun repli ; défaut visuel sur deux IDs. Réutilisation de la [recette C](../../../pipeline/recipes/creature-native-recalage-r13/README.md).
- Base Steam dev : catalogue `CD0FE6BED956AE8483F7F9A79BDD7FD58E49C6306068A975F68898ADAA32A37A`, DLL v16 `866BF19994A4D2910340EE8ADBED1B07E26D2267A003AA875D38496FFAD78C67`.

## Audit

- 331/331 IDs, 15 familles, 2 427/13 378 feuilles distinctes examinées ; 52 697 créneaux intermédiaires, 74 feuilles sans annexe, zéro erreur. Couverture intégrale des feuilles owners 2/3 (échantillon de 16 créneaux maximum par feuille) et des petites familles indépendantes (tous créneaux). Autres familles : échantillon de deux feuilles par ID au maximum. Palette fixe réelle ou palette de référence Character pour false-color ; détection indicative pour les palettes dynamiques.
- Garde : matière, RGB clair quasi neutre (min ≥190, écart RGB ≤42), îlot 8-connexe de 1–4 texels, couple I/F absent des deux poses natives et pas de pixel clair des poses voisines dans un rayon de deux texels. Les nouveaux couples seuls sont un indicateur de synthèse, sans preuve suffisante de scintillement ; le seuil conservateur limite les modifications supplémentaires.

| Owner | Feuilles examinées | Feuilles candidates isolées | Créneaux candidats |
|---|---:|---:|---:|
| 1 Character | 48 | 0 | 0 |
| 2 MonsterIcewind | 1 115 | 56 | 87 |
| 3 Monster | 1 037 | 246 | 712 |
| 4 Quadrant | 14 | 1 | 2 |
| 5 MultiNew | 20 | 1 | 5 |
| 6 CharacterOld | 7 | 0 | 0 |
| 7 MonsterOld | 91 | 0 | 0 |
| 8 MonsterLayered | 14 | 0 | 0 |
| 9 Ankheg | 12 | 1 | 2 |
| 10 Ogre | 7 | 0 | 0 |
| 11 Wyvern/carrion crawler | 20 | 14 | 204 |
| 12 Ambient | 34 | 7 | 15 |
| 13 Static | 26 | 4 | 14 |
| 14 TownStatic | 18 | 5 | 24 |
| 15 Flying | 4 | 0 | 0 |

- Spatial : contrôle contextuel des quatre parties via centres BAM. `1004 MWYVG1_` : 0 candidat après assemblage sur les deux créneaux signalés ; `1300 MDEMG1_1` : quatre texels indicatifs sur trois créneaux, aucun défaut visuel utilisateur rapporté. Contrat Q3m multipart conservé ; pas de recalage indépendant. Retest visuel H01 prévu.
- Données brutes `.work/clua-sprites-r13/ambient-static-20261218-v1/{family-audit,monster-audit}.jsonl` ; reproduction `pipeline/recipes/creature-native-recalage-r13/audit.py`.

## Production et vérifications

- Owners 12/13 : 31 IDs, 60 feuilles/65 routes, 5 658 intermédiaires recalés, 279 replis pose HD native ; 189 holds recalés, 18 restaurés.
- Garde ciblée owners 2/3/9/11/14 : 322 feuilles supplémentaires, 7 655 créneaux recalés, 510 replis pose HD native, 75 holds restaurés. Analyse intégrale des créneaux des feuilles candidates ; autres créneaux conservés. Indices annexes remappés après retrait des frames non référencées ; natifs avant annexes, géométrie native et palettes conservées.
- Total : 100 IDs, 382 feuilles V7, 387 routes modifiées, 63 482 routes identiques. 136 745 frames HD natives et métadonnées palettes identiques ; sonde moteur 272 452 créneaux natifs, 76 046 intermédiaires vérifiés. Nouvelle empreinte `4580D0013A34C4E931D627BEB3A9744B8664BA9C9BC01A244F272326CF017388`.
- Candidat/rapport/sondes/reçu : `.work/clua-sprites-r13/generalized-light-guard-20261218-v1/`. Installation Steam dev confirmée ; 382 nouvelles feuilles, DLL v16 et INI inchangés. QA visuelle du catalogue corrigé ouverte ; 64 IDs précédemment validés nécessitent un retest ciblé.
- Retour immédiat : `backups/bg2ee-installations/2026-12-18_before-ambient-static-recalage/CreatureSprites-XN.catalog` (SHA parent ci-dessus). Fermer jeu/InfinityLoader avant restauration. Anciennes feuilles conservées. Restauration transactionnelle possible via `install.py restore --run .work/clua-sprites-r13/generalized-light-guard-20261218-v1`.
