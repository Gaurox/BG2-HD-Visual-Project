# Eau BG2EE — inventaire de solutions validées

Mémoire de diagnostic, à consulter par symptôme ou famille. Aucun ordre, préflight, audit ou lot
jour+nuit n'est imposé. Les valeurs ci-dessous sont des précédents réutilisables quand le cas est
compatible, pas des recettes universelles.

[Suivi mouvement 2026-12-14](requests/water-motion-test-20261213-v1/QUEUE.md#paramètres-à-reprendre-au-build) · verdicts et `q` par WED/liquide, configuration shader commune, runs validés AR0603, AR1401 et AR5204.

## Solutions par symptôme

| Symptôme | Cause observée | Solution utile |
|---|---|---|
| Crash au chargement | nom PVRZ > capacité resref, page mal nommée ou offsets WED non relocalisés | borner les resrefs à 8 octets ; recalculer pagination et offsets WED |
| Quadrillage/répétition WTPOOL | SeedVR amplifie la trame diagonale du 64×64 stock | bilinéaire x4 non génératif en contexte périodique 3×3, crop central |
| Eau propre mais figée | voie 1/q0 sans mouvement procédural perceptible | [30 FPS réels](TEMPORAL_30FPS_PIPELINE.md) (historique : 36 phases/15 Hz + blend) ; route2 exacte si souhaitée |
| Animation saccadée | seulement 6 frames ou absence d'interpolation temporelle | historique : 6→36 phases + blend 30 FPS ; actuel : [30 FPS réels](TEMPORAL_30FPS_PIPELINE.md) |
| 30 FPS « non ressenti », pop toutes les 0,4 s | ancres x4 SeedVR image par image (détail ×3), Apollo inadapté au miroitement, demi-fondu shader | interpolation trigonométrique x1 → SeedVR un seul chunk vidéo → 72 phases/4096, source=cible 30 ([AR1600 v2](AR1600_WATER_30FPS_V2_20260923.md)) |
| Traits noirs/bleus | RGB primaire contaminé ou padding incohérent | greffe RGB bornée depuis le secondaire de même coordonnée ; padding 4 px x4 |
| Frange sombre, cordes/gréement épais ou en escalier devant l'eau | alpha HD issu du masque x1 révèle le fond noir du RGB x4 | C : silhouette RGB x4 + liseré recoloré + **spline fit 1** (défaut 2026-09-25, [CONTOUR_MATTE_PIPELINE](CONTOUR_MATTE_PIPELINE.md)) ; exceptions par map AR0408/AR0703 |
| Art local, ombres ou reflets disparus | alpha central 0/255 ou passe secondaire perdue | restaurer l'alpha natif effectif et la composition primaire/secondaire |
| Brynnlaw `AR1600` : carrés bleus entiers au port (2026-11-28) | le lot contours du 26 septembre réinjecte des pages issues du build SeedVR antérieur à la correction d'alpha des cellules sans secondaire | [Candidat et projection AR1600](#brynnlaw-ar1600--carrés-bleus-au-port) |
| Marche de luminosité | opacités primaire/secondaire désaccordées | apparier les contributions ; AR0300N v10 utilise 160/160 localement |
| AR0300N : bordures marquées sec **et** pluie malgré pages160 | `secondary_art_entry` refuse le doublon sec/pluie, donc alpha secondaire reste128 | coalescer les contrats d'opacité identiques ; conflits toujours refusés. Correctif moteur + régression, [QA validée 2026-09-26](manifests/ar0300n-opacity-weather-user-qa-20260926-v1.json) |
| AR1604 : fit1 fait apparaître des traits bleus dans le noir ; protection globale laisse des escaliers | matte traite le noir opaque comme une berge ; `no-new-secondary` bloque aussi les contours visibles | `protect-black` : figer les blocs BC3 RGBA des deux passes dans le noir éloigné du dessin ; spline fit1 sur berges et panneaux fins, x4/72 phases conservés. [Lot validé avec réserve esthétique](manifests/wtlake-family-user-qa-20260926-v1.json) |
| 30 FPS actif mais eau « qui grouille », micro-saccade | bouillonnement du détail SeedVR (65 % du pas) + cadence latente 4 images | `temporal_harmonics` 1,5 × clés + `equalize_detail` ([TEMPORAL_30FPS_PIPELINE](TEMPORAL_30FPS_PIPELINE.md)) |
| Ligne floue à chaque bord de tuile (tuile unique) | collier de raccord 8 px x4 lisse ~10 px de détail | `seedvr-torus` 1×1 à la place du collier |
| Lignes fines aux bords de cellules eau pure ↔ décor | interfaces A non réparées (pavage A–D) + matte C comptant l'eau pure comme objet | bases A par famille + C `central_water` (AR5000 5,69 → 3,14) |
| Bande claire au bord des tuiles d'un pavage lisse | rangée de bord native +1 amplifiée par SeedVR | `deridge_band_x1` (WT5000A–D) |
| Grille régulière sur un pavage A–D après SeedVR | raccords natifs des tuiles 64 px amplifiés (×1,2 → ×1,56) | recoller les bords en x1 avant interpolation ; `seedvr-torus` ([TEMPORAL_30FPS_PIPELINE](TEMPORAL_30FPS_PIPELINE.md)) |
| Map 30 FPS qui rame (FPS ÷5), CPU hook faible | scan DLL de toutes les tuiles overlay à chaque draw (multi-slots) | cache de correspondance overlay dans la DLL (build ≥ `ar5200-lava-torus-30fps-20260924-v1`) |
| Mosaïque sous pluie | seule la ressource sèche a été traitée | créer/router la ressource alternative pluie exacte |
| Flashs noirs réguliers sur tous les liquides testés, PC pro (2026-11-26) | `EnableWaterEffect=false` ne suffit que sur certaines cartes. Couper aussi Route 2 retire les flashs et réintroduit les tuiles de contour d’AR3000. | `fpSEAM.glsl` + `fpTone.glsl` échantillonnent la phase du moteur via `seamSample(vTc)`. Garder `EnableWaterEffect=true` et `EnableWaterOverlayRoute2=true`. Validé par l’utilisateur sur PC pro dans les deux copies portables, sans différence d’animation perceptible. [Manifeste renderer](../../releases/BG2-HD-Upscale/manifests/renderer-bundle.json) |
| AR0703 : flashs noirs PC pro, r15/r16 (2026-12-22) | Phase native seule et q0,10 insuffisants ; Route 2 active avec effet désactivé supprime les flashs mais perd le relief. | Paire historique 26/11 complète + DLL r16, deux options true, force 1,00 : AR0703, trois autres cartes et AR0900 OK. Remplacement global validé par utilisateur, sources canoniques et projection r16 v4 alignées. [Essais et paire SHA-256](requests/ilmater-water-compatibility-20261222-v1/README.md). |
| Pluie x4 active mais aucune flaque (page `…R00` jamais lue) | moteur 2.7.3 : une tuile PVRZ reçoit la page du wrapper **sec** même en état pluie (RVA 0x2A46AF..0x2A477C) ; seules les UV viennent du TIS pluie | DLL ≥ `ar0500-rain-q0-20260925-v2` : le hook lie la page de la ressource dessinée (log `TILE_RESOURCE_PAGE`) ; toutes les pluies x4 antérieures n'étaient jamais affichées |
| Flaques de pluie invisibles malgré la page pluie liée | q > 0 : P remplace 70 % de U (`mix(U, P, q)`), anneaux WTSWAMR effacés | pluie **q0** (timeline seule) ; essai q0,70 rejeté sur AR0500 |
| Traits de tuiles dans le vide noir hors décor (AR0404) | C spline fit 1 modifie le noir opaque (62 k px) ; A n'y touche pas | contrainte `protect-black` (exception de map, comme AR1604) |
| Eau pure « très bleue, sans transparence ni détails », carrés/mosaïque (AR3000, AR5203) | décor vanilla **plat** sous l'eau pure (détail x1 0,42 / 0,81 contre 7,57 sur AR5000) : l'overlay x4 répété (motif 2×2) et ses blocs BC3 Pillow (marche de bloc ×2,8) sont exposés ; overlay identique aux maps validées | AR3000 : opacité appariée 160/160 (contrat turquoise AR6300) + q0,40 sec ; AR5203 : q0,40 sec ; overlay réencodé `bc3_encoder: refined` (+2,7 dB). **Validés 2026-09-29** (AR3000 après correctif DLL pavage) ; rejetés : harmonisation des teintes centrales (marches ×2 après réencodage Pillow) |
| Tuiles de bordure plus claires que l'eau libre après opacité appariée (AR3000) | `select_secondary_art_entry` jugeait ambigu un pavage A–D (slots différents) : la secondaire restait à 128, l'eau pure passait à 160 | DLL : le slot ne rend plus le contrat ambigu (test de régression) ; build `ar3000-paving-art-fix-20260929-v1`. Vérifier `WATER_ART_OPACITY … drawAlpha=160` dans le log |
| Régression AR3000 jour/nuit malgré textures conformes (2026-10-11) | DLL reconstruite avec registre v2 obsolète, AR3000 absent : alpha secondaire128, timeline inactive | CMake/générateur suivent `route2-registry-current.json` avec contrôle SHA256 LF ; registre v3, 188 entrées ; reconstruction depuis le snapshot installé pour conserver les correctifs sprites/animations |
| Tuiles de contour AR3000 revenues après RDO, dev (2026-11-26) | Les huit PVRZ jour/pluie réencodés sont rejetés par le registre v3. Les paramètres d’eau sont à `true`, mais l’alpha Route 2 de 160 devient indisponible. | Huit pages restaurées à l’empreinte du registre. Démarrage dev `8/188` après restauration ciblée. Le plan d’installation RDO exclut les PVRZ du registre. Les builds vérifient leur taille et SHA-256. [Packaging](../../releases/BG2-HD-Upscale/docs/MANIFESTS.md) |
| Contours AR3000 avec les options d’eau à `false` (2026-11-26) | Le registre d’eau complet était requis pour fournir la règle de dessin 128→160. | Mode opacité seule pour AR3000, huit entrées vérifiées, journal `WATER_ART_OPACITY AR3000 standalone validated=8`. QA utilisateur dev acquise à sec et sous la pluie avec les deux options à `false` et à `true`. [DLL livrée](../../releases/BG2-HD-Upscale/manifests/renderer-bundle.json) |
| Nouvelle récidive AR3000, pages validées intactes (2026-10-13) | cache CMake du build effets explicitement v2 ; après restauration v3/188, carte encore non suivie (`wed=-`, propriétaire capturé uniquement par `LoadArea`) | cache et empreinte DLL/registre contrôlés à build/install ; récupération du propriétaire depuis `CGameArea::Render` si suivi initial absent, avec aller-retour carte active validé. [Installation v2 et tests](manifests/ar3000-runtime-contract-recovery-20261013-v2.json), [QA utilisateur : « Elles ont disparu »](manifests/ar3000-active-area-recovery-user-qa-20261013-v1.json), logs AR3000 `128→160`, slots 1–4 à 30 FPS. Assets, INI et shaders sprites inchangés |
| Lignes noires fines entre tuiles d'eau AR3000 | franges RGB héritées ; moyenne de plusieurs bords dilue le défaut ; raccords eau pure/eau pure et secondaire/secondaire omis | `repair_water_rgb_edges.py` + [requête](../recipes/ar3000-all-rgb-edges-20261011-v1/request.json) : maître secondaire continu, toutes interfaces eau, bande7px + marge4px, BC3 refined, garde rive native ; alpha exact ; 318 tuiles / 1074 côtés / 16 pages. [QA utilisateur validée 2026-10-11](manifests/ar3000-runtime-and-all-rgb-edges-user-qa-20261011-v1.json) ; aucune observation météo distincte déduite |
| Réglage q global impossible / q par map ignoré | q effectif = min(INI `WaterOverlayStrength`, registre) : l'INI ne fait que plafonner | INI **1,00** ; q par identité dans le registre (DLL) ; [décision 2026-09-29](manifests/water-q-decision-user-qa-20260929-v1.json) |
| Eau « plastique », lave/huile qui ressemblent à de l'eau | q = part d'eau procédurale (normales, écume, reflets) mélangée à la texture x4 | q bas : piscines/marais 0,40, huile AR0413 0,25, lave 0 (AR2903 0,60) |
| Huile pure : damier sombre + sentinelles claires (AR0413 v2) | alpha 128 central sur RGB x4 noir et variable ; sentinelles redirigées vers une tuile transparente | `central_rgb` : couleur unie + alpha natif ; les redirections sentinelles partageant l'emplacement reçoivent le même contenu (pas de page isolée) |
| Tuiles de contour plus sombres / d'une autre teinte que l'huile pure | alias `YF…` à q0 = mode liquide `None` : la secondaire est peinte à 128 sur l'huile (mode `Oil` d'août réservé au préfixe `WTOIL`) | `flatten_pair_secondary` : secondaire = `central_rgb` là où la primaire est transparente ; [AR0413](manifests/ar0413-final-user-qa-20260928-v1.json) |
| Détail x4 invisible sur une huile très sombre | contraste source ~4/255, dilué à 50 % par la composition | opacité appariée `local_art_opacity` 64/64 (`build_paired_art_opacity_candidate.py`) ; q0,25 ajoute un léger mouvement procédural |
| Page isolée refusée « collides with archived asset » | l'atlas x1 vanilla a plus de pages que le build x4 (AR0413 : A041316–19) | `free_page_index` saute les noms du KEY et d'`override` |
| Route2 invisible | WED/TIS/page/nom GL non reconnu ou hash divergent | corriger l'identité exacte du registre ; garder q0 pour les cas non reconnus |
| Eau parfois brune | `CResPVR::texture` pris pour un nom GL au lieu d'un slot moteur | runtime avec résolution slot→descripteur→nom GL ; ne pas retraiter les PVRZ |
| Autre carte modifiée | remplacement global d'un overlay partagé | alias isolé et routage WED/registre limité aux identités ciblées |
| Eau intérieure artificielle | matériau lac propagé à une autre ambiance | qualifier un matériau/environnement distinct ou rester à q0 |

