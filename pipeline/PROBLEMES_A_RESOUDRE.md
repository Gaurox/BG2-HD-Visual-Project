# Problèmes à résoudre

Index facultatif des symptômes encore ouverts. Il ne constitue ni une liste de travaux à effectuer,
ni une gate, ni un ordre de diagnostic. Consulter seulement l'entrée liée à la demande courante.
Les décisions durables sont dans
[`../docs/DECISIONS.md`](../docs/DECISIONS.md) et les preuves moteur dans
[`../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/`](../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/).

## Correctifs validés

- **Grotte d’Adalon (`AR2102`)** — Bordures de tuiles corrigées et validées sur Steam dev le 2026-12-04 · 26 tuiles, 7 pages BC3. [QA](../maps/AR2102/qa/ar2102-exterior-black-20261204-v1.json) · [Candidat release](../releases/BG2-HD-Upscale/manifests/ar2102-exterior-release-candidate.json).
- **Éclats clairs (`SPCHUNKS`)** — Teinte brune HD validée sur Steam dev le 2026-12-03. [QA](../effects/installations/spchunks-palette-20261203-v2/acceptance.json) · [Candidat release](../releases/BG2-HD-Upscale/manifests/spchunks-palette-release-candidate.json).

<a id="proj-motion-001"></a>

## PROJ-MOTION-001 — Déplacement des projectiles

- **Clôturé en dev le 2026-11-28.** Déplacement visuel lissé par image présentée, essais représentatifs à 60 FPS. Simulation, collisions et déclenchements natifs conservés. [Bilan](../projectiles/ETAT_VALIDATIONS.md) · [Candidat prochaine release](../releases/BG2-HD-Upscale/manifests/projectile-motion-release-candidate.json) · [Étude initiale](../projectiles/analysis/deplacement-generalise-etude-20261028-v1/README.md).

## AR0516 — Régression d’occlusion SPHINCT après réinstallation

- **2026-11-28 · réparation confirmée par l’utilisateur en jeu.** Capture Steam avant correction `20261128012045_1.jpg` : deux SPHINCT devant le décor. WED actif `182506C3…425F7A` dérivé du WED validé `8A0AA3CA…2DB1A` : polygones, groupes, lookup et sommets identiques, polygone 49 `0x09` intact.
- Cause de réintroduction : alpha.17 dérive du ZIP Route 2 antérieur au lot SPHINCT x4. Alpha.17–19 livrent le registre x2 `B0B5D132…91BA9` et l’index `6CB252F0…0D47`. Dev : registre validé `44BD0E6D…46357` et fichiers loose du ZIP SPHINCT du 2026-11-23 remis en place sur AR0516, index x2 sauvegardé hors jeu. Reçu : `backups/animations/ar0516-sphinct-x4-20261128-v1/receipt.json`.
- [Sélection obligatoire AR0516](../releases/BG2-HD-Upscale/manifests/ar0516-sphinct-release-candidate.json) après alpha.19. Projection du composant 3002 lors du reconditionnement et contrôle des 195 fichiers, du retrait de l’index x2 et du WED. Le [lot historique](recipes/sphinct-x4-release-20261123-v1/README.md) contient aussi AR0517.

## WORKFLOW-PERF-001 — Délai des tâches locales

- Symptôme : une petite tâche peut dépasser 10 minutes.
- Causes mesurées : contrôles globaux répétés, fallback `full`, double déterminisme, tests sur le
  workspace réel et ~192 Gio/~466 k fichiers locaux dans le worktree.
- Mitigation active : sélection conventionnelle des seuls tests voisins ; préparation sprite locale
  par défaut ; compilation et gates globales réservées à la finalisation explicite.
- Travail restant : déplacer hors du worktree les données temporaires qui pénalisent encore Git.

## EFFECT-FPS-001 — SPIMPFR : cadence moyenne30, alternance de durée des phases

- État au 2026-10-15 : lot33 retimed accepté explicitement ; QA des assets acquise, réserve runtime conservée.
- 4 captures SPIMPFR : 29.8327–29.8636 changements/s ; 116/118 phases présentées (début phase2), aucun fallback, mauvais backing ou saut intérieur. Sur460 durées :228≈33ms,118≈50ms,114≈16.7ms ; rythme3/1 rafraîchissements à60Hz.
- Cause probable : `core/area_animation_timeline.cpp::select` recale `slotStartTicks` à chaque slot natif15FPS ; `calculate_phase` arrondit vers le bas, le seuil33.333ms peut retarder la phase intermédiaire d'un rafraîchissement. Correctif installé avec lot64 : seuil intermédiaire arrondi au rafraîchissement observé, clamp au slot natif, phase monotone et pause/reprise conservée ; tests30/60/120Hz réussis. Nouvelle mesure ingame SPIMPFR encore attendue ; phases initiales0–1 non corrigées par ce changement. Aucune nouvelle interpolation nécessaire pour ce symptôme.
- Preuve : [`analysis.json`](../engine/InfinityEngine-Enhancer/installations/spimpfr-presentation-trace-20261015-v1/runtime-session-20261015T001816-v1/analysis.json) ; [diagnostic](recipes/spimpfr-presentation-trace-20261015-v1/README.md), [acceptation](../effects/batches/lot33-accepted-20261015-v1/acceptance.json). Mesure SPIMPFR seulement ; régularité des32 autres non déduite.

