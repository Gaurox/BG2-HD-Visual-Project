# Manifests and validation

This document applies during explicit finalization. Daily asset work follows
[`../../../docs/PRODUCTION_RAPIDE.md`](../../../docs/PRODUCTION_RAPIDE.md).
Current release tasks are listed under [Prochaine release après r5](#prochaine-release-après-r5).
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
## Candidat local alpha.20 r17

Manifeste historique · [r17](../manifests/local-archive-alpha.20-r17.json). Base · [r16](../manifests/local-archive-alpha.20-r16.json).
Les ZIP r17 ont été retirés le 2026-12-05.
Le [registre](../manifests/release.json) sélectionne Kalah ×2 (2180), la Promenade (1050), le naufrage v2 (4070), le bassin (2880),
AR2102 extérieur (2670), SPCHUNKS et le [chargement](../manifests/startup-loading-release-candidate.json).

```powershell
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_post_r16.py --stage work/alpha20-apres-r16
python -B releases/BG2-HD-Upscale/tools/assemble_alpha20_post_r16.py work/alpha20-apres-r16
```

- Sortie · delta vérifié, TP2, SHA-256, GUI compilée avec l’installateur projeté, liste des membres r16 à retirer.
- Commun · renderer avec libdeflate 1.26 · Route 2 conservée · `EffectHeadCacheMiB = 0` au Core · archive AR3017 sur 3226 · six atlas GUIBG ×2 sur 120 · bannière V3.
- Mise à niveau · correction des composants installés si leurs nouveaux fichiers manquent ou divergent · sélection du composant 4300 conservée.
- ZIP · Phase6B passé, SHA-256 de chaque membre, 37 WBM HD et 35 MP4 personnalisés.
- Qualification Steam en attente · installation neuve, mise à niveau, désinstallation et sauvegarde vanilla. Droits GUIBG en attente.

## Candidat local alpha.20 r18

Manifeste historique · [r18](../manifests/local-archive-alpha.20-r18.json). Base · [r17](../manifests/local-archive-alpha.20-r17.json).
Les ZIP r18 ont été retirés le 2026-12-05.
Famille **Animations personnalisées** · 6100 Kalah → 2180, 6110 Promenade → 1050,
6120 naufrage → 4070, 6130 bassin → 2880. Le mode complet inclut les quatre.
Mise à jour · le journal de désinstallation WeiDU identifie les scènes r17 possédées par une carte.
Cocher une scène transfère ses fichiers au nouveau composant.
Les commandes de projection ci-dessous utilisent le ZIP r17 comme source.

```powershell
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r18.py --stage .tmp/alpha20-r18/stage
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r18.py --stage .tmp/alpha20-r18/stage --package
```

## Candidat local alpha.20 r19

Manifeste historique · [r19](../manifests/local-archive-alpha.20-r19.json). Base utilisée pour l’assemblage · [r18](../manifests/local-archive-alpha.20-r18.json). ZIP retirés depuis.
Composant 6000 · `rendererHash` du plan = SHA-256 du moteur du ZIP · contrôle Phase6B.
WeiDU 249 · 400 variantes, 63 Route 2, 2 805 alias · retrait avec restauration exacte de
`chitin.key` et du callback EEex sur fixture.
Animations · contrôle d’un inventaire WeiDU uniquement si le fichier existe.

```powershell
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r19.py --stage .tmp/alpha20-r19/stage
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r19.py --stage .tmp/alpha20-r19/stage --package
```

## Version définitive locale 1.0.0 r3

- Parent r2 ; détection EEex avec WeiDU 251 corrigée, script des cinématiques nettoyé, GUI recompilée. [Reçu ZIP](../manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json) · 19 301 738 779 o · SHA-256 `8A32FABF3C086414F0B7C0373039FDA181313BBAE9B7837BE177D3F39BA664EB` · 24 611 membres. `tools/prepare_final_r3_area_x2.py --build` ; [détail](PROCHAINE_RELEASE.md#r3--blocage-eeex-de-la-r2-corrigé--2026-12-23).

## Version définitive locale 1.0.0 r2

- Parent r1, contenu du jeu inchangé ; GUI, splash, options, WeiDU 251 et lanceurs `.cmd` sans détection. [Reçu ZIP](../manifests/local-archive-1.0.0-r2-area-animations-x2-splash.json) · 19 301 738 419 o · SHA-256 `924AD1FEFA6289FFD24A1B0B345673E232E4AAEF448426E9F1D922AEA1E65FDA` · 24 611 membres / 24 613 entrées contenu. `tools/prepare_final_r2_area_x2.py --build` ; `--verify <zip>` ; [détail et reste à qualifier](PROCHAINE_RELEASE.md#r2--binaires-sans-détection-antivirus--2026-12-23).

## Version définitive locale 1.0.0 r1

- Parent r15 x2 splash + projection r16 v4 ; rapporteur bêta retiré, GUI recompilées, sources WeiDU extraites, décors groupés par zone. [Reçu ZIP](../manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json) · 19 305 427 567 o · SHA-256 `B1E760923A8AD291FE06280BC21BA0AC26C246AECFC8B845633E824092250D84` · 24 581 membres / 24 613 entrées contenu.
- `python -B releases/BG2-HD-Upscale/tools/prepare_final_r1_area_x2.py --build` ; `--verify <zip>` ; Phase 6B passée. Lecteur natif : 229 zones, 18 131 frames RGBA strictement identiques. [Résultats Nexus](NEXUS_VIRUS_SCAN.md#r1--packaging-adapté-2026-12-22). Base de compatibilité, Steam Clean à qualifier.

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
| **r13** | **x2 · splash** | r12 x2 splash | `prepare_beta2_r13_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r13-area-animations-x2-splash.json) | choix sprites séparés, plein écran pour profil neuf, options BG2 HD et polices, sélecteur | Phase 6B réussie · 19 533 449 264 o · [essais Steam en attente](PROCHAINE_RELEASE.md#qualification-du-paquet) |
| **r14** | **x2 · splash** | r13 x2 splash | `prepare_beta2_r14_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r14-area-animations-x2-splash.json) | sprites 331/331 QA V2, DLL MPFIX v19, clipping objets sol, particules de mort HD et contours Bézier SPBLOOD | Phase 6B réussie · 19 301 563 865 o · Steam en attente |
| **r15** | **x2 · splash** | r14 x2 splash | `prepare_beta2_r15_area_x2.py` · [reçu](../manifests/local-archive-beta.2-r15-area-animations-x2-splash.json) · [projection](../manifests/beta.2-r15-projection-candidate.json) | DLL v21 · brumes HD ×2 sur anciens SAV, recalage des vidéos Carte et rectangle natif au premier plan | Phase 6B réussie · 19 301 568 765 o · QA v21 et parcours visuel r15 acceptés (2026-12-21), cycle upgrade/retrait en attente |
| **r16 (projection)** | **x2 · splash** | r15 x2 splash | `prepare_beta2_r16_area_x2.py --plan` · [projection épinglée v4](../manifests/beta.2-r16-projection-candidate-v4.json) | Moteur 60/30 FPS, synchronisation de l'interpolation existante et préchargement, infobulles/migration EEex ; UI création ×4 ; réinstallation de quatre cartes ; shaders eau compatibles | QA moteur/UI Steam dev et eau PC pro, fixtures renderer/WeiDU réussies ; 24 385 entrées contenu. Delta intégré directement dans 1.0.0 r1. |

R10 · [build renderer](../tools/Build-BG2HDBeta2R10Renderer.ps1) · 15 tests natifs réussis. Cycle renderer r9 → r10 → restauration et contrat statique des sauvegardes vérifiés sur copie de test. [Qualification Steam r10](QUALIFICATION_BETA2_R10.md) · diffusion publique bloquée, droits GUIBG en attente.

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

## Bêta finale locale 0.1.0-beta.2 r6

- [Manifeste r6](../manifests/local-archive-beta.2-r6.json) · [générateur r6](../tools/prepare_beta2_r6.py) · base r5. Phase 6B et SHA-256 des 24 991 membres indexés vérifiés.
- Sprites monde xBR seul, Box et contours natifs. Renderer combiné avec libdeflate 1.26 et gestionnaire `IDC_HAND` de `94d6c4d27`.
- AR3017 laissé en l’état. `FALL2` reprend les octets Steam dev acceptés. Peau de pierre seule modifiée parmi les effets de la r5.
- Qualification Steam du ZIP en attente, diffusion publique bloquée dans le manifeste. Cycle WeiDU 1200/1360 vérifié sur fixture, installation dans les deux ordres et retrait avec un seul propriétaire restant.

## Bêta finale locale 0.1.0-beta.2 r5

- [Manifeste r5](../manifests/local-archive-beta.2-r5.json) · [générateur r5](../tools/prepare_beta2_r5.py) · base r4. Contrôle Phase 6B et SHA-256 des 24 971 fichiers indexés, dont le registre et le pack WEBENTD/Y31N096.
- Moteur dev validé pour la toile au sol. La [qualification du paquet](../manifests/local-archive-beta.2-r5.json) reste ouverte pour le cycle Steam.

## Prochaine release après r5

**Historique des demandes après r5.** Base et delta courants : [`PROCHAINE_RELEASE.md`](PROCHAINE_RELEASE.md#état-courant).

Revue finale du 2026-12-12 · export `BG2HD-QA-publication.json` · 422 zones, dont 407 `done`, 14 `issue` et 1 `fixed`. Les commentaires et les preuves locales priment pour distinguer un correctif livré, un candidat et un bug ouvert.

### Ajout UI après r9

- [x] **Intégrer le lot boutons UI accepté le 2026-12-14** (déjà dans r10) sur les deux éditions décor. Composants 120/125 · 516 images · +63,77 Mo installés · ≈+7,43 Mo ZIP. [Décisions, essais et reçus](../../../interface/gameplay-hud-bg2ee/BOUTONS_20261214.md) · [Candidat épinglé](../manifests/ui-buttons-20261214-release-candidate.json) · [Projection TP2, contenu, registre et mise à niveau](../tools/project_ui_buttons.py).

### Release finale · sprites créatures à 30 i/s

- [x] **(r11 x2) Remplacer le payload du composant 4200 par le catalogue interpolé `A48EECFE…`, installé sur Steam dev le 2026-12-16.**
  - Contenu : 331 animations, catalogue + 14 330 feuilles, 7 107 492 230 o (+2,60 Go installés face aux 4 502 864 802 o actuels ; écart ZIP à mesurer). 268 feuilles seulement communes avec le payload actuel.
  - Source figée : `release-inputs/creature-sprites-30fps-20261216-v1/` (liens physiques, SHA-256 revérifiés), [inventaire](../manifests/sprite-inventories/creature-sprites-30fps-A48EECFE22FBB358.json). Ne pas copier le dossier Steam dev : il garde 15 451 feuilles périmées (4,19 Go). Régénérer : `py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/release_inputs.py --expect A48EECFE…`.
  - Inclut l'agrandissement xBR décidé le 2026-12-13 (« Distribuer uniquement le pack de sprites xBR »).
- **Renderer :** le build combiné doit contenir l'interpolation créatures (DLL Steam dev `3E13264B…`, startup shell compris). Contrôle : `iee_creature_interpolation_probe` sur ce catalogue avec les oracles de chaque lot.
- **INI (`runtime-compatibility.json`, composant 4200) :** ajouter `EnableCreatureSpriteInterpolation=true` et passer `CreatureSpriteFilter` de `Nearest` à `Box` (configuration xBR validée).
- **Projection :** entrées `content.json` du composant 4200 (source, `source_run`, SHA-256, octets), copie `bg2hd/manifests/content.json`, `release-reconciliation.json`, sommes de contrôle. Mise à niveau : retirer les anciennes feuilles du composant.
- **Ne pas embarquer** les CRE de test `QQUA*`, `QMUL*`, `QCOL6405/6406` copiés dans l'override Steam dev.
- **QA historique r11** : quatre lots encore ouverts au 2026-12-16. Au 2026-12-19, les 331 IDs sont tous acceptés sous v19 sur Steam dev ; nouveau [candidat v2](../manifests/creature-sprites-30fps-release-candidate-v2.json), [QA V2](../../../sprite/QA_CLUA_R13_V2.md) et [projection r14](PROCHAINE_RELEASE.md).
- **Vérifier :** `audit_installed.py` sur l'installation du paquet (0 animation affichable non couverte), puis un personnage et un monstre en mouvement après mise à niveau.

### Release finale · lissage des masques d’occlusion WED

- [x] **(r11 x2) Intégrer le lissage global validé sur Steam dev le 2026-12-14** dans le renderer commun aux éditions décor ×2 et ×4. Compiler les sources du correctif avec les autres changements retenus, puis projeter `bg2hd/renderer/InfinityEngine-Enhancer.dll` via `project_combined_renderer`. Reporter le SHA-256 du build final dans le bundle renderer, les métadonnées du paquet, le rapporteur et les sommes de contrôle. [Contrat, preuve Steam dev et vérifications](../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/native-occlusion-sdf-20261214.md).

### Release finale · objets au sol xBR lissé

- [x] **(r11 x2) Remplacer le registre des objets au sol par la version xBR lissée, validée en jeu sur Steam dev le 2026-12-14.**
  - Périmètre : composant 4320, `payload_group` `icons-item-ground-x2`, 67 BAM `item-ground`. Les deux éditions décor ×2 et ×4 sont concernées.
  - Seul fichier à changer : `bg2hd/payload/icons-item-ground-x2/GroundItems-X2.registry`.
  - Source : `icons/batches/item-ground-xbr-lisse-runtime-20261214-v1/GroundItems-X2.registry`, sur G:, ignoré par Git.
  - Empreinte : `C417C12F…` (ReboutCX) → `F97DD9E998E032895CEA6CAFA972BB85E5E4021A05B6E3C21661E72B1B8AD08E`. Taille inchangée (1 656 592 o).
  - Inchangés : format `IEEGIX2`, géométrie, clé `EnableGroundItemIconX2`, TP2 et DLL.
- **Projection :**
  - Entrée `content.json` du composant 4320 : `source`, `source_run` (`icons/batches/item-ground-xbr-lisse-runtime-20261214-v1`), `sha256` et `model` (`xBR4X + lissage ReboutCX`).
  - Mettre aussi à jour la copie `bg2hd/manifests/content.json`, `release-reconciliation.json` et les sommes de contrôle du paquet.
  - Si le composant 4320 figure dans `runtime-compatibility.json` → `refresh_components` de l’archive parente, y reporter l’empreinte. Sans cela, la mise à niveau échoue (piège 2).
- **Vérifier :** l’écart avec le parent limité à ce registre et à ses métadonnées, puis Phase 6B. Sur le paquet, en mise à niveau, contrôler un objet au sol normal et surligné (Tab).
- [QA](../../../icons/index/qa-decisions/batches/20261214-item-ground-xbr-lisse-x2-ingame-accepted-v1.json) · [Recette et commandes](../../../icons/README.md#remplacement-par-xbr-lissé-2026-12-14).

### Release finale · lanceur sans détection antivirus

- [x] **(r11 x2 sans splash ; la r11 splash le garde pour le retest) Retirer le lanceur splash `BG2HD-Splash.exe` : Defender le classe `Trojan:Win32/Bearfoos.B!ml`.** Constaté sur Steam dev le 2026-12-14 à 23:40:50.
  - **Décision 2026-12-15 :** startup shell DLL validé pour l'instant. Retester le splash avant cette release, pour voir s'il peut être gardé : [procédure](../../../pipeline/recipes/startup-shell-20261215-v1/README.md#retester-le-splash-prochaine-release).
  - **Déroulé :** quarantaine de `Baldur.exe` pendant le jeu. Steam a ensuite remis 40 fichiers vanilla : `Baldur.exe`, `chitin.key` et 37 films HD. Le fichier `bg2hd/startup/BG2HD-Splash.exe` a été détecté par simple lecture.
  - **Détections précédentes :** aucune, présent depuis alpha.17. Probablement une mise à jour du modèle de Defender.
  - **Motifs probables :**
    - exécutable non signé nommé `Baldur.exe`, à la place du binaire signé de l'éditeur ;
    - icône Steam officielle et titre « Baldur's Gate II: Enhanced Edition » ;
    - aucune information de version ;
    - lancement d'un processus enfant `SW_HIDE` avec `CREATE_NEW_CONSOLE` et sorties redirigées.
  - **Cible :** `Baldur.exe` = copie octet pour octet d'`InfinityLoader.exe`. Le préflight `bg2hd-steam.ps1` l'accepte déjà (`Same $baldur $loaderHash` → `installed`). Montage actif sur Steam dev depuis le 2026-12-15, analyse Defender locale propre.
  - **Écran de démarrage et autres fonctions du shim :** repris dans la DLL (`src/iee/startup_shell.cpp`), installés sur Steam dev le 2026-12-15, QA en jeu à faire. Bannière, console masquée, rapporteur `--watch`, icônes et barre des tâches, instance unique. Journal : `LogFile=InfinityLoader-startup.log` à fusionner dans `InfinityLoader.ini` par l'installateur. Écarts et tableau complet : [recette](../../../pipeline/recipes/startup-shell-20261215-v1/README.md).
  - **À modifier :**
    - `bg2hd/tools/bg2hd-steam.ps1` : `Publish-Splash`, `Test-OwnedSplashShim`, état `startup_splash` ;
    - `bg2hd/startup/` (`BG2HD-Splash.exe`, `BG2HD-Startup.png`) et `bg2hd/manifests/startup-release-candidate.json` ;
    - entrée `release-inputs/startup/alpha.17/BG2HD-Splash.exe` ;
    - `checksums.sha256`, manifestes d'archive et `README_FR/EN` (shim `Baldur.exe → InfinityLoader → BaldurReal.exe`).
  - **Mise à niveau :** une installation dont `Baldur.exe` = splash, ou dont `Baldur.exe` a été remplacé par Steam (`steam-repaired`), doit repasser à la copie du loader. `Repair` doit aussi remettre `chitin.key` (`bg2hd/state/map-opening/chitin.key`) et les films du manifeste `movie-release-candidate.json`.
  - **Défaut connu de `Repair` :** il refuse aujourd'hui si la DLL diffère de la release (`Renderer modifie hors BG2HD`).
  - **Avant publication :** analyser chaque exécutable et DLL de l'archive extraite avec `MpCmdRun.exe -Scan -ScanType 3 -File <fichier> -DisableRemediation`. Bloquer la publication sur toute détection. Limite : cette analyse ne couvre pas une détection comportementale à l'exécution.
  - **Testeurs beta.2 r10 :** les prévenir du risque. Déclaration de faux positif auprès de Microsoft, sur décision de l'utilisateur.

### Correctifs validés ou prêts techniquement à intégrer

Les cases cochées ci-dessous indiquent une intégration dans le ZIP r6. Les contrôles en jeu sur le paquet restent ouverts.

- [x] **Report a Bug — Intégrer le retour du curseur main Windows.** Survol confirmé sur Steam dev le 2026-12-13. Conserver le gestionnaire `IDC_HAND` de `94d6c4d27` dans le renderer combiné. Sur le paquet, vérifier la main au survol et le retour du curseur du jeu à la sortie du bouton. [Suivi Steam dev](../../../maps/SUIVI.md#contrôles-après-la-revue-complète-des-cartes).

- [x] **Peau de pierre — Intégrer le contour Bézier 31 de `SPSTONES`, validé sur Steam dev le 2026-12-12.** Composant Effets 4100 · remplacer le BAM porteur `127×149`, centre `64,85`, et les 70 textures ×2 à 30 i/s. Mettre à jour la géométrie du registre v4 et reconstruire ses index de stockage liés sur le candidat. Unique correctif de contour de sort retenu le 2026-12-13. Vérifier les 71 SHA-256, l’identité des 38 effets restaurés avec r5 et le lancement du sort sur Steam. [Périmètre](../../../effects/batches/spstones-bezier-20261212-v1/release-scope.json) · [Recette et contrôle du paquet](../../../effects/batches/spstones-bezier-20261212-v1/README.md).

- [x] **OH7300 — Intégrer le correctif des brumes ×2 validé sur Steam dev le 2026-12-12.** Le BAM du composant Effets 4100 (`OHHNECR`, canevas 122×73) empêchait la substitution HD du décor. Composant 3038 · 14 occurrences dans `OH7300.ARE` → `OH73NECR`, BAM porteur de géométrie native, 31 frames ×2 reprises à l’identique, registre v4 et CRC de l’index alignés. Conserver `OHHNECR.bam` pour son VVC. Régénérer le CRC de `OH7300.grouped` si le paquet utilise l’archive groupée. Couvrir les sauvegardes contenant déjà `OH7300.ARE` lors de la mise à niveau et vérifier le rendu ×2 sur le paquet. [Générateur testé octet pour octet](../../../pipeline/scripts/build_oh7300_necro_alias.py).
- [x] **AR2804 — Embarquer le raccord de cascade x2 validé le 2026-12-10.** Le signalement « waterfall » de la revue finale du 2026-12-12 est couvert par ce correctif (confirmé par l’utilisateur le 2026-12-12) ; les 6 fichiers du candidat sont présents dans `release-inputs/` et identiques au Steam dev (SHA-256 vérifiés le 2026-12-12). `repack_local_candidate.py <r5.zip> <nouveau.zip> --next-revision rN --plan` projette le composant 3166 et son actualisation sur les installations existantes. `AR2804.grouped`, `AR2804.ARE`, `AM28ADD.BAM`, `AM28NUL.BAM`, index v4 et registre x2 contrôlés par SHA-256 dans Phase 6B. [Candidat](../manifests/ar2804-waterfall-release-candidate.json) · [Projecteur](../tools/project_ar2804_waterfall.py).
- [x] **Intégrer les deux masques `BUTRFLY` d’AR0309.** Validés en jeu par l’utilisateur sur Steam dev le 2026-12-06. Liaisons `(940,335)` et `(980,381)`, x2, 36 phases à 30 i/s par occurrence. Reprendre le registre v4 et les 158 images du pack dev `config://bg2ee_game_root/iee-assets/areas/AR0309`. Régénérer l’index d’AR0309 et son contenu dans l’archive groupée, puis vérifier la résolution des deux variantes dans le pack emballé. Registre dev SHA-256 `EB8736A969BE709B86DB9284B4C5FD324626338C0369CE89AA265BB35700FAF0`. Reçus d’installation et recettes associées [papillon du haut](../../../animations/batches/ar0309-butrfly-cage-20261206-v1/installation.json) · [papillon du bas](../../../animations/batches/ar0309-butrfly-cage-lower-20261206-v1/installation.json).
- [x] **AR0408 et AR0703 — Intégrer le jet des temples d’Ilmater.** Candidat v4 installé et vérifié par SHA-256 sur Steam dev. Projeter le BGRA partagé, la DLL et `fpSEAM.glsl`. Valider en jeu sur les deux cartes la chute des gouttes et la vasque à 30 i/s. La QA v4 explicite reste ouverte. [Candidat Ilmater](../manifests/ilmater-jet-release-candidate.json).
- [x] **AR0413 — Corriger les tuiles noires de l’écran Carte de la zone.** Validé en jeu le 2026-12-07. Appliquer le delta au `ZV0413.TIS` ×1 lors de la génération du terrain de carte par l’installateur. Vérifier la copie générée en installation neuve et en mise à niveau. [Recette avec SHA-256 source et résultat](../../../pipeline/recipes/ar0413-zone-map/patch_zv0413.py).
- [x] **AR2300 — Intégrer le delta des cinq tuiles secondaires au départ de `FALL2`.** Disparition des liserés confirmée sur Steam le 2026-12-08. Reprendre le candidat `override/A230077.PVRZ` (IDs `4937–4939, 4960–4961`) après recompression du décor, en conservant ses blocs BC3 exacts. [Page candidate et delta SHA-256](../../../maps/AR2300/runs/fall2-secondary-pvrz-ab-20261208-v1/delta.json).
- [x] **AR1300 — Intégrer le pont-levis v5, jour et nuit, validé sur Steam dev le 2026-12-12.** AR1300 n’a pas de WED/TIS de nuit : le moteur teinte les tuiles par `CInfinity::m_rgbGlobalLighting` (+0x32C), la vidéo restait en lumière de jour. Le renderer applique désormais cette couleur à `BRIDGE01` seul (commit `414267b26`, nuit observée `0xC86464`). Média refait depuis MiniMax `00551` (seed `418736290512077`, Veda Sparse Attention désactivé, aucun flash) : 7 fichiers `iee-assets/bridge-transition/BRIDGE01-*`, pages PVRZ, TIS/WED et config inchangés. Pointer `project_ar1300_bridge.py` sur le candidat v2 et compiler le renderer avec `414267b26`. Vérifier les SHA-256 des médias dans le paquet, puis F9 de jour et de nuit après installation Steam. [Candidat v2](../manifests/ar1300-bridge-release-candidate-v2.json) · [QA v5](../../../maps/AR1300/qa/ar1300-bridge-video-20261212-v5.json) · [QA nuit](../../../maps/AR1300/qa/ar1300-bridge-night-lighting-20261212-v1.json).
- [x] **AR1304 — Intégrer le pont-levis jour et nuit, validé sur Steam dev le 2026-12-12.** Même géométrie et mêmes cellules `BRIDGE01` qu’AR1300, tuiles relevées propres (4853–4898). Le renderer (`6192651b5`, après `414267b26`) réutilise les médias AR1300 v5 sans recomposition. À projeter : installer les 7 médias et la clé `EnableBridgeTransitionPreview` aussi avec le composant 1360 seul, retrait seulement quand 1200 et 1360 sont désinstallés. Vérifier installation 1360 seul, 1200+1360, retrait dans les deux ordres, puis le pont sur AR1304 de jour et de nuit. [Candidat](../manifests/ar1304-bridge-release-candidate.json) · [QA](../../../maps/AR1304/qa/ar1304-bridge-video-20261212-v1.json).
- [x] **AR2800 — Intégrer la nuit de la grille GATE02, validée avec réserve sur Steam dev le 2026-12-12.** Pas de nouvelle vidéo : le renderer (`8e1eb2cc1`) multiplie la vidéo v2 par `night-ratio.bgra` quand `AR2800N.WED` est rendu ; fichier absent = comportement v2. À projeter : ajouter `iee-assets/bridge-transition/AR2800/night-ratio.bgra` (SHA-256 dans le candidat) à l’installation et au retrait du composant 2840. Si les tuiles HD AR2800/AR2800N changent, régénérer avec `maps/AR2800/runs/ar2800-gate-night-20261212-v1/make_night_ratio_v2.py`. Vérifier GATE02 de jour et de nuit sur Steam. [Candidat](../manifests/ar2800-gate02-night-release-candidate.json) · [QA](../../../maps/AR2800/qa/ar2800-gate02-night-20261212-v1.json).
- [x] **AR2806 — Intégrer la nuit des branches et parasites, validée sur Steam dev le 2026-12-12.** Correctif DLL seul (`0c98ffbf6`, après `414267b26`) : teinte moteur `m_rgbGlobalLighting` appliquée aux branches VINE1-4 et aux parasites CREAT1-3 ; aucun média ajouté. Vérifier sur Steam une branche et un parasite de jour et de nuit. [Candidat](../manifests/ar2806-night-lighting-release-candidate.json) · [QA](../../../maps/AR2806/qa/ar2806-night-lighting-20261212-v1.json).
- [x] **AR2300 — Reprendre `FALL2` tel que corrigé en jeu.** Conserver le rendu Steam dev accepté le 2026-12-13, avec ses frames installées et le BAM porteur en place. Vérifier la substitution HD sur le paquet et la restauration au retrait du composant.

### Bugs ouverts et améliorations à évaluer

- [x] **AR3017 — Défaut de contour laissé en l’état.** Retouche abandonnée sur décision utilisateur le 2026-12-13.

### Vérifications du candidat et décisions de publication

- [ ] **AR0202 — Rejouer les toiles et pièges sur le paquet.** La r5 contient le correctif de déploiement immédiat de la toile `WEBENTD` / `Y31N096`, validé sur Steam dev. Vérifier en jeu le préchargement des premières images des autres pièges. [Qualification r5](../manifests/local-archive-beta.2-r5.json).
- [x] **AR1607 — Jouer la transition du naufrage de Saemon jusqu’à AR2300 dans une partie normale.** Validé en jeu le 2026-12-13 sur l’installation Steam r9 x4 : partie neuve, `StealShip`=1 et `AsylumPlot`=78, dialogue avec Saemon sur AR1600 puis enchaînement naturel jusqu’à AR2300. La demande de vérification porte sur les conditions réelles de déclenchement. [Candidat avec fondu](../manifests/ar1607-shipwreck-release-candidate-v2.json).
- [x] **AR1300 / AR1304 — Pont-levis d’Arnise.** Validé en jeu le 2026-12-13 sur l’installation Steam r9 x4.
- [x] **AR2300 — Cascade `FALL2` acceptée telle qu’installée sur Steam dev.** Décision utilisateur le 2026-12-13.
- [ ] **Qualifier les autres effets en jeu.** Piège à crâne, Piège temporel et Colonne de feu. Candidat dev vérifié techniquement avec trois tests ciblés, 201 images préchargées (8 936 448 octets), [184 correspondances moteur](../../../effects/batches/webentd-hold-final-pose-20261206-v1/impact-phase-contracts.tsv) et zéro lecture à froid sur ces correspondances.
- [ ] **Qualifier le cycle Steam du paquet.** Installation neuve, mise à niveau, désinstallation et restauration vanilla.
- [x] **Valider en jeu la variante xBR.** Configuration acceptée par l’utilisateur le 2026-12-07 sur Steam dev. Sprites monde · xBR ×2 + Q3M K6 pour les 78 IDs Character, xBR brut ×2 pour les 253 IDs non-Character traités. Filtre HD `Box`, contours `Native`. Catalogue `886F2F622AD6A0C8E09020977EB6709D42D5AA0ED1C06C501EC078500DC72032`. [Configuration et comparatifs](../../../sprite/REFONTE_HFV2.md#comparatifs-et-branchements).
- [x] **Distribuer uniquement le pack de sprites xBR.** Décision utilisateur le 2026-12-13.

## Bêta finale locale 0.1.0-beta.2 r4

[Manifeste r4](../manifests/local-archive-beta.2-r4.json) · [Conservation des ZIP](../../../docs/SAUVEGARDE_INSTALLATEUR_H.md).

- Base `0.1.0-beta.2 r3` · emballage via `tools/prepare_beta2_final.py --r4 --launcher <exe>`.
- Lanceur Steam · identité de groupe Windows, ressource d’icône officielle, relance par Steam. Icône vérifiée dans la barre des tâches sur l’installation BG2EE.
- Installateur graphique · code de zone et libellé spécifique pour les 16 animations personnalisées. Affichage vérifié dans les 12 langues sur le binaire du ZIP.

## Après r4 · Effets HD à l’impact

- **Candidat dev installé le 2026-12-06.** [DLL de test](../../../build/iee-impact-opening-20261206-v1/candidate-build/Release/InfinityEngine-Enhancer.dll) · SHA-256 `019E65313AEA54C42545DE79AAA04C371E8AD45BFA5DD61D4F53D721CA6C9001` · [source du préchargement](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/effect_animation_x4_registry.cpp).
- **Périmètre moteur global.** Toile `WEBENTD`/`WEBENTH` et alias `Y31N096`/`Y31N097` préchargés intégralement. Six premières phases par cycle et profil pour Piège à crâne (`SKLT`, `SKLH`), Piège temporel (`SPSETTID`, `SPSETTIH`) et Colonne de feu (`SPFLAST2`, `SPFLSRIN`).
- **Toile validée en jeu le 2026-12-06.** Rendu HD dès l’impact, contours et stabilité du déploiement. Sorts mage `SPWI215` et druide `SPDR201` validés par l’utilisateur, tous deux via `WEB.PRO`. CLUA via `C:Eval('ForceSpellRES("SPWI215",Player2)',0)` ou `SPDR201`.

## Bêta locale 0.1.0-beta.2 r3

[Manifeste r3](../manifests/local-archive-beta.2-r3.json) · [Conservation des ZIP](../../../docs/SAUVEGARDE_INSTALLATEUR_H.md).

- Base `0.1.0-beta.2 r1` · options, TP2 et contenu HD conservés. Projections par `tools/prepare_beta2_final.py`.
- `Uninstall-BG2HD-GUI.exe` · 12 langues, conservation d’EEex ou retour vanilla. `Uninstall-BG2HD.exe` · menu console.
- Lanceur · icône officielle Steam intégrée. Copie BG2EE 2.7.3.0 · icône de fenêtre, curseur main sur le bouton, formulaire au premier plan et réduction du jeu en plein écran vérifiés.
- Contrôle Phase 6B et SHA-256 de chaque membre. ZIP retirés de G: et H: lors de la rotation r5.

## Candidat local alpha.20 r20

Archive vérifiée · [r20](../manifests/local-archive-alpha.20-r20.json). Base · [r19](../manifests/local-archive-alpha.20-r19.json).
Catalogue · 16 cartes, une entrée par carte, composants identiques au contrat runtime r19.
Le menu en jeu projette le même catalogue en anglais et affiche l’état WeiDU en lecture seule.

```powershell
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r20.py --stage .tmp/alpha20-r20/stage
python -B releases/BG2-HD-Upscale/tools/prepare_alpha20_r20.py --stage .tmp/alpha20-r20/stage --package
```