## Cas de référence

| Famille | Identité validée | Paramètres utiles | Portée |
|---|---|---|---|
| `lake-wtlake` | AR0900, AR0204 (AR1600 : historique, remplacé par la ligne 30 FPS) | WTLAKE x4 périodique ; 36 phases/15 Hz ; blend 30 FPS ; matériau 1 ; q0.70 | identités exactes |
| `lake-wtlake` nuit | AR0900N v5 | maîtres nuit, alpha128, raccords, cache WED renouvelé ; q0.70 | AR0900N |
| `lake-wtlake` nuit | AR0046N v7 | correction runtime slot PVRZ→nom GL | défaut runtime exact |
| `lake-wtlake` nuit | AR0300N v10 | RGB nocturne ; opacité primaire/secondaire 160 ; q0.70 | choix artistique local |
| `pool-wtpool` | AR1000 jour v5 | bilinéaire x4 périodique sans SeedVR ; 6→36 linéaire/15 Hz ; blend 30 FPS ; matériau 1 ; q0.70 | AR1000 jour ; AR1000N exclu |
| `pool-wtpool` standard | AR0408 v2 + AR0703 v1 (2026-09-23) | AR0408/AR0703 valident A → B ; bilinéaire x4 ; 72 phases/30 Hz ; matériau 1 ; **q0.70 sec**, pluie q0 ; C AR0703 historiquement validé mais désormais provisoire | contrat famille ; pluie non observée en intérieur AR0703 |
| `swamp-wtswam` standard | AR0500 + AR0500N (2026-09-24) | A SeedVR 7B x4 ; B trig x1 → SeedVR vidéo, 72 phases/30 Hz, cycle 2,4 s ; matériau 5 ; **q0.70 sec, pluie q0** | A/B validés ingame jour+nuit ; pluie validée AR0500 2026-09-25 (`ar0500-temporal-30fps-user-qa-20260925-v1.json`), AR0500N pluie q0 installée non observée ; **lot de 14 maps A→B→C validé 2026-09-25** (sans reprise) |
| `oil-wtoil` standard | AR0503 (2026-09-24) | A SeedVR x4 ; B `seedvr-torus` 1×1, 72 phases/2,4 s, harmoniques ≤ 9 + égalisation du détail ; matériau 1 **q0** ; C provisoire validé avec réserve | contrat famille ; pluie non observée ; **lot AR0603/AR1203/AR2102/AR3024 A→B→C validé 2026-09-28** (vitesse WED 0 → cycle 2,4 s ; alpha 200 validé) ; **AR0413 validé 2026-09-28** avec exceptions `central_rgb` + `flatten_pair_secondary` + opacité 64/64 + q0,25 |
| `brown-wt5000` standard | AR5000 (2026-09-25) | A SeedVR x4 + interfaces par famille ; B `seedvr-torus` 2×2, 128 phases/4,27 s, recollage off, décrêtage x1, σ périodique 2, harmoniques ≤ 12 + égalisation ; C `central_water` | contrat famille ; pluie non observée |
| `lake-teal-wtlaka` standard | AR6300 (2026-09-25) | B `seedvr-torus` 2×2, 128 phases/4,27 s, recollage off, σ périodique 2, harmoniques ≤ 12 + égalisation, sans décrêtage ; C gaussien, alpha 160 | contrat famille ; AR3000 témoin historique ; pluie non observée |
| `lava-wtlava` standard | AR5200 (2026-09-24) | B `seedvr-torus` : recollage x1 des bords 64 px, trig 12 clés → 216 phases/7,2 s, SeedVR vidéo motif+marge enroulée, périodique+lisse σ8 ; matériau 1 **q0** ; C provisoire validé avec réserve | contrat famille ; autres maps lave : adjacences tore à vérifier ; pluie non observée ; **lot AR5201/AR5204/AR1401/AR2903 validé 2026-09-29**, q0 sauf AR2903 q0,60 |
| `swamp-wtswam` nuit | AR1000N v1 sec | réemploi WSWPIL x4 non génératif ; 36 phases/15 Hz ; blend 30 FPS ; matériau 5 ; q0.70 | AR1000N sec ; animation discrète acceptée ; pluie non observée |
| `sewage-wtsew` | AR0404 | x4 `none`/3×3 ; 6→36 Apollo-8 ; matériau 4 ; q0.70 | AR0404 |
| `sewage-wtsew` | AR2100 | état natif q0 | fallback courant |
| `swamp-wtswam` | AR1607, AR1800 | paire sèche/pluie isolée ; 36 phases ; matériau 5 ; q0.70 | ces deux cartes ; pluie PVRZ `WWPILR00` jamais affichée avant la DLL v2 (voir symptômes) |
| `lake-wtlake` 30 FPS | AR1600 v2 (2026-09-23) | alias `QBLKV0`/`R` ; 72 phases/30 Hz ; trig x1 + SeedVR vidéo ; page 4096 ; force 0 | AR1600 slot1 ; pluie non confirmée |