## MAP-PERF-001 — Chargement des cartes x4

- Cause mesurée : attente synchrone dans `CResPVR::Demand` lors des accès de pages PVRZ.
- Prototype courant : phase B2f, désactivée par défaut, un seul slot JIT et quatre revendications
  explicites.
- Preuve disponible : un passage quatre zones, `16/16` observations valides, documenté dans
  [`map-page-offframe-phase3b2f.md`](../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/map-page-offframe-phase3b2f.md).
- Manque : campagnes A/B répétées, contrebalancées, binaire final et cache froid.
- Conséquence : ne pas qualifier ni publier la fonctionnalité à partir du passage actuel.

## MAP-QA-001 — Décors acceptés, réserves et traçabilité

Au 2026-10-11 : `areas.csv` compte 369 zones + 31 nuits = **400 variantes**
`validated-installed` ; aucune carte en attente de QA décor. Cette acceptation porte sur le
**décor x4** ; eau, animations, installation courante et release restent indépendantes.
Réserves et preuves : [`../maps/SUIVI.md`](../maps/SUIVI.md).

AR2300 : crash historique clos par repagination validée 2026-09-05 ; correction locale validée
2026-09-06 ; traitement eau WTLAKE accepté 2026-09-26. Aucune reprise complète déduite.

Points distincts conservés :

