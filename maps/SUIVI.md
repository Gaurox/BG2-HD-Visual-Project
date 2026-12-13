# Maps — état courant et réserves

Mise au propre du suivi/nettoyage clôturée : 2026-10-12. Finalisation release locale maps terminée
le même jour ; sources validées et fichiers du jeu conservés.

## Validation finale — 2026-12-07

- **AR0413 — Carte de la zone, correctif validé sur Steam le 2026-12-07.** Capture avant `20261207223708_1.jpg`.
  `ZV0413.TIS` (x1) reprenait les sentinelles noires du TIS vanilla.
  IDs `55–59, 78–80, 82–83, 107–108` redirigés vers le slot natif de l’ID 54 `(2,133,525)`.
  **Prochaine release** — appliquer le delta au `ZV0413.TIS` x1 généré pour l’écran de carte.
  Recette : `python pipeline/recipes/ar0413-zone-map/patch_zv0413.py <original> <sortie>`.
  Fichiers locaux : `maps/AR0413/runs/ar0413-zone-map-sentinel-20261207-v1/`.

- **AR1402 — Rendu de Thaxll’ssillyia validé le 2026-12-08.**
  La silhouette translucide signalée en HD est reproduite en vanilla Steam (capture `20261208005507_1.jpg`).
  Changement officiel du dragon et de son souffle au [patch BG2EE 2.6](https://www.beamdog.com/news/patch-26-launches-today/).

- **AR2300 — Régression signalée le 2026-12-08 au raccord supérieur de `FALL2` (cascade droite).**
  Absente lors des essais précédents selon l’utilisateur. Capture Steam `20261208012917_1.jpg`.
  Les 12 frames Steam sont la réduction BOX ×2 exacte du master ×4 validé. WED/TIS identiques,
  pixels PVRZ différents autour du raccord, notamment les secondaires page 77.
  La comparaison hors jeu montre des blocs supplémentaires avec les PVRZ Steam, même avec `FALL2` en ×4.
  Test A/B installé sur Steam : 5 tuiles secondaires historiques dans `A230077.PVRZ`, animation actuelle.
  Capture après test `20261208013954_1.jpg` : les petits liserés sombres signalés ont disparu.
  Fondu eau fixe → chute conservé des deux côtés. Granulation claire encore visible en haut de `FALL2`.
  Original et delta : `maps/AR2300/runs/fall2-secondary-pvrz-ab-20261208-v1/`.
  Nouveau fondu `FALL2` installé sur Steam pour essai visuel : profil d’alpha du raccord de `FALL1A`,
  couleur lissée dans la bande partiellement transparente. 12 images modifiées, 324 identiques.
  Recette, aperçu et index d’origine : `animations/ressources/FALL2/runs/fall2-top-fade-ar2300-20261208-v1/`.
  Capture `20261208014511_1.jpg` : stipple persistant. `FALL2.BAM` vanilla (195×220) ne correspondait
  pas aux frames HD (195×224), que le moteur sélectionne par dimensions exactes. BAM dérivé historique
  (195×224, SHA-256 `4602BB8B…`) remis en override Steam. Cascade corrigée, rendu installé accepté tel quel par l’utilisateur le 2026-12-13.

- **AR1300 — Pont-levis v5 jour et nuit, validé sur Steam dev le 2026-12-12.**
  Revue finale : animation en lumière de jour sur la carte de nuit. AR1300 n’a pas de WED/TIS de nuit,
  le moteur teinte les tuiles par `m_rgbGlobalLighting` ; le renderer applique cette teinte à `BRIDGE01`
  (`414267b26`). Média refait depuis MiniMax `00551` sans Veda Sparse Attention (`c4ce30d4c`).
  Masquage de la vidéo à l’ouverture de l’écran Carte : bug non reproduit par l’utilisateur, abandonné.
  **Prochaine release** — [candidat v2](../releases/BG2-HD-Upscale/manifests/ar1300-bridge-release-candidate-v2.json).

- **AR1304 — Pont-levis jour et nuit ajouté, validé sur Steam dev le 2026-12-12.**
  Même géométrie et mêmes cellules `BRIDGE01` qu’AR1300 ; tuiles relevées propres (4853–4898).
  Médias AR1300 v5 réutilisés sans recomposition malgré une carte vanilla ≈ 12 % plus sombre ; rendu accepté.
  DLL `6192651b5`. **Prochaine release** — [candidat](../releases/BG2-HD-Upscale/manifests/ar1304-bridge-release-candidate.json),
  médias partagés avec le composant 1200.

- **AR2800 — Grille GATE02 de nuit, validée avec réserve sur Steam dev le 2026-12-12.**
  Carte de nuit repeinte (AR2800N) : la DLL multiplie la vidéo v2 par `night-ratio.bgra` (AR2800N/AR2800),
  flouté dans la zone balayée pour ne pas imprimer la grille ouverte. Rendu « pas parfait mais validable ».
  DLL `8e1eb2cc1`. **Prochaine release** — [candidat](../releases/BG2-HD-Upscale/manifests/ar2800-gate02-night-release-candidate.json).

- **AR2806 — Branches et parasites de nuit, validés sur Steam dev le 2026-12-12.**
  Pas de WED de nuit : la DLL applique la teinte moteur (`0xC86464` la nuit) aux quatre branches et aux
  trois parasites, comme pour AR1300. Médias inchangés. DLL `0c98ffbf6`.
  **Prochaine release** — [candidat](../releases/BG2-HD-Upscale/manifests/ar2806-night-lighting-release-candidate.json).

- **AR2804 — Cascade signalée en revue finale : déjà corrigée** par le raccord x2 validé le 2026-12-10
  (confirmé par l’utilisateur le 2026-12-12). **Prochaine release** —
  [candidat composant 3166](../releases/BG2-HD-Upscale/manifests/ar2804-waterfall-release-candidate.json), entrées vérifiées.
- **AR0011 — Signalement de revue finale retiré** : erreur de saisie (utilisateur, 2026-12-12).
- **AR3017 — Contour de la machine de correction laissé en l’état**, retouche abandonnée par l’utilisateur le 2026-12-13.

### Contrôles après la revue complète des cartes

- [ ] Eau — comparer le rendu sans pluie et sous la pluie, de jour puis de nuit.
- [ ] Cadavres et objets au sol — identifier le procédé d’upscale utilisé pour chacun (xBR ou ReboutCX).
- [x] **Report a Bug** — le curseur Windows en forme de main revient au survol, confirmé par l’utilisateur sur Steam dev le 2026-12-13. La DLL `F38EDBB3…` omettait le gestionnaire `IDC_HAND` de `94d6c4d27` ; DLL recompilée et installée, SHA-256 `906D1E762C67471D4BEF298E5D96FD55E1D63761796CF974A9E8018E994FC2A6`. Gestionnaire intégré au moteur combiné de la bêta r6, qualification Steam du paquet ouverte.

## Release / installeur locaux — terminés le 2026-10-12

- Alpha locale `0.1.0-alpha.6` : 399 variantes (OH6460 via OH8100), 8 566 fichiers maps.
- 64 assemblages actualisés : 63 WED liquides avec décor/contours/TIS/WED et 188 identités
  overlay jour/pluie, plus AR3003. Sources finales copiées à octets constants, 144 preuves QA
  acquises reliées ; aucune nouvelle validation ingame.
- AR3003 : quatre pages du patch réellement installé le 2026-09-06 retrouvées dans `output/` ;
  reçu historique exact, rendu accepté le 2026-10-11. AR0413 : pile finale du 2026-09-28,
  22 fichiers ; AR0516 : contrat WED animation conservé exact.
- Animations/sprites/effets/overlays partagés/renderer conservés. Core possède maintenant
  `[Shaders].EnableWaterOverlayRoute2=true`, `WaterOverlayStrength=1.00`, valeurs du rendu validé.
- Compilation, staging, formats, ZIP, installation/mise à jour/retrait/restauration sur fixtures
  passés ; 33 tests unitaires. ZIP **sans compression** (29 141 entrées ZIP_STORED).
- Rapport : [`../docs/validation/maps-release-status-20261012-v1.json`](../docs/validation/maps-release-status-20261012-v1.json).
  Recette : `../pipeline/recipes/maps-release-finalization-20261012-v1/README.md`.
- Jeu installé inchangé. Publication toujours `blocked` : qualifications réelles Steam/EEex,
  renderer combiné, sauvegardes HD→vanilla, retrait complet et provenance/contact publics.

## Statut : production, QA visuelle, suivi et nettoyage terminés

- Décors : 400 variantes `validated-installed` ; liquides : 63 WED actives acceptées.
- Réserves visuelles AR3003/AR5200/AR2101/AR0604 levées ; dernière passe représentative
  AR0900/AR1000/AR0500, jour/nuit, sec/pause/pluie/cycle jour→nuit→jour validée le 12 octobre.
- Nettoyage des 29 dossiers exécuté ; preuves conservées. **19 dossiers ambigus conservés
  sur décision utilisateur du 2026-10-12**, total mesuré 252 341 371 octets = 252,34 Mo.
  Leur conservation ne leur attribue pas de validation ni de sélection production.
- Aucun travail ingame supplémentaire demandé pour cette clôture. Les conditions non
  observées sur d'autres maps restent explicitement non attestées et facultatives ; classification
  technique/préflight et qualification générale du renderer restent des sujets distincts.
- Cette clôture ne modifie ni les états d'installation ni les états d'intégration release.

## Autorités et portée

| État | Autorité | État enregistré |
|---|---|---|
| Décor x4 | [`../areas.csv`](../areas.csv) | 369 zones + 31 nuits = 400 variantes `validated-installed` ; runs/builds renseignés |
| Traitement liquide | [`../pipeline/water/ingame-map-tracking-v1.json`](../pipeline/water/ingame-map-tracking-v1.json) | 63 WED actifs acceptés ; 4 sans cellule liquide active ; références QA reliées aux 63 WED |
| QA exacte | `../pipeline/water/manifests/*user-qa*.json`, `*validated*.json` | décisions immuables ; réserve acceptée ≠ travail bloqué ; portée météo/variante explicite |
| Registre runtime courant déclaré | `../pipeline/water/route2-registry-current.json` | pointeur distinct de la QA et des états historiques intégrés aux registres d'inférence |
| Anciennes sélections eau | `../pipeline/water/release-tracking-v1.json` | QA du traitement actualisée ; overlay/q/artifacts/runtime = photographie legacy du 2026-09-12, pas preuve des octets actuellement installés |
| Sélection / assemblages release locale | `../releases/BG2-HD-Upscale/manifests/map-release-candidates.csv`, `map-release-assemblies.json` | 399 variantes explicites, inventaires/hashes/sources/QA acquises ; assemblages finaux distincts des sélections legacy |
| Animations / release | `../animations/index/`, `../releases/BG2-HD-Upscale/manifests/` | domaines indépendants ; aucune validation ni intégration déduite du statut décor |

## Réserves visuelles clôturées le 2026-10-11

| Zone | Point conservé | Preuve / limite |
|---|---|---|
| AR3003 | Ancien liseré cyan du raster BC1/PVRZ | Rendu actuel vérifié et accepté par l'utilisateur ; aucune nouvelle correction d'asset déduite |
| AR5200 | Ancienne réserve sur une portion eau hors lave | Map vérifiée, tout est OK selon l'utilisateur ; identification/traitement supplémentaire non demandé |
| AR2101 | Ancienne retouche Photoshop des contours | Rendu actuel vérifié et accepté ; réserve levée |
| AR0604 | Ancien signalement contours du décor | Rendu actuel vérifié et accepté ; réserve levée, AM0604A indépendant |

Preuve : [`qa-retour-ingame-20261011-v1.json`](qa-retour-ingame-20261011-v1.json).

## Observations complémentaires non attestées

| Zones | Point | Portée |
|---|---|---|
| AR0046, AR0204, AR0300, AR1100, AR1200, AR1201, AR1403, AR1607, AR1700, AR1800, AR1901, AR2700 | Anciens signalements de tuiles visibles dans l'eau en pause | Traitements eau ultérieurs acceptés ; observation pause distincte non attestée dans les décisions retenues. Incertitude de clôture, pas diagnostic d'un défaut présent |

## Réserves esthétiques acceptées

| Zones | Réserve retenue | Décision |
|---|---|---|
| AR1604 | Panneaux/décor améliorés mais imparfaits | `../pipeline/water/manifests/wtlake-family-user-qa-20260926-v1.json`, exception AR1604 : « c'est pas parfait mais c'est mieux. on valide. » |
| AR0506, AR1003, AR1004 | Arrondis gaussiens/BC3 résiduels, `spline_fit=0` | manifestes contour `*-contour-user-qa-20260926-v1.json` ; aucune passe plus dure demandée |
| AR1000, AR2000 | Anneaux de pluie WTPOOLR très discrets | manifestes temporels `*-temporal-30fps-user-qa-20260926-v1.json` ; pluie observée, conservée en l'état |
| AR1600 | Liseré cyan-vert résiduel sur échelle/cordages | `../pipeline/water/manifests/ar1600-contour-matte-map-user-qa-20260923-v1.json` ; correction couleur testée et refusée |
| AR2100 | Matte courant conservé | `../pipeline/water/manifests/ar2100-contour-user-qa-20260923-v3.json` ; adaptation CONTOUR-NET abandonnée |
| Contours eau fins | Fin liseré jaune-clair/cyan-vert possible | `../pipeline/water/CONTOUR_MATTE_PIPELINE.md` ; spline fit1 accepté comme C par défaut le 2026-09-25, pas de réserve bloquante universelle |

## Incertitudes documentaires et contrôles distincts

- Décor Watcher's Keep : **26 maps AR3001, AR3003–AR3027 validées explicitement le 2026-09-05**.
  Trace utilisateur retrouvée dans le chat `01a072bf-d5ce-7413-b81c-4600c25678f7` à 21:18:48Z ;
  commit `dae1d9bc`. Les 24 notes sans provenance sont maintenant reliées à
  [`qa-documentaire-20261011-v1.json`](qa-documentaire-20261011-v1.json). Pas de nouvelle QA
  décor nécessaire pour ce lot ; réserve ultérieure AR3003 levée le 2026-10-11. Passes eau AR3024/AR3025
  acceptées ultérieurement (2026-09-28 / 2026-09-25).
- Revue eau : **q 46 validés / 17 pending** ; **pluie 7 validés / 17 pending** ; **nuit 3 validés / 3 pending**.
  `pending` signifie contrôle distinct non attesté ; il n'annule pas les 63 acceptations de traitement.
  q : décisions explicites 2026-09-29 concordantes avec le registre, plus AR3000/AR5203/AR6300 q0,40.
  Pluie : AR1000/AR2000 q0 observés. Nuits : ni météo séparée ni cycle jour→nuit→jour déduits d'une QA générique.
- Retour 2026-10-11 : AR0011, AR0046, AR0046N, AR0204, AR0300 (5 premières lignes eau)
  vérifiées et acceptées au q courant. Pluie, pause et cycle jour→nuit→jour non précisés ;
  leurs états distincts conservés. La revue exhaustive reste facultative, sans blocage de la
  mise au propre ; aucune nouvelle tournée complète demandée.
- Passe finale 2026-10-12 : AR0900/AR0900N, AR1000/AR1000N, AR0500/AR0500N
  acceptées en sec, pause/reprise, pluie/retour au sec et cycle jour→nuit→jour. Ancien symptôme
  pause AR0900 clos ; pluie nocturne AR1000N attestée. Preuve :
  [`../pipeline/water/manifests/water-final-pass-user-qa-20261012-v1.json`](../pipeline/water/manifests/water-final-pass-user-qa-20261012-v1.json).
  Dernière passe demandée terminée ; aucune nouvelle tournée requise pour mettre le suivi au propre.
  Cycles non attestés ailleurs : AR0046N, AR0300N, AR2000N (complément facultatif).
- Sélections eau legacy : **30 preuves + 9 racines payload dans 8 anciens runs WTLAKE** supprimés
  lors du ménage autorisé du 2026-09-26. Cause retrouvée :
  [`qa-documentaire-20261011-v1.json`](qa-documentaire-20261011-v1.json), commande historique et
  résultat `REMOVED_TARGETS=36; ALL_GONE=True`. Chemins/hashes historiques conservés dans
  `release-tracking-v1.json` ; fichiers toujours absents, octets legacy non certifiables.
  Aucune vérification ingame nécessaire pour ces chemins ; QA WTLAKE du 26 septembre disponible.
- Liste précise des contrôles et commandes : [`VERIFICATIONS_INGAME.md`](VERIFICATIONS_INGAME.md).
  Les 4 réserves visuelles nommées sont levées ; la table reste un inventaire de contrôles
  facultatifs q/pluie/nuit/pause, avec variantes et recoupements. Pluie AR1100/AR2500/AR2600/AR2700 :
  déclaration de contrôle au niveau du lot swamp retrouvée ; confirmation nominative possible
  avant de demander une nouvelle visite.
- OH6460 : rendu x4 accepté via le tileset OH8100 installé. Son propre build n'est pas installé,
  car il écraserait OH8100 ; ce n'est pas une QA manquante.
- Préflight décor : classification WT5000A-D AR5000/AR5203 et politique WTLAVA-D à réconcilier avec
  les sélections ; traitements visuels acceptés. Détails : `../pipeline/PROBLEMES_A_RESOUDRE.md`.
- Performance/transition renderer : qualification générale distincte des acceptations visuelles ;
  aucune performance finale ni compatibilité release déduite ici.
- Nettoyage exécuté 2026-10-12 : [`NETTOYAGE_RUNS_20261012.md`](NETTOYAGE_RUNS_20261012.md),
  reçu `cleanup-executed-20261012-v1.json`. 14 217 médias/binaires retirés des 29 dossiers
  autorisés, aucun échec ; 4,454 Go logiques, 3,396 Go d’allocation associée après liens physiques.
  **Espace libre sur G : +2,980 Go pendant l’opération** (delta incluant l’activité du volume).
  822 fichiers conservés vérifiés par SHA256 ; 19 cas ambigus et 650 dossiers sélectionnés/acceptés
  ou dépendances conservés. Décisions QA et travail validé inchangés ; release non modifiée par
  ce nettoyage. Manifestes des essais retirés conservés, sans prétendre que leurs binaires existent.
  Décision finale utilisateur : garder les 19 cas ambigus (252,34 Mo) ; aucune suppression
  supplémentaire à planifier pour ces dossiers.

## Mentions dépassées remplacées

- « NON injecté », « QA à faire », « en attente » supprimés lorsqu'une installation/acceptation
  ultérieure est déjà consignée ; paramètres et références techniques utiles conservés.
- WTLAKE AR0046, AR0300, AR0900, AR0512, AR1604, AR2300 : anciens états ambigus/bloqués remplacés
  par le verdict du lot 2026-09-26 ; autres WED du lot reliés à la même preuve.
- AR2300 : repagination stable validée 2026-09-05, correction locale validée 2026-09-06 ; le crash
  historique n'est plus présenté comme un défaut courant.
- AR3000 : runtime + raccords RGB validés 2026-10-11,
  `../pipeline/water/manifests/ar3000-runtime-and-all-rgb-edges-user-qa-20261011-v1.json` ; météo non spécifiée.
- AR1000N : débordement de noms PVRZ corrigé/revalidé 2026-08-18 ; ancien risque latent clos.
- AR0601 / AM0602J : ancienne réserve de boucle levée, QA 2026-09-02 ;
  `../animations/index/qa-decisions/AM0602J/2026-10-11-preserved-historical-am0602j-v1.json`.