État historique au 2026-09-23 : AR1000 jour, AR1607, AR0404 utilisent les alias `Q9*` du lot spatial
([ESSAIS_FAMILLES_X4](ESSAIS_FAMILLES_X4_20260923.md), lookup native, q0) ; leurs lignes 36 phases/q0.70
ci-dessus sont des recettes acquises mais non installées. État standard courant :
[`manifests/water-standard-map-status-20260923-v1.json`](manifests/water-standard-map-status-20260923-v1.json).
Apollo est rejeté pour les overlays liquides ([TEMPORAL_30FPS_PIPELINE](TEMPORAL_30FPS_PIPELINE.md)).

Le lot `lake-wtlake` de 14 WED est [validé ingame le 2026-09-26](manifests/wtlake-family-user-qa-20260926-v1.json),
AR1604 avec réserve esthétique sur les panneaux. Les familles goo et intérieures n'héritent
pas automatiquement des paramètres lac/piscine/marais.

## Brynnlaw AR1600 — carrés bleus au port

- Capture Steam `20261128165410_1.jpg` → cases WED indexées depuis 0 `(24,32)`, `(23,33)`, `(23,34)`, `(28,36)`, `(22,37)`, `(22–26,38)` : slot 1, secondaire `FFFF`, primaire transparente. Dans le run spatial `ar1600-lake-final-20260926-v1/bases/maps/AR1600`, alpha 128. Dans `ar1600-lake-final-contour-20260926-v1/override-candidate`, alpha 0. Son `prepare.json` prend les pages du build SeedVR initial. `map-release-assemblies.json` reconduit les pages contours entières. Alpha.19 Steam et alpha.20-r2 reprennent la base avec RDO. Le WED et les atlas sec/pluie concordent aux empreintes de septembre.
- Candidat `maps/AR1600/runs/ar1600-water-alpha-restore-20261128-v1/`. `candidate.json` fixe les SHA-256 de l'ensemble. `build_water_route1_batch.py:patch_candidate` remet à 128 les 166 primaires sans secondaire et leurs marges de 4 px, sur l'assemblage pré-RDO d'octobre. RGB BC3 et alpha hors sélection identiques après décompression. WED, TIS et `YFS3EO`/`YFS3EOR` conservés. QA en jeu à faire au port, sec/pluie et après un aller-retour à la carte.
- Capture Steam `20261128170527_1.jpg` après v1 : traits noirs au bord droit des primaires `1816`, `1871`, `1927`. Alpha 128 confirmé. RGB moyen de la dernière colonne dans les segments visibles : `45/53/55` (v1) → `81/93/90` (témoin septembre). Le même lot contours avait aussi écrasé les raccords RGB. V2 `maps/AR1600/runs/ar1600-water-alpha-rgb-restore-20261128-v2/` greffe les 31 407 blocs RGB des 164 interfaces qualifiées, marges incluses, sur la v1. 24 pages remplacées sur le dev Steam, 70 SHA-256 vérifiés, alpha octet pour octet. [V2 acceptée en jeu le 28 novembre](manifests/ar1600-water-alpha-rgb-user-qa-20261128-v2.json).
- [`map-ar1600` sélection release](../../releases/BG2-HD-Upscale/manifests/ar1600-water-release-candidate.json) : 64 pages exactes hors RDO. `base_tis.pages` du registre Route 2 est vide pour AR1600. `project_ar1600_water.py` contrôle les 70 destinations et SHA-256 dans le ZIP via les sources WeiDU.

