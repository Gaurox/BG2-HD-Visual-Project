# Manifests and validation

This document applies during explicit finalization. Daily asset work follows
[`../../../docs/PRODUCTION_RAPIDE.md`](../../../docs/PRODUCTION_RAPIDE.md).
Current release tasks: [PROCHAINE_RELEASE.md](PROCHAINE_RELEASE.md) only. Past revisions: [historique/](historique/).
Building an x2 or x4 installer: [Installeur x2 ou x4](#installeur-x2-ou-x4-animations-de-décor--beta2).
Commands that name an older revision document how that revision was built.

The compiled release manifests are the only authority for a package. Candidate registries are the
small daily-write authorities; `areas.csv` is a production catalogue and the development
`override` is a test environment.

| File | Purpose |
|---|---|
| `release.json` | version, target platform, release status and package scope |
| `runtime-compatibility.json` | accepted game/EEex/loader hashes, Steam shim and future-save contracts |
| `dependency-bootstrap.json` | pinned EEex installer, dependency states, ownership and bootstrap order |
| `components.json` | permanent component IDs, labels and dependencies |
| `content.json` | source, destination, component, byte count and SHA-256 per payload file |
| [`interface-installation-release-candidate.json`](../manifests/interface-installation-release-candidate.json) | Core options menu, accepted widescreen background, shared 1080p banner, installer inputs and qualification status |
| `map-release-candidates.csv` | accepted map variants and selected source directories |
| `map-release-assemblies.json` | exact acquired QA, source-layer provenance, final water stacks and runtime guards |
| [`map-opening-release-candidate.json`](../manifests/map-opening-release-candidate.json) | 400 accepted vanilla area-map switches, 61 rain opt-ins, renderer and installer integration inputs |
| [`map-opening-release-variants.csv`](../manifests/map-opening-release-variants.csv) | per-WED TIS/WED hashes, native bank, weather selection and ingame witnesses |
| [`ar0204-exterior-release-candidate.json`](../manifests/ar0204-exterior-release-candidate.json) | AR0204 exterior correction, 18 accepted base pages included in beta.2 r5 |
| [`ar0204-bridge-release-candidate.json`](../manifests/ar0204-bridge-release-candidate.json) | Pont, composant 2130, sept médias, cadrage/HUD et blocage du déplacement validés. Projection depuis r14 avec `--keep-parent-renderer --ar0204-gui <GUI>`. |
| [`ar1600-water-release-candidate.json`](../manifests/ar1600-water-release-candidate.json) | approved Brynnlaw v2, 70 files including 64 exact base pages excluded from RDO, verified through TP2 copy paths in the ZIP |
| [`ar2300-cascades-release-candidate.json`](../manifests/ar2300-cascades-release-candidate.json) | Intégré en 1.0.0 r7 · deux cascades d’AR2300, composant 3039, 8 fichiers. [Détail](historique/RELEASES_1.0.0.md#lots-livrés). |
| [`ar1300-bridge-release-candidate.json`](../manifests/ar1300-bridge-release-candidate.json) | de’Arnise v2, 7 médias, 5 PVRZ exactes et DLL validée. Le composant 1200 possède les médias et la clé INI. AR1304 conserve le composant 1360. |
| [`ar1300-bridge-release-candidate-v2.json`](../manifests/ar1300-bridge-release-candidate-v2.json) | de’Arnise v5 jour et nuit · MiniMax `00551`, 7 médias neufs, PVRZ/TIS/WED et config du v2 inchangés · renderer à compiler avec `414267b26` (teinte `m_rgbGlobalLighting`). Remplace le candidat de la ligne précédente pour la prochaine release. |
| [`ar1304-bridge-release-candidate.json`](../manifests/ar1304-bridge-release-candidate.json) | de’Arnise worldmap (composant 1360) · réutilise les 7 médias du candidat AR1300 v2, tuiles relevées 4853–4898, renderer `6192651b5`. Médias à partager entre 1200 et 1360. |
| [`ar2800-gate02-night-release-candidate.json`](../manifests/ar2800-gate02-night-release-candidate.json) | Nuit de GATE02 (composant 2840) · ajoute `AR2800/night-ratio.bgra` aux médias v2, renderer `8e1eb2cc1`. Validé avec réserve. |
| [`ar2806-night-lighting-release-candidate.json`](../manifests/ar2806-night-lighting-release-candidate.json) | Nuit des branches et parasites d’AR2806 · correctif DLL seul (`0c98ffbf6`), médias inchangés. |
| [`ar2806-vine3-release-candidate.json`](../manifests/ar2806-vine3-release-candidate.json) | Arbre de Vie, composant 2900, 5 médias, DLL partagée et terrain épinglés. Projection depuis le candidat Spellhold via `repack_local_candidate.py --keep-parent-renderer --ar2806-gui <GUI>`. |
| [`ar2806-parasites-release-candidate.json`](../manifests/ar2806-parasites-release-candidate.json) | Même composant, 12 médias d’attente et de mort, SHA-256 et validation Steam dev. Ajouter `--ar2806-parasites` à la projection AR2806. |
| [`ar3017-glass-release-candidate.json`](../manifests/ar3017-glass-release-candidate.json) | Cloche de Carston, composant 3920, quatre médias, DLL partagée et WED/TIS/PVRZ épinglés. Projection sur le parent AR2806 avec `--keep-parent-renderer --ar3017-gui <GUI>`. |
| [`ar2800-gate02-release-candidate.json`](../manifests/ar2800-gate02-release-candidate.json) | Grille de Suldanessellar V2, composant 2840, cinq médias. Projection sur alpha.20 r10 avec `--keep-parent-renderer --ar2800-gui <GUI>`. Ajouter `--plan` pour vérifier le delta sans écrire le ZIP. |
| [`ar2100-shaft-release-candidate.json`](../manifests/ar2100-shaft-release-candidate.json) | Scellement du puits, composant 2650, cinq médias et patch AR2100.BCS. Projection avec `--keep-parent-renderer --ar2100-gui <GUI>`. Depuis r10, projette aussi le parent AR2800 accepté. |
| [`ar1512-trap-release-candidate.json`](../manifests/ar1512-trap-release-candidate.json) | Deux transitions, composant 3370, sept médias et patch `PPCRUS1.BCS`. Projection depuis r11 avec `--keep-parent-renderer --ar1512-gui <GUI>`. |
| [`ar1514-trap-release-candidate.json`](../manifests/ar1514-trap-release-candidate.json) | Mur mobile, composant 3390, sept médias, activation partagée. `--keep-parent-renderer --ar1514-gui <GUI>` projette AR1512 si nécessaire puis AR1514. Validation dev via console. |
| [`ar3021-eggs-release-candidate.json`](../manifests/ar3021-eggs-release-candidate.json) | Capsules illithids, composant 3960, cinq médias, patch d’attente `AR3021.BCS`. Projection depuis r12 avec `--keep-parent-renderer --ar3021-gui <GUI>`. |
| [`ar2900-eyes-release-candidate.json`](../manifests/ar2900-eyes-release-candidate.json) | Cinq yeux de l’Abîme, composant 2920, 25 médias et activation partagée. Projection depuis r13 avec `--keep-parent-renderer --ar2900-gui <GUI>`. |
| [`custom-animation-h264-release-candidate-v2.json`](../manifests/custom-animation-h264-release-candidate-v2.json) | Médias intégrés en r5 · 31 MP4, 51 fichiers épinglés et quatre variantes VINE. |
| [`local-archive-alpha.20-r9.json`](../manifests/local-archive-alpha.20-r9.json) | Candidat local issu de r8, avec la branche et les parasites d’AR2806. SHA-256 de l’archive et résultats des vérifications. |
| `animation-release-candidates.json` | approved per-area v2/v3 animation packs and renderer contract |
| [`ar0516-sphinct-release-candidate.json`](../manifests/ar0516-sphinct-release-candidate.json) | pack AR0516 obligatoire après alpha.19, 195 fichiers épinglés, retrait de l’index x2 et contrat WED |
| `effect-release-candidates.json` | approved shared x4/30 FPS effect packs, QA and renderer contract |
| `sprite-release-candidates.json` | v2 acquired flat Q3m world/UI selection, exact inventories, immutable family QA and pinned renderer |
| `ui-release-candidate.json` | component 120, 133 accepted UI resrefs, SHA256-pinned runtime files and ingame decision |
| [`ui-buttons-20261214-release-candidate.json`](../manifests/ui-buttons-20261214-release-candidate.json) | UI 120/125 · marqueurs, boutons et horloge acceptés · delta vérifié sur r9 décor ×2 et ×4 |
| [`ui-chargen-buttons-20261222-release-candidate.json`](../manifests/ui-chargen-buttons-20261222-release-candidate.json) | UI 120 · création de personnage · 12 BAM, 89 images SeedVR2 7B ×4, MOS7077 · QA Steam dev acceptée · projection r16 v2 vérifiée sur r15 |
| [`map-script-reinstall-20261222-v1.json`](../manifests/map-script-reinstall-20261222-v1.json) | Hotfix AR2100/AR1504/AR1512/AR3021 · quatre TPH réapplicables, résultats BCS épinglés inchangés · test WeiDU 249 · projection r16 v3 via `tools/project_map_script_reinstall.py` |
| [`beta.2-r16-projection-candidate-v4.json`](../manifests/beta.2-r16-projection-candidate-v4.json) | Projection r16 définitive à ce stade : 60/30 FPS, UI création, hotfix WeiDU et paire [eau compatible PC pro](../../../pipeline/water/requests/ilmater-water-compatibility-20261222-v1/README.md) validée globalement par utilisateur le 2026-12-22. `--plan` vérifie les deux SHA-256 GLSL. |
| [`creature-sprites-30fps-release-candidate.json`](../manifests/creature-sprites-30fps-release-candidate.json) | Composant 4200 · sprites créatures xBR ×2 interpolés à 30 i/s, catalogue `A48EECFE…`, 14 330 feuilles, DLL/INI requis et QA par lot. Remplace le payload Q3m de novembre. |
| [`creature-sprites-30fps-release-candidate-v2.json`](../manifests/creature-sprites-30fps-release-candidate-v2.json) | Composant 4200 · catalogue final `C2A3F944…`, 13 378 feuilles, 63 869 routes, DLL v19, QA Steam dev 331/331. Remplace le candidat r11. |
| [`creature-sprites-30fps-release-candidate-v3.json`](../manifests/creature-sprites-30fps-release-candidate-v3.json) | Composant 4200 · delta sur v2 : armes entières à 30 i/s, catalogue `E88CA6C3…`, 952 feuilles remplacées et 952 BAM `WQ*` pour `override`, DLL inchangée, validé en jeu le 2026-12-26. Non intégré. |
| [`spblood-bezier-release-candidate.json`](../manifests/spblood-bezier-release-candidate.json) | Composant 4100 · 6 fichiers de stockage des particules de mort et contours Bézier, liés au renderer v19. |
| [`beta.2-r14-projection-candidate.json`](../manifests/beta.2-r14-projection-candidate.json) | Projection r14 x2 splash sur r13 : sprites, renderer, effets de mort, métadonnées et actualisation des composants. |
| `sprite-inventories/*.json` | exact Q3m world catalogue/leaves and scoped P7 paperdoll files, sizes and SHA-256 |
| `overlay-sources.json` | authoritative stock/x2/x4 decision and hashes for shared liquid resrefs |
| `renderer-bundle.json` | frozen renderer candidate inventory |
| [`projectile-motion-release-candidate.json`](../manifests/projectile-motion-release-candidate.json) | Moteur et réglages INI intégrés en r5. Qualification du cycle Steam encore ouverte. |
| [`startup-release-candidate.json`](../manifests/startup-release-candidate.json) | alpha.17 renderer delta, Core options, Steam launcher and 1080p banner, exact Route 2 parent ZIP, official EEex contract, dev-only patch provenance |
| `licenses-and-exclusions.json` | provenance status and forbidden payload classes |

**Water compatibility, 2026-11-26.** Ship the verified pair `override/fpSEAM.glsl` and
`override/fpTone.glsl` from `bg2hd/renderer`, pinned by size and SHA-256 in
`manifests/renderer-bundle.json` and its package mirror. Keep `EnableWaterEffect=true` and
`EnableWaterOverlayRoute2=true`. For a new package derived from an older ZIP, carry forward both
shader files and both manifest entries. [Validation](../../../SUIVI_OPTIMISATION_HD.md#validation-portable-du-26-novembre-2026)

**Route 2 map pages.** Preserve the PVRZ sizes and hashes in the current water registry.
`Build-BG2HD-LocalReproducible.ps1` checks the content manifest. `repack_local_candidate.py`
also checks the TP2 copy sources. For an alpha.16 derivative, start from the repaired
`0.1.0-alpha.16-water-route2.1` package.

**Animations de carte H.264.** La r5 reprend les médias v2. Le contrôle AR1300 relance
son composant si les MP4 installés diffèrent. Installation neuve, mise à niveau et retrait
des composants relèvent du cycle Steam suivi ci-dessous.

**Occlusion AR0516.** Pour un successeur d’alpha.19, `repack_local_candidate.py` applique le
pack validé au composant 3002 et vérifie son inventaire, le retrait de l’index x2,
le WED et la valeur Core du bridge. L’archive source est lue via `config://installer_backup_root`.

**Démarrage alpha.17.** `python -B releases/BG2-HD-Upscale/tools/build_startup_candidate.py plan`
vérifie la projection et les 526 ressources Route 2. `build` vérifie le SHA-256 du ZIP parent,
puis crée l’archive locale et son SHA-256 dans `dist-local/0.1.0-alpha.17/`. `--parent` et `--output`
permettent de choisir les chemins. Le build actualise le TP2, les manifestes et les hashes du paquet.
Le candidat livre le renderer et le lanceur de bannière Steam avec son PNG 1080p. L’installateur utilise
EEex 1.2.0 officiel comme dépendance externe. Le mode d’écran suit les coordonnées de BG2EE.

**Candidat carte vanilla.** `python -B pipeline/scripts/verify_map_opening_candidate.py`
contrôle les 400 WED, la DLL témoin et les 526 ressources exactes Route 2. `--bundle`
compare en plus le lot local de QA. À la finalisation, générer depuis le KEY/BIF et
l’EEex de l’installation cible avec `--route2` et un `--rain-area` par `runtime.rain_weds`.
Les 399 assemblages HD couvrent aussi OH6460 via le TIS partagé OH8100. Sélectionner
les 212 PVRZ du registre aux empreintes acquises. Les 18 pages de base d’AR0204
suivent leur candidat dédié. Poursuivre la qualification du paquet avec la paire
anti-flash épinglée, contrôlée sur AR1000 sec/pluie, AR3000 pluie et AR0413 sec.

**AR3000 shoreline opacity, 2026-11-26.** The working renderer bundle pins the DLL
validated on the development install in dry and rainy weather, with both water options
enabled and disabled. Repackages copy the DLL and the two verified water shaders from
the working bundle and update the package hashes.

During finalization, every content entry must have a canonical source, normalized destination,
component ID, install order, byte count, SHA-256 and approved QA status. A destination collision is
accepted only when explicitly ordered and validated.

Alpha.9 retains the 424 acquired image decisions of component 4100. Its sealed
`integration_evidence` binds retained v3 runtime variants, native carrier BAMs,
five stock VVC reference routes, lot31 PRO reference-only routes and COW QA.
`runtime_files` supplies explicit native destinations; isolated test controllers
and rejected comparisons are excluded. `verify_effect_release_candidates.py`
checks selections, source evidence and exact content projection. Retained
runtime adapters do not broaden the original visual QA scope.

Shared-storage packs retain registry v3 and every logical frame record. The optional
`storage` manifest binds `EffectStorage-X4.index` (magic `IEEFXS1\0`, version1,
logical count, registry byte count, reserved0, exact registry bytes, u32 physical
source IDs). IDs must point directly to canonical IDs with identical byte sizes;
offline verification additionally requires identical RGBA hashes/dimensions.
`runtime_pack.crop` selects `EffectCrops-X4.index` and `EffectCrops-X4.rgba`
in place of individual canonical frame files. IEECROP2 binds both the registry
and sharing index by SHA-256. Its canonical rectangles reconstruct exact RGBA
canvases in eager and streaming readers while preserving logical cache/GPU IDs.
The candidate pins the reconstruction receipt and both payload hashes.
For alpha.11, regenerate with `effects/research/rgba-crop-full-20261121-v1/build.py build release`
using the local alpha.10 inputs, then copy `packs/release` to the candidate's declared `runtime_pack.path`.

Acquired map assemblies retain their original renderer hash. An explicit
`runtime-compatibility.json:renderer.map_water_runtime` successor must pin both
DLL hashes, the unchanged acquired registry hash and its exact embedded
`IEE_WATER_ROUTE2_V1` fingerprint; its separate evidence preserves the historical
QA. Missing bindings, changed registries and unknown DLLs fail closed.

Sprite component 4200 selects 331 acquired world IDs (V6/V7/V9, x2 Nearest).
Component 4210 selects 81 V6 P7 paperdolls (0x6110 body plus 77 equipment packs).
The verifier checks physical files against the sealed catalog and acquired QA.
Projection into `content.json` remains separate from clean-game qualification
and public publication. Configuration owners restore only their own INI keys.

`map-release-candidates.csv` selects all 399 variants; the historical compiler bootstrap has been
migrated into data without changing component IDs. `catalog_source_path` preserves the acquired
decor run in `areas.csv`; `source_path` may identify its exact frozen final assembly.
`map-release-assemblies.json` pins every file and existing QA; 63 liquid WEDs include local dry/rain
overlay TIS/PVRZ in the same map component. `verify_map_release_candidates.py` rejects missing
layers, changed QA/bytes, wrong catalog runs, runtime guard mismatches and incomplete projections.
The installed game is a read-only continuity witness; all packaged files come from retained sources.

Une animation dont `occlusion_contract.mode` vaut `native-wed-bridge-v1` impose simultanément :

- le WED versionné et hashé sous `maps/wed-corrections/` dans le composant map déclaré ;
- la dépendance du composant animation vers ce composant map ;
- `Shaders.EnableNativeOcclusionBridge=true` possédé par `core-steam` ;
- un bundle renderer contenant `EnableNativeOcclusionBridge` et `FXRenderClippingPolys`.

AR0516 est le témoin initial ; l'alpha.6 locale conserve son rattachement QA acquis et son WED exact.
La publication reste bloquée par les essais de cycle complet sur jeu propre.

`New-BG2HD-ContentManifest.ps1` accepts the fixed x4 source register, plus only the overlays
declared as `package` by `overlay-sources.json`; `stock` entries are forbidden from the payload.
Shared overlay selections remain governed independently; local final water overlays are x4 and
travel with their map. Core owns `Shaders.EnableWaterOverlayRoute2=true` and
`WaterOverlayStrength=1.00`, the configuration used for the final acquired review.
The original x4 compilation uses `Stage-BG2HDPayload.ps1` to recheck hashes,
`Generate-BG2HD-Tp2.ps1` for `COPY_LARGE` operations and `Compile-BG2HD-Release.ps1`.
The r5 archive also uses mixed-scale v4 registries for area animations and effects. Its
repack starts from the verified r4 ZIP and pins approved inputs before regenerating checksums.

`dependency-bootstrap.json` is a contract, not an embedded EEex payload. It
records the only accepted official archive and the no-write actions for every
EEex state. `Test-BG2HD-DependencyContract.ps1` validates it and can also
verify a supplied official EEex archive by SHA-256.

`steam_launch_contract` describes the in-place `Baldur.exe` shim and verified
full restoration. `save_compatibility_contract` pins the save-neutral scope,
guard path, forbidden `X-BIV1.0` signature and mandatory native-vanilla gate.

## Installeur x2 ou x4 (animations de décor) · beta.2

Décision 2026-12-13 : il y a deux archives de référence, **r9 x4** et **r9 x2**. Elles ont le même contenu à une exception près : les animations de décor sont en x4 (4,95 Go) ou en x2 (1,61 Go). La x2 prépare environ 4 fois moins de données à l’entrée d’une zone, mais les cartes, les effets et les sprites sont identiques dans les deux. Pour changer de variante, désinstaller puis faire une installation propre ; la mise à jour d’une variante vers l’autre n’a pas été testée.

### Chaîne et archives (`dist-local/0.1.0-beta.2/`)

| Révision | Variante | Parent | Générateur · reçu | Changement | Statut |
|---|---|---|---|---|---|
| r6 | x2 | r5 | `prepare_beta2_r6.py` · `local-archive-beta.2-r6.json` | correctifs finaux r6 | **Bug** : WeiDU s’arrête sur AR0606, AR1607, AR2102 et AR2804 |
| r6 | x4 | r6 x2 | `prepare_beta2_r6_area_x4.py` · `…-r6-area-animations-x4.json` | 234 zones x4 natives | Même bug, plus les empreintes de mise à jour d’AR0309 et AR2300 |
| r7 | x4 | r6 x4 | `prepare_beta2_r7_area_x4.py` · `…-r7-…` | `bg2hd-map-events.ps1` accepte les 19 zones du TP2 | Installation propre validée sur Steam le 2026-12-13 (408 composants) |
| r8 | x4 | r7 x4 | `prepare_beta2_r8_area_x4.py` · `…-r8-…` | Core `[Rendering] EnablePvrLibdeflate = true` | La mise à jour par-dessus r7 échoue sur le composant 3008 |
| **r9** | **x4** | r8 x4 | `prepare_beta2_r9_area_x4.py` · `…-r9-…` | empreintes de mise à jour 3008/3039 alignées sur `content.json` | Phase 6B réussie ; mise à jour en jeu à confirmer |
| **r9** | **x2** | r6 x2 | `prepare_beta2_r9_area_x2.py` · `…-r9-area-animations-x2.json` | script r7 (octets repris de r9 x4) + clé libdeflate r8 ; empreintes de mise à jour déjà justes | Phase 6B réussie ; installation en jeu à faire |
| **r10** | **x2** | r9 x2 | `prepare_beta2_r10_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r10-area-animations-x2.json) | boutons UI et pause, coches, eau Route 2 et cartes AR0603/AR1401/AR5204 | Phase 6B réussie ; Steam en attente |
| **r10** | **x4** | r9 x4 | `prepare_beta2_r10_area_x4.py` · [reçu](../manifests/local-archive-beta.2-r10-area-animations-x4.json) | même delta que r10 x2 ; décors x4 hérités de r9 x4 | Phase 6B réussie ; Steam en attente |
| **r11** | **x2 · splash** | r10 x2 | `prepare_beta2_r11.py --startup splash` · [reçu](../manifests/local-archive-beta.2-r11-area-animations-x2-splash.json) | sprites 30 i/s `A48EECFE…`, objets au sol xBR lissés, lissage occlusion WED, installeur r11 ; splash r10 inchangé | Phase 6B réussie ; 19 533 410 354 o ; Steam en attente |
| **r11** | **x2 · sans splash** | r10 x2 | `prepare_beta2_r11.py --startup sans-splash` · [reçu](../manifests/local-archive-beta.2-r11-area-animations-x2-sans-splash.json) | même delta ; splash retiré, bannière dessinée par la DLL, `Baldur.exe` = `InfinityLoader.exe` | Phase 6B réussie, Defender propre sur les 9 binaires ; 19 533 092 843 o ; Steam en attente |
| **r12** | **x2 · splash** | r11 x2 splash | `prepare_beta2_r12.py` · [reçu](../manifests/local-archive-beta.2-r12-area-animations-x2-splash.json) | splash durci `1A602A3E…` (Defender), DLL `E93E164D…` (rapporteur sans `CREATE_SUSPENDED`, icônes posées par la DLL), `bg2hd-steam.ps1` : `LogFile` du loader en mode splash | Phase 6B réussie, Defender propre sur les 10 binaires ; 19 533 412 480 o ; Steam en attente |
| **r13** | **x2 · splash** | r12 x2 splash | `prepare_beta2_r13_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r13-area-animations-x2-splash.json) | choix sprites séparés, plein écran pour profil neuf, options BG2 HD et polices, sélecteur | Phase 6B réussie · 19 533 449 264 o · [essais Steam en attente](historique/RELEASES_1.0.0.md#qualification-du-paquet) |
| **r14** | **x2 · splash** | r13 x2 splash | `prepare_beta2_r14_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r14-area-animations-x2-splash.json) | sprites 331/331 QA V2, DLL MPFIX v19, clipping objets sol, particules de mort HD et contours Bézier SPBLOOD | Phase 6B réussie · 19 301 563 865 o · Steam en attente |
| **r15** | **x2 · splash** | r14 x2 splash | `prepare_beta2_r15_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r15-area-animations-x2-splash.json) · [projection](../manifests/beta.2-r15-projection-candidate.json) | DLL v21 · brumes HD ×2 sur anciens SAV, recalage des vidéos Carte et rectangle natif au premier plan | Phase 6B réussie · 19 301 568 765 o · QA v21 et parcours visuel r15 acceptés (2026-12-21), cycle upgrade/retrait en attente |
| **r16 (projection)** | **x2 · splash** | r15 x2 splash | `prepare_beta2_r16_area_x2.py --plan` · [projection épinglée v4](../manifests/beta.2-r16-projection-candidate-v4.json) | Moteur 60/30 FPS, synchronisation de l'interpolation existante et préchargement, infobulles/migration EEex ; UI création ×4 ; réinstallation de quatre cartes ; shaders eau compatibles | QA moteur/UI Steam dev et eau PC pro, fixtures renderer/WeiDU réussies ; 24 385 entrées contenu. Delta intégré directement dans 1.0.0 r1. |

R10 · [build renderer](../tools/Build-BG2HDBeta2R10Renderer.ps1) · 15 tests natifs réussis. Cycle renderer r9 → r10 → restauration et contrat statique des sauvegardes vérifiés sur copie de test. [Qualification Steam r10](historique/QUALIFICATION_BETA2_R10.md) · diffusion publique bloquée, droits GUIBG en attente.

R12 (2026-12-16) · candidate définitive si la QA du soir passe. Parent r11 x2 splash, 15 membres réécrits, contenu inchangé. DLL `E93E164D…` ([build](../tools/Build-BG2HDBeta2R12Renderer.ps1), 15/15 tests) ; splash figé `release-inputs/startup/beta.2-r12/BG2HD-Splash.exe` = binaire testé sur Steam dev (3 lancements, 0 détection, aucune console). `runtime.startup_splash.loader_log` → `Publish-Splash` pose `LogFile=InfinityLoader-startup.log` (un splash r10 sans ce champ garde `LogFile=` vide) ; retrait le vide. 7 scénarios faux jeu verts (r10→r12, bannière r11→r12, réparation Steam, retrait). Analyse : [recette](../../../pipeline/recipes/startup-shell-20261215-v1/README.md#splash-durci-2026-12-16). Copie H: `installateur/0.1.0-beta.2/archive-20261216-beta2-r12-x2-splash/`.

R11 (2026-12-16) · DLL `A7B602A6…` ([build](../tools/Build-BG2HDBeta2R11Renderer.ps1), 15/15 tests, mêmes sources/options que Steam dev `3E13264B…`), GUI `4E958DA5…` (`--gui`). Mode sans splash : `bg2hd-steam.ps1` lit `startup_banner` (image + `LogFile=InfinityLoader-startup.log`, remplace un splash r10 à la mise à niveau ou après réparation Steam ; 4 scénarios sur faux jeu verts). Pas de r11 x4. Copies H: `installateur/0.1.0-beta.2/archive-20261216-beta2-r11-x2-{splash,sans-splash}/`.

R11 à intégrer (fait en r11) · réparation Steam r10 réussie ingame, barre à 0 % signalée sur WeiDU 1/1. [GUI](../bootstrap/Install-BG2HD-GUI.cs) · barre indéterminée pour un composant, libellé de réparation, journal accessible. [Localisation](../bg2hd/tools/bg2hd-locales.txt) · intégrer aussi la copie externe au ZIP. Compiler et lier l’exécutable installateur avec `compile_gui` / `bind_gui` de `prepare_alpha20_post_r16.py` pour actualiser son empreinte. Candidat local `build/beta2-r11/Install-BG2HD-GUI.exe` compilé avec le backend r10 x2 · transitions WinForms vérifiées par simulation des événements WeiDU · réparation à rejouer avec le ZIP r11.

Lancement : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_<rev>_area_x4.py`. Le script vérifie l’empreinte SHA-256 du parent (reçu), écrit `<sortie>.partial.zip`, lance Phase 6B puis renomme l’archive et écrit le sidecar `.sha256` et le reçu. Il refuse une destination existante. Durée : 15 à 20 minutes, environ 17 Go écrits. `--verify <zip>` relit une archive.

### Faire une nouvelle révision

- **Ajouter un correctif à la x4** : copier le générateur de la dernière révision et changer `PARENT`, `PARENT_RECEIPT`, `OUTPUT`, `RECEIPT`, la révision attendue du parent, la révision produite, `CHANGELOG` et `BUILD-STATUS`. Ne modifier que les membres listés dans `PATCHED` : les autres sont recopiés octet pour octet (`write_archive` + `transfer_entry`). `verify_variant` exige que l’écart avec le parent se limite à `PATCHED`.
- **x2 corrigée** : faite en r9 x2 avec `prepare_beta2_r9_area_x2.py`, qui part de r6 x2 et vérifie que ses empreintes de mise à jour correspondent à `content.json`. Ne jamais installer r6 x2 telle quelle. Pour une x4 complète construite depuis une x2 corrigée, relancer la projection de `prepare_beta2_r6_area_x4.py` sur ce nouveau parent après avoir corrigé son `decorate()` (voir le piège 2).
- **Vérificateur Phase 6B** : pour une archive de révision > r5, `Test-BG2HD-Phase6BPackage.ps1` lit `area_animation_variant` dans `BUILD-MANIFEST.json`. Pour `x4`, il appelle `tools/prepare_beta2_<revision>_area_x4.py --verify`. Pour `x2`, il appelle le contrôle de la cascade AR2804 puis `tools/prepare_beta2_<revision>_area_x2.py --verify`. Une nouvelle révision doit donc fournir ce fichier, sinon le test échoue.

### Pièges déjà rencontrés

1. **Les fichiers outils du dépôt écrasent ceux du paquet.** `prepare_beta2_r6.py` remplace `bg2hd/tools/{BG2HDMapOpening.cs,bg2hd-map-events.ps1,Install-BG2HD.ps1}` par leur copie du dépôt. Les ajouts faits seulement dans un ZIP (r5 : AR0606, AR1607, AR2102 et AR2804) sont alors perdus. Avant un build, comparer ces trois fichiers à ceux de l’archive parente (`diff` après extraction). Phase 6B rejette maintenant toute zone appelée par le TP2 et refusée par `bg2hd-map-events.ps1`.
2. **Les empreintes de mise à jour (`runtime-compatibility.json` → `renderer.startup_loading.refresh_components`)** doivent correspondre au contenu livré. Lors d’une mise à jour, l’installeur réinstalle chaque composant dont les fichiers diffèrent de ces empreintes, puis échoue si l’écart persiste (« Actualisation du composant N echouee »). Une installation propre ne déclenche pas ce contrôle et ne révèle pas le défaut. `decorate()` de la projection r6 x4 réécrit `iee-assets/areas/*/manifest.json` sans mettre à jour ces empreintes. Phase 6B compare maintenant chaque empreinte à `content.json`.
3. **Options INI validées mais jamais écrites.** Le moteur met `false` par défaut à la plupart des optimisations. Seules les clés de `owned_ini_keys.<owner>` sont écrites par `bg2hd-config.ps1`, qui crée la section si besoin et restaure à l’octet près au retrait. libdeflate est resté absent d’alpha.17 à r7. Le recensement du 2026-12-13 classe les autres options coupées comme des décisions documentées dans [`SUIVI_OPTIMISATION_HD.md`](../../../SUIVI_OPTIMISATION_HD.md). Les patchs EEex de démarrage restent en dev, et EEex officiel est livré.
4. **`manifests/runtime-compatibility.json` du dépôt est figé à alpha.18.** La source fiable est le membre `bg2hd/manifests/runtime-compatibility.json` de l’archive parente.
5. **Tester une mise à jour**, pas seulement une installation propre : installer la révision N puis N+1 par-dessus. Contrôler `WeiDU.log`, la fin de `SETUP-BG2HD.DEBUG`, `BUILD-STATUS.txt` à la racine du jeu et les clés INI attendues.