| Sujet | Zones | Entrée |
|---|---|---|
| Famille liquide `WT5000A-D` : AR5000 et AR5203 traitées et validées (chaîne eau standard, 2026-09-25/29) ; reste le préflight décor | préflight AR5000/AR5203 | [WATER-005](#water-005--famille-wt5000a-d-ar5000-ar5203-non-classée) |
| Réserves visuelles historiques levées | AR3003, AR5200, AR2101, AR0604 | vérification utilisateur 2026-10-11 : tout OK ; `maps/qa-retour-ingame-20261011-v1.json` |
| Symptôme eau en pause ancien | liste dans `maps/SUIVI.md` | QA traitement acquise ; observation pause distincte non attestée |
| Contours C acceptés ; liseré fin résiduel | familles concernées | [WATER-006](#water-006--refonte-globale-des-contours-c) |
| Animations de zone | état courant propre à chaque ressource | `animations/index/` |

Watcher's Keep : provenance QA retrouvée pour **26 maps AR3001, AR3003–AR3027**, message
utilisateur 2026-09-05 à 21:18:48Z, commit `dae1d9bc` ;
`maps/qa-documentaire-20261011-v1.json`. Incertitude des 24 notes sans référence levée ;
réserve ultérieure AR3003 levée après vérification utilisateur le 2026-10-11. Anciennes références WTLAKE absentes : suppression autorisée
2026-09-26 retrouvée, pas de QA ingame à refaire pour récupérer ces fichiers.
Contrôles restants : [`../maps/VERIFICATIONS_INGAME.md`](../maps/VERIFICATIONS_INGAME.md).

Passe finale 2026-10-12 : **AR0900, AR1000, AR0500, jour et nuit**, acceptées en sec,
pause/reprise, pluie/retour au sec et cycle jour→nuit→jour. Ancien symptôme pause AR0900 clos.
Preuve : `pipeline/water/manifests/water-final-pass-user-qa-20261012-v1.json`.
Dernière passe demandée terminée ; conditions des autres zones non attestées conservées comme
compléments facultatifs, sans nouvelle tournée imposée ni intégration release déduite.

## MAP-RELEASE-001 — OH6460 partage le tileset OH8100

- Le WED `OH6460` pointe sur le tileset `OH8100` : mêmes table de cellules et mêmes maîtres x1
  primaire/secondaire que `OH8100`. Le payload d'un build OH6460 est donc les 56 fichiers
  `OH8100.TIS` + `O8100xx.PVRZ` déjà possédés par le composant `map-oh8100`.
- Conséquence : OH6460 n'a **ni installation ni ligne** dans
  `releases/BG2-HD-Upscale/manifests/map-release-candidates.csv`; l'enregistrer créerait une
  collision de destination. La zone rend déjà en x4 via le composant `map-oh8100`, validé le
  2026-09-04 puis revalidé avec OH6460 le 2026-09-21.
- Le build propre d'OH6460 (octets différents de ceux d'OH8100) reste un candidat non installé sous
  `maps/OH6460/runs/seedvr2-7b-int8-lab-grid-2x5-x4/05_build`. Ne pas l'installer sans décision
  explicite : il écraserait l'asset validé d'OH8100.

## MAP-OVERLAY-001 — Politique WTLAVA-D contradictoire

`releases/BG2-HD-Upscale/manifests/overlay-sources.json` sélectionne le package x4 pour `WTLAVA-D`,
alors que `audit_water_area.py` et `audit_area_preflight.py` le classent encore comme overlay stock.
La release suit son manifeste ; le préflight doit rester considéré ambigu tant que code et manifeste
ne sont pas réconciliés par une décision explicite.

## WATER-001 — Eau par spline

- Le pipeline spline reste le chemin retenu pour les grands contours.
- Des artefacts de diagonales et de raccord peuvent encore nécessiter un réglage par zone.
- Les masques polygonaux restent une solution de repli documentée dans
  [`GEOMETRIC_ALPHA_MASK_CLEANUP.md`](GEOMETRIC_ALPHA_MASK_CLEANUP.md).

## WATER-002 — Portage de la réparation eau native aux autres maps

- AR0900 jour entièrement corrigé et validé par l'utilisateur le 2026-09-12 : composition native,
  WTLAKE périodique, alpha128 central, bandes RGB/alpha des interfaces internes et marges.
- Notice technique et preuves : [`WATER_REPAIR_RUNBOOK.md`](WATER_REPAIR_RUNBOOK.md).
- 2026-09-29 : les 63 WED à eau active sont passées par la chaîne standard (A répare centrales et interfaces), AR6008 comprise (1 centrale, lot marais 2026-09-25) ; toutes validées en jeu.
- Dette technique : orchestrateur paramétré, audits/builder legacy recommandant alpha0.
  Revues q/pluie/nuit distinctes : `water/ingame-map-tracking-v1.json` ; ne pas généraliser les constantes du témoin.
- La configuration Core release impose encore `EnableWaterEffect=true`, contrairement au témoin ;
  intégration release distincte à décider, aucun bundle/payload à reconstruire implicitement.

## WATER-003 — WED timeline WTLAKE : offsets des polygones d'objets

- Cause : insertion60octets dans la timeline sans déplacer les offsets internes des portes.
- Producteurs corrigés par `scripts/water_wed.py` ; AR0204/AR1600 réinstallés et validés ingame
  le 2026-09-12.
- Ancien périmètre hors correctif du 2026-09-12 : AR0300/N, AR0900/N, AR2300. Le traitement
  WTLAKE de ces identités est accepté depuis le 2026-09-26
  (`water/manifests/wtlake-family-user-qa-20260926-v1.json`). Cycle AR0900/N attesté le
  2026-10-12 ; les autres cycles ne sont pas déduits de l'acceptation de lot.
- AR0204 BRIDGE01 a0polygone : offset incohérent corrigé, pas de crash prouvé associé.
- Preuves, reçus et QA : [`water/AR0204_AR1600_REPAIR_20260912.md`](water/AR0204_AR1600_REPAIR_20260912.md).

### AR0204 · traits bleus dans le vide noir — 27 novembre 2026

- Cause : les bandes alpha HD des paires eau/secondaire laissaient filtrer le lac sur le contour du vide opaque vanilla, même avec les pages d’eau de référence.
- Correctif dev : alpha BC3 primaire à 255 et secondaire à 0 sur les bords noirs confirmés par le terrain x1. 45 cellules, 18 pages `A0204*.PVRZ`. RGB, WED, TIS et atlas d’eau identiques.
- Comparatif en jeu au même cadrage : 4 804 pixels bleutés revenus au noir extérieur. [Recette et empreintes](recipes/ar0204-exterior-black-20261127-v1/verification.json)
- **Validé par l’utilisateur le 2026-11-27** — Les traits bleus ont disparu dans la version dev. Intégration des 18 pages à la prochaine finalisation. [Manifeste candidat](../releases/BG2-HD-Upscale/manifests/ar0204-exterior-release-candidate.json)
- Récidive constatée le 2026-11-29. La copie Steam réinstallée avec alpha.19 sélectionnait les 18 empreintes `before`. Le ZIP local alpha.20 r6 a les 18 empreintes `after` dans les octets, le TP2 et le manifeste d'installation.
- Source approuvée `maps/AR0204/runs/ar0204-exterior-black-20261127-v1/05_build/` (argument `--exterior` du producteur alpha.20). Steam dev réparé via `python -B pipeline/recipes/ar0204-exterior-black-20261127-v1/reapply_dev.py` ; [reçu](../backups/maps/ar0204-exterior-20261129T125837352558Z/reapply.json). Réutiliser cette commande après une réinstallation alpha.19.
- [Retest utilisateur validé le 2026-11-29](../maps/AR0204/qa/ar0204-exterior-black-20261129-v1.json), traits disparus après réapplication.

## WATER-004 — AR5200 : partie eau restante hors overlays lave

- QA ingame du 2026-09-15 : `AR5200` validée avec réserve sur une partie eau distincte des
  overlays lave `WTLAVA/B/C/D` (déjà audités `keep-stock`, sans composition native — voir
  `maps/AR5200/runs/seedvr2-7b-int8-none-grid-2x2-x4/00_water_audit/AR5200-water-audit.json`).
- **Clos visuellement le 2026-10-11** : l'utilisateur a vérifié la map et indique que tout est OK ;
  `maps/qa-retour-ingame-20261011-v1.json`. Réserve levée par acceptation du rendu courant,
  sans déduire qu'une correction d'asset a été effectuée. Aucun resref/cellule à rechercher
  ni traitement supplémentaire demandé pour cette ancienne réserve.
- La lave et son contour ont des validations ultérieures (2026-09-24/25/29) ; elles ne désignent
  pas la portion eau distincte signalée le 2026-09-15.

## WATER-005 — Famille WT5000A-D (AR5000, AR5203) non classée

- Rivière brune (overlays 1×1, 8 frames) partagée par AR5000 et AR5203 ; ~720 cellules à flags
  overlay par carte. Préflight : `other-liquid-day` → blocage « liquide non classé »
  (`family-policy-v1.json` : `brown-flowing-wt5000`, `engine_mode: unclassified`,
  `overlay_action: preserve-stock`, route2 bloquée).
- Traitement 2026-09-19 : inférence lancée avec `--allow-blocked-test` (manifeste conserve le
  bloqueur), correction couleur `none`, base x4 avec alpha source restauré, overlays WT5000 non
  installés (stock x1). Runs `maps/AR5000|AR5203/runs/seedvr2-7b-int8-none-grid-2x3-x4`, builds installés.
- QA 2026-09-21 : l'utilisateur valide **l'upscaling x4** des deux zones (`validated-installed`,
  enregistrées en candidats release). Cette acceptation ne porte pas sur l'eau.
- 2026-09-25 : AR5000 traitée par la chaîne eau standard (famille `brown_flow`, A/B/C validés ;
  [TEMPORAL_30FPS_PIPELINE](water/TEMPORAL_30FPS_PIPELINE.md)) : animation 30 FPS, bases rendues à l'alpha
  natif, contours. Raccord vanilla hors tore conservé sur 5 cellules (41–45, rangées 33/34).
- 2026-09-29 : AR5203 retraitée par la chaîne standard (remise à zéro, q0,40, BC3 raffiné) et validée en jeu.
- Reste ouvert : classification dans
  `audit_area_preflight.py`/`audit_water_area.py`/`build_upscaled_area.py` (le préflight décor bloque toujours
  sans `--allow-blocked-test`) ; matériau route2 dédié (non requis : q0 validé).

## WATER-006 — Contours C acceptés, réserves esthétiques

- Décision finale 2026-09-25 : spline fit1 acceptée pour toutes les familles, C par défaut
  (`contour_spline_fit`, `central_water`). Exceptions AR0408/AR0703 : matte antérieur.
- Preuve : `water/manifests/ar5200-contour-user-qa-20260925-v1.json` et manifestes finaux par zone.
  Les anciennes mentions « C provisoire / refonte globale obligatoire » ne définissent plus l'état courant.
- Réserves acceptées : liseré fin jaune-clair/cyan-vert, panneaux AR1604, arrondis
  AR0506/AR1003/AR1004. Liste et portée : `../maps/SUIVI.md` ; géométrie et RGB à distinguer.
- Amélioration éventuelle au cas par cas ; aucune reconstruction globale exigée par ces réserves.
  Essai fit4 + AA AR6300 non retenu ; preuves historiques immuables.

## WTPOOL-001 — Piscines x4

- 2026-09-25 : lot final A+B+C construit, installé et vérifié octet pour octet sur les **13 WED actifs** :
  `AR0408 AR0506 AR0703 AR1000 AR1003 AR1004 AR1100 AR1601 AR2000 AR2000N AR2011 AR2012 AR5010`.
  B = 72 phases / 2,4 s / 30 FPS, matériau 1, q0,70 sec, q0 pluie ; registre cumulatif
  `requests/wtpool-final-30fps-20260925-v1/registry-v3.json`. C = spline fit 1 + `central_water`, sauf
  exceptions gaussiennes AR0408/AR0703/AR0506/AR1003/AR1004. État QA 2026-09-26 : A/B/C validés sur les
  13 cartes ; réserves acceptées : pluie WTPOOLR très discrète sur AR1000/AR2000, arrondi gaussien/BC3
  résiduel sur AR0506/AR1003/AR1004 malgré `spline_fit=0`.
- Pluie AR1000/AR2000 : ARE `AREA_TYPE` porte bien `0x4`; log ingame confirmé sur les deux cartes
  (`weather=true`, pages `YBK9UR00` / `YR06JR00`, q0, 72 images à 30 FPS). Routage correct ; les anneaux
  natifs WTPOOLR sont présents mais très peu contrastés, donc difficiles à distinguer dans l'eau.
- AR1100 : seul slot WTPOOL remplacé ; slot WTSWAM et ses artefacts conservés. AR2000/AR2000N : seules
  zones du lot où la variante pluie est qualifiable en jeu.
- Quatre WED déclarent WTPOOL sans cellule active (`AR0700 AR0700N AR2804 AR2805`) : audités, aucun asset
  WTPOOL à produire. Les surfaces locales ARE/BAM d'AR2804/AR2805 relèvent de la chaîne animation.
- Aucun nouveau raffinement de contour demandé : un matte plus dur risquerait escaliers et franges sombres.
  Les deux runs partiels du lot final ont été supprimés ; conserver les artefacts WTSWAM partagés d'AR1100.

## ALPHA-001 — Liserés de transparence

- Contrôler les bords prémultipliés, les pixels RGB cachés et le filtrage de redimensionnement.
- Une correction globale exige une preuve sur plusieurs familles d'assets.

## ANIMATION-RELEASE-001 — Zones d'animation installées hors release

Compilation du 2026-09-21 : 142 zones d'animation approuvées dans
`releases/BG2-HD-Upscale/manifests/animation-release-candidates.json`. Restent hors release :

| Cause | Zones | Pour les réintégrer |
|---|---|---|
| Preuves QA historiques perdues (ni disque, ni Git, ni archive) ; candidat repassé `validated-awaiting-manifest-approval` sur décision utilisateur | AR0307, AR0329, AR0411, AR0516, AR0603, AR1100, AR1200, AR1600, AR1700, AR2201, AR5200, AR5500, AR6300, OH6400 | QA ingame puis nouvelle décision, ou rétablir `approved-for-release` : `animation_release.py` accepte désormais une approbation legacy scellée dans Git même sans ses preuves subordonnées |
| Aucune décision QA ne couvre la zone | AR0205, AR0308, AR0517–AR0521, AR0604, AR0805, AR0810, AR0811, AR1400, AR2013, AR3003, AR3027, OH5400, OH5500 | QA ingame de la zone |
| Ressources sans QA ni base release | AR0601, AR1008, AR3016 | QA des ressources citées par `animation_release.py` |
| Pas de pack de zone composé | AR0803, AR0809, AR3017 | composer le pack depuis les packs installés, puis `animation_release.py --pack` |

## ANIMATION-QA-001 — Catalogue alpha historique introuvable

- Preuve requise : `animations/index/animation_alpha_corrections.csv`, SHA-256
  `71957CF367ADE35572DA2C2D3C20D89C1574AED3FB416C62C5E542F8B0E5D078`.
- Recherche négative au 2026-09-02 : branches et objets Git, six racines BG2 sous `G:/AI`,
  2 078 fichiers plausibles et cinq archives ZIP.
- Zones bloquées : `AR0309`, `AR0800`, `AR1100`, `AR1200`, `AR1700`, `AR1800`, `AR2000`,
  `AR3000`, `AR5500`, `AR6400`, `OH4000`, `OH6000`, `OH6100`, `OH6400`.
- Résolution : retrouver les octets exacts ou créer de nouvelles approbations QA pour les runs
  courants après contrôle ingame explicite. Ne jamais modifier les approbations scellées existantes.

## ANIMATION-LEGACY-001 — Sources proto de tests AR0602 absentes

- Six références historiques restent sans source : `AM0602C/D/E/G-eau-canvas-feather-x4`,
  `FLAME2S-flamme-luminance-fade-x4`, `FLAME2S-flamme-radial-fade-x4`.
- Elles sont citées uniquement par quatre packs d'essai du run `ar0602-eau-seedvr3b-lab-x4`.
- Ne pas les rediriger vers les prototypes alpha/radial actuels sans preuve d'identité.

## MAP-PROVENANCE-001 — Intermédiaires AR0016/AR0017 absents

- Sorties SeedVR x4 scellées manquantes : SHA-256 `DAA4CD48…` pour `AR0016` et `15CD116C…`
  pour `AR0017`; builds finaux présents.
- Aucune copie retrouvée sous les six racines BG2 ou dans les cinq ZIP inspectés au 2026-09-02.
- Résolution : retrouver les fichiers exacts ou produire de nouveaux runs/builds sans réécrire
  `upscale-01`.

## SPRITE-PROVENANCE-001 — Recettes historiques non snapshotées

- Cinq builds anciens citent des versions disparues de trois jobs mutables ; les générations
  courantes restent séparées et valides.
- Aucune copie correspondant aux cinq SHA-256 n'a été retrouvée dans les copies BG2 ni dans les
  objets Git au 2026-09-02.
- Résolution : retrouver les JSON exacts et les archiver comme snapshots de compatibilité ; ne pas
  modifier les builds historiques.

## SPRITE-SHADER-D7-001 — Portée x1 non qualifiée

- Candidat partiel : x2 `CreatureHD` validé ; zéro bind/draw `fpSprite`/`fpSELECT`, x1 sans différence.
- Cause : les contrats D7 étaient appliqués aux programmes seulement ; le chemin réel restait
  `fpDraw` et ne sélectionnait pas les slots 5/7 dans la scène observée.
- Correctif source : scopes propriétaires créature/objet au sol et mise en file du slot 5 au point
  commun ; HD, x2, tons spéciaux et absence de contrat restent neutres.
- Trace corrective : 64 routes objet au sol vers le slot 5, un draw `fpSprite`, six draws x2
  `CreatureHD`, aucune erreur shader/OpenGL. Le budget borné ne trace pas de propriétaire créature.
- QA utilisateur : effet x1 visible ; profil Dshaders initial rejeté au profit du rendu doux x2.
- Profil soft035/native tracé : 80 routes sol, 48 routes créature, quatre `fpSprite` actifs avec
  `Sharpen=-0.35`, sept `CreatureHD` actifs, aucune erreur. Le halo natif `fpSprite`
  (`uSpriteBlurAmount=5`) reste visible et est rejeté comme contour noir.
- Candidat courant : `d7-20260910-sprite-scope-catmull-x1-samplerfix`, correctif `a8eccd4` ;
  `fpSprite`/`fpSELECT` Catmull–Rom, `Stored`, `Sharpen=-0.35`, couleurs neutres ; `fpSprite`
  `OutlineMode=Dshaders` + rayon `0`, texture HD exclue. Build Release et validation offline 2.7.3
  réussis ; tests refusés. Candidat précédent restauré, installation et reçus vérifiés.
- Trace `21:01:57–21:02:25` : 64 routes créature, deux `fpSprite` en mode 2 et `-0.35`, dont un
  sampler `LINEAR` substitué ; zéro erreur de restauration/shader/OpenGL. Rendu x1 sans halo validé
  par l'utilisateur. Douceur supérieure au x2 expliquée par la résolution source et le rayon du
  noyau en texels, pas par un écart de profil.
- A/B `d7-20260911-all-sprites-soft025-outline071` rejeté : le contour Dshaders `0.71` produit un
  rendu noir incompatible avec les sprites upscalés ; l'effet des pixels de bord semi-transparents
  reste une hypothèse visuelle non démontrée.
- Candidat installé `d7-20260911-all-sprites-soft025-nooutline` : `Sharpen=-0.25`, couleurs neutres
  sur `CreatureHD`/`fpSprite`/`fpSELECT`, aucun contour shader (`fpSprite` Dshaders taille `0`, autres
  profils natifs). Installation vérifiée par le reçu
  `backups/renderer/20260911T154559944738Z-3fd749f7/renderer-install-receipt.json`, ensemble SHA-256
  `2B782BAAA4518BC617E19F3F6BEF6E10632A7BE73125808C1FB5623DA7F50602`. QA ingame en attente.
- Manque : draws Catmull–Rom objet au sol et `fpSELECT`, plus témoin `CreatureHD` dans la même
  session ; ne pas déclarer D7 terminé avant cette couverture.

## ENGINE-UI-001 — États UI personnalisés

Valider séparément survol, clic, disabled, clavier et résolutions prises en charge. Une capture du
menu au repos ne suffit pas.

## SPRITE-MULTIPART-001 — Tuiles vanilla sur les créatures découpées

- Ouvert le 2026-12-17, QA H01 Steam dev, DLL r13 `E93E164D…`. Animations `0x1000`–`0x1004`, `0x1100`–`0x1104`, `0x1200`–`0x1208`, `0x1300` (`MWYV*`, `MTAN*`, `MDR*`, `MDEM*`). Passes vanilla intermittentes, coutures entre tuiles, bouts d'aile coupés (dragon). Lag au chargement de 288 feuilles de dragon, non vérifié.
- Écartés : la 30 i/s (A/B sans interpolation : défaut identique) ; le contenu des feuilles ([mesure](../.work/multipart-sheet-check-20261217-v1/README.md)) ; un Realize hors scope (MPFIX v1) ; `CVidCell::Render` hors scope (MPFIX v2).
- Piste : `MonsterQuadrant::Render` passe par la surface FX logicielle (`0x29E4C0` vers `FXRender` `0x29DF60`). Les parties y sont envoyées en une seule texture, d'où `draws=0` et `replaced 0/4`. Étendre le pont d'occlusion natif aux N parties d'un scope multipart. Détails : [`.work/multipart-hd-fix-20261217-v2/README.md`](../.work/multipart-hd-fix-20261217-v2/README.md).
- Diagnostics : DLL v3 compilée, non testée, sous `.work/multipart-diag-20261217-v1/`.
- 2026-12-17 matin : les « tuiles » sont des liserés aux frontières des tuiles HD dessinées séparément. La composition en une image passe (v4–v6), mais le dessin de v6 affiche des rectangles de sol. MPFIX v7 (vidage des compositions) installé pour le test du soir : [README](../.work/multipart-hd-fix-20261217-v7/README.md).

- MPFIX v8–v10, 2026-12-18 : le dragon reçoit 9 passes FX indépendantes ; composer dans la neuvième casse le dessin. v9 : quad natif `0x415730` + marge 4 texels HD par partie ; masque WED par passe. v10 : repli HD NEAREST si BOX/MIPMAPS indisponible. QA utilisateur `0x1000/1100/1200` : coutures/colonnes disparues ; 241 dessins HD, 0 natif, 37 substitutions NEAREST.
- MPFIX v11 : dragon rouge validé en jeu (120 dessins HD, 0 natif). BAM `MDR13101` frame21 : indice1 noir alpha127 dans le corps ; masque 8-connexe sur les 9 parties, alpha255 uniquement îlots sans contact transparent/bord. 2 811 texels confirmés dans le journal ; ombres extérieures conservées.
- MPFIX v12 : code intégré au moteur ; Steam dev DLL `B0EFA3AF22B89682BE7B2AB15C4E5F7CD8A32F6BDC1ED5A3FCB5BFE8D559A460`, catalogue `04EF48D57E2AE823`. Traitement des 9 IDs MonsterMulti `0x1200..0x1208` ; contrôle hors jeu pose21 pour chaque variante (2 811 MDR1, 111 MDR2, 33 MDR3). QA des variantes, autres quadrants et MultiNew reportée. Sauvegarde v11 locale `.work/multipart-hd-fix-20261217-v12/steam-dev-backup/InfinityEngine-Enhancer.v11.dll`.

## SPRITE-OVERLAY-MOD-001 — Couche d'un mod remplacée par la nôtre

- Constat 2026-12-23, r3 + Item Revisions v4b10 : boucliers `WQ?D1`–`D3`, `WQ?C5` du mod. Le personnage alterne entre HD (notre bouclier) et natif (bouclier du mod).
- Cause : `engine/InfinityEngine-Enhancer/source-patchee/src/iee/creature_sprite_x2.cpp`, composition à couches : seul l'encombrement total est comparé, pas les dimensions de chaque couche.
- **Décision utilisateur 2026-12-23 : défaut assumé, déclaré dans la liste de compatibilité, pas de correction moteur.** Risque de régression sur tous les personnages HD pour un écart visuel limité à Item Revisions parmi les mods joués.
- Piste non essayée, à ne reprendre que si un mod courant est touché : comparer le BAM actif au BAM attendu au chargement et refuser toute la ressource s'il diffère → personnage natif stable avec ce bouclier.
- Preuves : `backups/compat-tests/r3-mods/Items/ir-shields-03/`. [Détail](../releases/BG2-HD-Upscale/docs/PILOTE_MODS_R3.md#objets-apparences-et-combats-tactiques).

## TERRAIN-INTEL-001 — Terrain découpé en rectangles sur puce Intel

- Rapport bêta `f6dc531242294473af8f70fabc503b7f`, 2026-12-24, beta.2 r15, AR0700 : i5-12500H + RTX 4050, OpenGL `4.6.0 - Build 32.0.101.7082` (format Intel). Interface et personnages normaux.
- Reproduit sur RTX en rendant `override/fpSEAM.glsl` invalide : même découpage. Le terrain est alors dessiné sans son programme.
- **Contournement confirmé**, rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, 2026-12-24 : `BaldurReal.exe` en « Hautes performances » dans Windows, OpenGL `4.6.0 NVIDIA 621.47`, terrain normal. Mêmes mods et même DLL que le premier rapport : la puce Intel est en cause. PC à puce Intel seule : toujours touchés.
- **Cause précise inconnue.** NVIDIA et Mesa 20.0.6 acceptent le shader ; PC fixe AMD du joueur : normal. Pas de puce Intel ici.
- Retour joueur 2026-12-24 : paire r15 en ASCII, **toujours cassé** (fichiers bien remplacés, confirmé par le joueur). Même défaut en nouvelle partie dans le donjon d'Irenicus : ni la sauvegarde, ni AR0700, ni la carte locale. Résolution et plein écran sans effet.
- Le [lot ASCII de la r7](../releases/BG2-HD-Upscale/docs/historique/RELEASES_1.0.0.md#lots-livrés) **ne corrige pas** ce défaut.
- Préférence GPU posée par l'installeur depuis la r7 (`gpu-preference-20261224-v1`), non essayée sur un portable à deux puces.
- Reste à faire : cause exacte à chercher sur une machine Intel, d'abord en retirant `fpSEAM.glsl` et `fpTone.glsl` d'`override` (terrain correct ici sans eux).
- Écarté, 2026-12-24 : sous Mesa, tous shaders acceptés, terrain normal et aucune erreur OpenGL sur les programmes ou uniformes. Refus de `fpDraw`, `fpSprite`, `fpSELECT` (défaut GLSL 1.10, lot r7) : symptôme inverse, terrain intact et interface cassée.
- Défaut lié, ouvert : la DLL journalise « Water shader override is active » même si le shader est refusé ; le rapport ne montre donc pas la panne.
- Captures : `backups/compat-tests/r3-mods/IntelGPU/` (`nvidia-r15-fpseam-invalide/`, `nvidia-r15-shaders-ascii/`, `nvidia-r15-sans-fpseam/`, `mesa-r15/`).

## WORLDMAP-MOD-001 — Image HD posée sur la carte d'un mod

- Constat 2026-12-24, BP-BGT Worldmap 13.1.1 → EEex → r3 : `override/WORLDMAP.MOS` HD (1470 × 700) recouvre l'image du mod (4900 × 3500), la WMP reste celle du mod. Petite image dans un coin, icônes à côté.
- Cause : `COPY_LARGE` sans contrôle, composant 120 du TP2. EET déjà protégé par la r6 (`kept_images`).
- **Corrigé dans le ZIP r7, rejoué sur ce ZIP** (2026-12-24) : `WORLDMAP.MOS` n'est pas posée si la WMP en place n'est pas en 1470 × 700. [Lot](../releases/BG2-HD-Upscale/docs/historique/RELEASES_1.0.0.md#lots-livrés). Jusqu'à la r6 incluse : installer le mod après BG2 HD.
- Preuves, `backups/compat-tests/r3-mods/Worldmap/` : `mod-then-r3-01/` (défaut), `mod-then-r7fix-01/` (corrigé). [Détail](../releases/BG2-HD-Upscale/docs/PILOTE_MODS_R3.md#bp-bgt-worldmap-1311).

## UNINSTALL-MOD-001 — Retrait de BG2 HD sous un mod installé après

- **Corrigé dans le ZIP r8** (2026-12-24) ; la r7 garde le défaut. Constat 2026-12-24, ZIP r7, LeUI et Worldmap → r7 → Ascension 2.1.0. Reproduit deux fois.
- Effet 1 : dialogues d'Ascension abîmés. `BSAREV25` 178 → 1 état, `GROMNIR` 8 → 1, `ILLASERA` 9 → 1, `PLAYER1` 67 → 4.
- Effet 2 : WeiDU renvoie 3 (alertes) ; l'installeur s'arrête. En `full-vanilla`, un second essai retire EEex puis s'arrête aussi : `Baldur.exe` reste le chargeur, sans EEex, et **le jeu ne démarre plus**. Phase `vanilla-removal-incomplete`, nouveaux retrait et installation refusés, même après réparation de `Baldur.exe`.
- Cause : option WeiDU `--uninstall`, [`Install-BG2HD.ps1`](../releases/BG2-HD-Upscale/release-inputs/installer-eet-20261224-v1/gui/package/bg2hd/tools/Install-BG2HD.ps1) (`Invoke-BG2HDUninstall`) et `bg2hd-steam.ps1` (`Invoke-EEexComponentRemoval`). Même dégât sans BG2 HD, en retirant Worldmap avec cette option.
- Correctif essayé sur la copie : `--force-uninstall-list` avec les numéros installés. Code 0, dialogues intacts, `Baldur.exe` d'origine rendu. [Candidat](../releases/BG2-HD-Upscale/manifests/uninstall-later-mods-20261224-v1.json).
- Reprise ajoutée depuis `vanilla-removal-incomplete` : terminer le retrait, ou réinstaller BG2 HD par-dessus. Les dialogues déjà abîmés par la r7 demandent encore de réinstaller le mod touché.
- Second blocage corrigé : composant principal absent de `WeiDU.log` et `EEex_UncapFPS_Patch.lua` remis à l'original par EEex. Obtenu en retirant un mod plus ancien sans `steam_appid.txt` ; probable aussi avec le jeu ouvert (non essayé).
- Code WeiDU 3 (alertes) accepté si plus aucun composant retiré ne reste dans `WeiDU.log`.
- Non touchés : mods installés avant BG2 HD ; Spell Revisions et LeUI installés après. Autres mods à dialogues installés après : non essayés.
- Dépannage d'un joueur bloqué : remettre `BaldurReal.exe` à la place de `Baldur.exe`, déplacer `bg2hd/state`, puis réinstaller Ascension. Réinstallation de BG2 HD vérifiée ainsi.
- Preuves : `backups/compat-tests/r3-mods/R7Avant/remove-*.out`, `state-bloque/`, `r8-rejeu/`.

## ENGINE-OCCLUSION-001 — Animations par occurrence

Le chemin v3 dépend du bridge moteur et de la couverture WED. Toute nouvelle zone doit fournir une
preuve d'identité hors occlusion et une QA in-game de l'occurrence ciblée.