## Composition connue

```text
U  = RGB overlay natif animé
P  = RGB matériau procédural animé
A  = art local de la base
a  = alpha effectif de A
U2 = mix(U, P, q)
C2 = a*A + (1-a)*U2
alpha(U2) = alpha(U)
```

Repères techniques :

- `q=0` correspond au chemin natif pour les identités ordinaires ; AR0300N v10 est une exception
  artistique dont le repli natif complet exige la paire assets/runtime v9.
- L'identité route2 utile lie WED/variante, hashes WED et TIS, slot overlay, page PVRZ, matériau et q.
- Une identité absente ou divergente retombe à q0 ; ce comportement évite les effets de bord.
- Le cycle validé le plus courant est 6 frames à 2,5 Hz vers 36 phases à 15 Hz, puis blend 30 FPS.
- Le contexte périodique 3×3 évite les coutures avant crop central.

## Paramètres de matériaux connus

| ID | Famille | Paramètres | q observé |
|---:|---|---|---:|
| 1 | WTLAKE / WTPOOL qualifié | matériau eau, teinte issue de l'art | 0.70 |
| 4 | WTSEW | deep `(0.10,0.075,0.03)` ; shallow `(0.24,0.19,0.075)` ; foam `(0.34,0.29,0.12)` ; foam 0.18 ; spec 0.08 | 0.70 AR0404 |
| 5 | WTSWAM | deep `(0.055,0.12,0.10)` ; shallow `(0.30,0.48,0.37)` ; foam `(0.30,0.40,0.31)` ; foam 0.25 ; spec 0.40 | 0.70 AR1607/AR1800 et AR1000N sec |

## Détails de réparation réutilisables

- Tuile monde x1 : 64 px ; tuile x4 : 256 px ; padding atlas habituel : 4 px x4.
- Raccord RGB validé : bande 8 px x4, garde vraie rive 1 px x1, poids
  `[1,1,1,1,.75,.5,.25,0]`.
- L'alpha central vient du chemin ARE/runtime réel : AR1607=100 ; AR1800 et AR0900=128. Il ne
  s'agit pas d'une constante globale.
- Une croissance de table d'animation WED déplace les offsets absolus suivants ; les symptômes
  utiles sont portes/polygones cassés ou crash intermittent.
- Une ressource partagée peut être isolée par alias lorsque ses consommateurs ne sont pas tous
  compatibles.

## Références finales

- AR1000 : `manifests/ar1000-wtpool-route2-validated-20260912-v5.json`
- AR1000N : `manifests/ar1000n-wtswam-route2-validated-20260912-v1.json`
- Lacs : `manifests/ar0204-ar1600-validated-installed-20260912-v1.json`
- AR0900N : `manifests/ar0900-night-validated-20260912-v5.json`
- AR0300N : `manifests/ar0300n-reflections-alpha160-validated-20260912-v10.json`
- Égouts : `manifests/wtsew-ar0404-ar2100-validated-20260912-v1.json`
- Marais : `manifests/wtswam-ar1607-ar1800-validated-20260912-v1.json`
- Marais standard jour/nuit : `manifests/ar0500-temporal-30fps-user-qa-20260924-v1.json`,
  `manifests/ar0500n-temporal-30fps-user-qa-20260924-v1.json`
- État machine : `release-tracking-v1.json`
