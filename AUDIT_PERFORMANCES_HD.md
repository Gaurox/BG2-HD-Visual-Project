# Audit performances — BG2 HD Visual Project (alpha.16)

Date : 2026-11-23. Périmètre : renderer `InfinityEngine-Enhancer.dll` alpha.16
(SHA-256 `C3934AD1…`, identique installé/release), payload `content.json` (24 906 entrées,
20,7 Go), installation locale Steam, journaux `InfinityEngine-Enhancer*.log` du 2026-11-21 au
2026-11-23. Aucun code, asset, INI ou manifeste modifié.

Légende des niveaux de preuve :

| Tag | Sens |
|---|---|
| **[MESURÉ]** | chiffre lu dans les journaux du renderer ou mesuré sur le payload/PC de référence |
| **[CODE]** | comportement établi par lecture du source, coût non isolé en jeu |
| **[BENCH]** | micro-benchmark hors jeu (scratchpad, MSVC /O2, même PC) |
| **[HYP]** | hypothèse plausible, non mesurée ; à confirmer par le protocole §6 |

Réserve : toutes les mesures viennent du PC haut de gamme de développement, avec un INI de dev
(diagnostics actifs, voir §1.4). Aucune mesure sur PC modeste n'existe encore.

---

## 0. Synthèse

| # | Goulot | Symptôme | Preuve | Coût actuel (PC réf.) | Priorité |
|---|---|---|---|---|---|
| G1 | 159 atlas UI x4 (2 160 Mio DXT5 bruts) lus **en entier** au démarrage et gardés en RAM privée | démarrage lent, RAM | [MESURÉ]+[CODE] | 1,3 s chaud / 2,8 s froid NVMe ; 2,1 Gio privés | P0 |
| G2 | ~35 hooks activés un par un (`MH_EnableHook` → gel de tous les threads à chaque appel) | démarrage lent | [MESURÉ] motif 57–60 ms/hook ; mécanisme [CODE]/[HYP] | ~2,6 s à chaque lancement | P0 |
| G3 | `CResPVR::Demand` synchrone : inflate zlib 1.2.11 de pages 4–16 Mio sur le thread de rendu | saccade 1re ouverture carte | [MESURÉ] | AR0900 : 833 ms / 25 pages, 97 % hors upload | P0/P1 |
| G4 | Empreinte FNV-1a octet par octet de **chaque** upload DXT5 (y compris pages de carte) avant tout filtre de taille | aggrave G3 | [CODE]+[BENCH] | 13,1 ms par page 4096² DXT5, ~3,3 ms par 2048² DXT5 | P0 |
| G5 | Têtes d'effets (256 Mio, 2 786 lectures aléatoires) chargées **avant** libération de la barrière de démarrage | démarrage (disque lent) | [CODE]+[MESURÉ] | 0,11–0,24 s NVMe ; [HYP] 10–30 s HDD | P1 |
| G6 | WATER_ROUTE2 : SHA-256 de 612 fichiers (680 Mio) au démarrage ; **actuellement 236 tailles divergentes → registre entièrement rejeté** | démarrage + régression visuelle | [CODE]+[MESURÉ] | 0,18–0,7 s aujourd'hui ; ~2–3 s si registre valide | P1 (+ bug) |
| G7 | Frames de sprites « lazy » lues + SHA-256 + décompressées sous mutex sur le thread de rendu | micro-saccades combat (HDD) | [CODE] | [HYP] 5–15 ms par miss sur HDD | P1 |
| G8 | Logger : `flush_on(info)` synchrone, écrit depuis le thread de rendu | micro-saccades | [CODE] | [HYP] 0,05–5 ms par ligne selon disque/antivirus | P1 |
| G9 | RAM privée 3,33 Go dès la 1re zone ; budgets fixes (effets 768 Mio CPU / 288 Mio GPU) indépendants de la machine | pagination 8 Go | [MESURÉ]+[CODE] | 3,33 Go privés, pic WS 3,52 Go | P1 |
| G10 | VRAM : pages carte 16 Mio, cache natif 128 pages ; atlas UI ×16 ; effets RGBA non compressés | iGPU / 2 Go VRAM | [CODE]+[HYP] | jusqu'à 416 Mio par tileset ; pire théorique cache natif 2 Gio | P2 (mesurer) |
| G11 | Composites de personnages : 1 texture GL créée/uploadée/supprimée par calque et par frame | CPU pilote iGPU | [MESURÉ] ~660 `glGenTextures`/s | négligeable NVIDIA ; [HYP] coûteux Intel | P2 |
| G12 | 12 569 fichiers dans `override` (7 928 PVRZ de carte) | démarrage moteur | [HYP] | non mesuré | P2 |

Gains attendus cumulés P0 (estimation, PC réf.) : init DLL chaude **4,3 s → ~0,4 s** ; froide
**7,4 s → ~1 s** ; RAM privée au menu **−2,1 Gio** ; demande de pages 4096² **−35 à −40 %**.
Sur HDD, le gain de démarrage dépasse probablement 15 s (lecture séquentielle de 2,1 Gio évitée).

---

## 1. Diagnostic technique

### 1.1 Chaîne de démarrage (bloquante pour le jeu)

Code : `engine/InfinityEngine-Enhancer/source-patchee/src/iee/dll_main.cpp` (l.141–262), puis
`hooks::install_all` (`hooks.cpp:5872`). Tout est séquentiel sur un seul thread ; la barrière
`Renderer startup barrier released` bloque l'hôte (`InitBindings` d'EEex) jusqu'à la fin.

| Étape | Fichier | Travail | Chaud [MESURÉ] | Froid [MESURÉ] |
|---|---|---|---:|---:|
| textures eau | `water_textures.cpp` | 6 Mio RGBA | <0,01 s | <0,01 s |
| WATER_ROUTE2 | `water_route2_registry.cpp:85-150` | taille + SHA-256 de chaque fichier (WED/TIS/PVRZ) | 0,18 s | 0,70 s |
| atlas UI x4 | `biglogo_ui_upscale.cpp:250-300` | `ifstream` + `vector` 4–16 Mio par atlas, ×150 | **1,42 s** | **2,76 s** |
| registres (icônes, paperdolls, anim. zone, effets, sprites) | divers `prepare()` | index + SHA-256 d'index + **warm têtes effets 256 Mio** (`effect_animation_x4_registry.cpp:926-941`, `EffectFrameCache::warm` attend) | 0,19 s | ~0,5 s |
| hooks | `hooks.cpp::install_all`, `core/hooking.h::enable()` | ~35 `MH_EnableHook` individuels | **2,6–2,7 s** | 3,3 s |
| **Total barrière** | | | **4,29–4,53 s** | **7,37 s** |

Mesures : 5 sessions du 2026-11-23 (`InfinityEngine-Enhancer.1.log` l.64069, `.log` l.613, 2236,
2937, 3644). Commande de reproduction :

```powershell
Select-String -Path "$env:BG2EE_GAME_ROOT\InfinityEngine-Enhancer*.log" -Pattern 'initializing\.\.\.|startup barrier released' | Select-Object -Last 10
```

Détails :

- **G1 atlas UI.** `biglogo::prepare` lit chaque `.dxt5` (taille = source × 16) dans un
  `std::vector` gardé jusqu'à `release()`. `try_replacement` (appelé dans
  `detour_glCompressedTexImage2D`, `shader_probe.cpp:2267`) n'a besoin que de
  `(largeur, hauteur, octets, empreinte source)` pour décider ; les pixels x4 ne servent qu'au
  moment de l'upload. Release : 159 fichiers, 2 160 Mio (`content.json`, kind `ui`,
  `iee-assets/*.dxt5`, dont 73 `UIREVIEW-*`, 68 `GAMEPLAY7B-*`).
  Débit implicite à froid : 2,1 Gio / 2,76 s ≈ 780 Mo/s → disque SATA 500 Mo/s ≈ 4,5 s,
  HDD 120 Mo/s ≈ 18 s [HYP calculée].
- **G2 hooks.** Chaque ligne « … scope installed » est séparée de 57–60 ms, indépendamment de la
  fonction. `Hook::enable()` appelle `MH_EnableHook`, qui gèle/dégèle les threads du processus
  (énumération système via ToolHelp) à chaque appel. `Hook::queue_enable()` +
  `MH_ApplyQueued` existent déjà (`core/hooking.h:52-67`) mais ne sont utilisés que par
  `shader_probe.cpp:2596`. 35 appels `.enable()` dans `hooks.cpp`.
  Le coût par gel dépend du nombre de threads du système [HYP] : il peut être plus faible ou plus
  fort sur une autre machine, mais reste multiplié par 35.
- **G5 têtes d'effets.** `warm()` attend la fin de lecture des deux premières phases de chaque
  cycle (733 ressources) : 256 Mio en 2 786 lectures. Sur NVMe chaud : 0,24 s de lecture
  cumulée. Les lectures sont dispersées dans `EffectSharedTiles-X4.bin` (2,8 Gio) [HYP : sur HDD,
  ~2 800 accès aléatoires × 5–10 ms = 14–28 s].
- **G6 WATER_ROUTE2.** Validation : `file_size` puis SHA-256 de chaque fichier de chaque entrée
  (`validate_entry`). Registre généré : 612 fichiers, 680 Mio. Actuellement **236 fichiers ont
  une taille différente du payload alpha.16** (vérifié contre `content.json` et l'installation),
  donc la plupart des SHA-256 sont évités… et les 188 entrées sont rejetées :
  `WATER_ROUTE2 registry has no validated entry; native q=0 fallback is active`.
  Cause probable : recompression RDO T=32 des PVRZ (`pipeline/recipes/map-rdo-t32-20261122-v1`)
  postérieure au registre. **Régression visuelle probable de l'eau route2 en alpha.16** — hors
  performance, à confirmer en jeu avant toute action.

### 1.2 Première ouverture d'une carte HD (saccade)

Chemin natif (preuve statique : `docs/validation/map-page-offframe-phase3b0.md`) :
`CResPVR::Demand` → lecture `CRes` → `glGenTextures`/bind → allocation → **zlib `uncompress`
(wrapper `0x4000F0`, zlib 1.2.11 embarqué)** → `glCompressedTexImage2D` (détourné par le
renderer) → libération. Appel indivisible, thread de rendu, à la première apparition d'une page.

Mesures [MESURÉ] (`PVR demand phase telemetry (area total)`, PerformanceLogs=true) :

| Zone | Date | Pages matérialisées | Lu (Mio) | Demand total | dont upload GL (CPU) | Résiduel (I/O + inflate + hash) |
|---|---|---:|---:|---:|---:|---:|
| AR0900 | 11-23 | 25 | 119 | 833 ms | 24 ms | **809 ms** |
| AR0700N | 11-22 | 209 | 226 | 2 253 ms | 57 ms | 2 194 ms |
| AR1000 | 11-21 | 226 | 164 | 1 668 ms | 129 ms | 1 537 ms |
| AR0700 | 11-22 | 104 | 122 | 1 167 ms | 32 ms | 1 134 ms |
| AR0602 | 11-23 | 23 | 8 | 114 ms | 7 ms | 107 ms |

Historique B2f (`docs/validation/map-page-offframe-phase3b2f.md`) : pire appel unitaire 42 ms
(AR0900) ; budget visé 8 ms jamais tenu par un appel natif.

Décomposition d'une page 4096² DXT5 (16 Mio décodés, ~6 Mio sur disque) :

| Phase | Coût PC réf. | Preuve |
|---|---:|---|
| inflate zlib | ~20–36 ms | [BENCH] zlib Python 36 ms/page (A0900*), cohérent avec le résiduel |
| FNV-1a 64 bits de l'upload (G4) | **13,1 ms** | [BENCH] `fnv1a64` recopié (`biglogo_ui_upscale.cpp:242`), 16 Mio, meilleur de 10 |
| upload GL côté CPU | ~1 ms | [MESURÉ] `maximumGlCompressedUploadMs` 0,8–2,0 |
| lecture disque | ≤ quelques ms (cache OS chaud) | [MESURÉ] `readBytes` |

**G4 détail.** `detour_glCompressedTexImage2D` appelle `biglogo::try_replacement` dès que l'UI
x4 est activée (cas release : `EnableGameplayMenusX4`, `EnableSelectorX4`). `try_replacement`
calcule `fnv1a64(originalData, byteCount)` **avant** de comparer largeur/hauteur/taille aux
atlas connus, pour tout upload `TEXTURE_2D` niveau 0 DXT5. Les pages de carte DXT5 (2 523 pages)
paient donc une empreinte inutile. Introduit avec les composants UI (alpha.10–11) [HYP datation].

Recensement du payload carte [MESURÉ] (en-têtes PVR de 7 928 PVRZ) :

| Format page | Pages | Disque | Décodé (= VRAM) | inflate/page [BENCH] | FNV/page [BENCH] |
|---|---:|---:|---:|---:|---:|
| 2048² DXT1 | 5 405 | 3 977 Mio | 10 810 Mio | ~5 ms | 0 (pas DXT5) |
| 2048² DXT5 | 2 120 | 2 051 Mio | 8 480 Mio | ~9 ms | ~3,3 ms |
| 2112² DXT5 | 93 | 115 Mio | 396 Mio | ~9 ms | ~3,5 ms |
| 4096² DXT5 | 310 | 893 Mio | 4 960 Mio | ~36 ms | ~13 ms |

Par tileset (somme des pages, une variante) : médiane 16 Mio, p90 112 Mio, max 416 Mio
(A0900, A0900N, A0300, A0500, A0700, A0700N, A1000, A1100).

Piste rejetée : conversion sans perte DXT5→DXT1. Échantillon de 60 pages DXT5 : 0 page
entièrement opaque, 72,5 % de blocs opaques en moyenne (alpha réellement utilisé : liquides,
overlays). [MESURÉ]

Autres éléments du chargement de zone [MESURÉ] (`Map load telemetry`) : `engineLoad` 34–107 ms,
`totalDetour` 58–339 ms (pack d'animations de zone 25–29 Mio RGBA lu dans le détour, à froid).
Pics de présentation lors des chargements de sauvegarde : 505–668 ms (écran de chargement
inclus) ; démarrage : 1 078 ms. Le chargement lui-même est acceptable ; la saccade perçue vient
des `Demand` des frames suivantes.

### 1.3 Mémoire

[MESURÉ] `Area-animation process resource telemetry` au premier chargement :
`privateBeforeBytes=3 331 457 024`, `workingSetBeforeBytes=3 092 975 616`,
`peakWorkingSetAfterBytes=3 521 712 128`.

Ventilation estimée de la mémoire privée du renderer :

| Poste | Taille | Nature | Preuve |
|---|---:|---|---|
| atlas UI x4 (G1) | 2 160 Mio | privée, permanente | [CODE]+[MESURÉ] |
| cache CPU effets | ≤ 768 Mio (dont têtes 256 Mio chargées au démarrage) | privée, bornée | [MESURÉ] `bytes=268435232/805306368` |
| métadonnées effets | 32 Mio | privée | [MESURÉ] `metadataBytes=32518742` |
| dictionnaire/tiles effets (3,4 Gio) | — | **mappés** (`MapViewOfFile`), non privés | [CODE] `core/effect_shared_tile_index.h` |
| sprites : cache lazy + métadonnées shards | ≤ 128 + 128 Mio | privée, bornée | [CODE] `creature_sprite_x2.h:36-39` |
| sprites : cache textures | ≤ 128 Mio | privée, bornée | [CODE] `creature_sprite_x2.cpp:164` |
| anim. de zone résidente | 25–30 Mio par zone | privée | [MESURÉ] |
| moteur + EEex | ~0,5–1 Gio | — | [HYP] |

Les budgets sont des constantes ou des valeurs INI fixes, sans adaptation à
`GlobalMemoryStatusEx`. Sur 8 Go (≈5 Go utilisables après Windows/Steam) : renderer à ~3,3 Go au
menu puis jusqu'à ~4,3 Go en combat → pagination probable [HYP].

### 1.4 Configuration de dev vs release

L'INI installé sur le PC de référence n'est **pas** représentatif de la release :
`PerformanceLogs=true`, `EnableTilePageDiagnostics=true` (lectures gardées + flush INFO à chaque
premier dessin de page, commentaire du sample INI : « Leave false for normal play »),
`EnableMapPagePrepare/Preload=true` avec chemins absolus de dev, `DumpEngineShaders=true`,
`EnableNativeOcclusionProbe=true`, `EnablePaperdollUIProbe=true`, `CreatureSpriteP4Output`.
Défauts du code et sample INI : tous `false` (`core/config.h`). Mais `owned_ini_keys.core-steam`
(`manifests/runtime-compatibility.json`) ne force pas ces clés : une installation qui conserve un
INI existant (testeurs, mises à jour) garde ses diagnostics. Une partie de la saccade observée
par l'utilisateur peut venir de ces diagnostics [HYP].

### 1.5 Thread de rendu en régime permanent

- Présentation stable 30 FPS (cap moteur), p95 34–37 ms, aucun pic hors chargement dans les
  fenêtres mesurées [MESURÉ].
- **G11** : `allGlTextureGenerationCalls` croît de ~660/s en jeu (≈22 par frame) [MESURÉ] :
  composites « Character » = une texture dédiée par draw, marquée delete-pending
  (`creature_sprite_x2.cpp:168-171`). Coût CPU négligeable ici (0,01 ms/appel) ; création/destruction
  et upload par frame sont un point faible connu des pilotes OpenGL Intel [HYP].
- **G7** : `frame_indices_locked` (`creature_sprite_x2.cpp:1281-1420`) lit à la demande la frame
  sur disque (`ReadFile`), calcule un SHA-256 logiciel, décompresse, sous `g_mutex`, appelée par
  les chemins de composition (l.1659, 1830, 2075, 4671). Les shards de métadonnées, eux, sont
  chargés sur worker (`queue_catalog_load_locked`). Cache lazy = `std::vector` à recherche
  linéaire (`find_if`) et éviction linéaire.
- **G8** : `core/logger.cpp:28` `flush_on(info)` ; messages INFO émis depuis le rendu (premières
  compositions, remplacement d'atlas, télémétries de zone). Agrégats effets toutes les 5 s sur
  worker, même sans PerformanceLogs (`effect_animation_x4_registry.cpp:876`).
- Shaders livrés (`bg2hd/renderer/override/*.glsl`) : `fpDraw/fpSprite/fpSELECT` 600+ lignes,
  chemins SDF à 16 taps + boucle 8×8 pour les sprites V9 ; limités à la surface des créatures.
  Compilation/patch au premier usage sur pilotes Intel/AMD : coût inconnu [HYP].

### 1.6 Disque et installation

[MESURÉ] `optimization-release.json` : 20,74 Go installés (cartes 7,38 ; sprites 4,50 ; effets
3,82 ; UI 2,22 ; anim. zone 1,33 ; films 0,96 ; icônes 0,52). `override` : 12 569 fichiers.

- Lectures synchrones au démarrage : ~2,4 Gio (UI 2,16 + têtes 0,26 + index) — +0,68 Gio si le
  registre WATER_ROUTE2 redevient valide.
- Lectures aléatoires en jeu : pages carte (6 Mio), frames effets (worker), frames sprites
  (thread de rendu, G7), packs de zone (chargement).
- [HYP] le moteur indexe `override` au démarrage ; 12,5 k fichiers peuvent coûter plusieurs
  secondes à froid sur HDD. Non mesuré.

---

## 2. Goulots par ressource

| Ressource | Goulots | Confirmé |
|---|---|---|
| CPU (thread principal) | G2 gel hooks, G1 memcpy 2,1 Gio, G3 inflate, G4 FNV, G6 SHA-256, G7 SHA-256+zlib par frame sprite, G8 flush | G1–G4 mesurés/benchés ; G6–G8 code |
| CPU (workers) | lecture effets, shards sprites, B1/B2 carte (dev) | non goulot mesuré |
| RAM | G1 2,1 Gio ; budgets fixes G9 | mesuré |
| VRAM | pages 16 Mio ×128 slots natifs ; atlas UI ×16 ; effets RGBA ≤288 Mio ; sprites | code ; usage réel non mesuré |
| GPU (shaders/bande passante) | minification x4 sans mipmap des tuiles (`EnableTileMipmaps=false`), shaders créatures | [HYP] faible ; à mesurer sur iGPU |
| Disque | 2,4 Gio séquentiels au démarrage ; accès aléatoires sprites sur le rendu ; têtes effets | mesuré (NVMe) ; HDD [HYP] |
| Pilote GL | upload 16 Mio par page, churn textures créatures | [HYP] iGPU |

---

## 3. Solutions proposées et gains attendus

Contraintes respectées par toutes les propositions P0/P1 : octets décodés identiques, géométrie
native, fallback natif conservé, aucun changement d'asset accepté.

### P0 — gains majeurs, risque faible, aucun effet visuel

**P0-1 Atlas UI à la demande (G1).**
- Garder en mémoire les seules métadonnées `(source, w, h, bytes, fingerprint, chemin)`.
- Au match dans `try_replacement` : `MapViewOfFile` du `.dxt5` (ou lecture ponctuelle) et upload
  direct depuis la vue ; libérer la vue après upload (le moteur garde la texture GL).
- Option : pré-lecture sur worker des 15 `MAINMENU-*` + `BIGLOGO` pendant l'intro.
- Gain : −1,3 s chaud, −2,8 s froid NVMe, ~−4 s SATA, ~−18 s HDD [calculé] ; −2,1 Gio privés.
- Risque : un upload d'écran UI lit 4–16 Mio au moment de l'ouverture (≈5–15 ms SSD) ; mesurer.

**P0-2 Activation groupée des hooks (G2).**
- Remplacer les `enable()` d'`install_all` par `queue_enable()` + un `MH_ApplyQueued()` unique,
  puis `finish_queued_enable()` (contrat déjà documenté dans `core/hooking.h`).
- Conserver l'ordre de sûreté : hooks moteur activés en dernier, en un seul lot.
- Gain : ~−2,5 s par lancement [MESURÉ motif, HYP mécanisme].
- Vérifier : barrière < 0,5 s ; tests `iee_hook_preallocation_tests`, `iee_startup_barrier_tests`.

**P0-3 Préfiltre avant empreinte UI (G4).**
- Dans `try_replacement`, tester `(width, height, byteCount)` contre un ensemble précalculé des
  sources d'atlas **avant** `fnv1a64` ; aucune page de carte ne correspond (sources UI ≤ 1024²).
- Gain : −13 ms par page 4096² DXT5, −3,3 ms par page 2048² DXT5 (PC réf.) ; ≈ −325 ms sur
  l'entrée AR0900 (≈40 % du résiduel) ; [HYP] ×1,5–2 sur CPU portable.
- Changement de quelques lignes, aucune modification d'octet uploadé.

**P0-4 Assainir la configuration release (§1.4).**
- Ajouter à `owned_ini_keys.core-steam` : `EnableTilePageDiagnostics=false`,
  `EnableMapPagePrepare=false`, `EnableMapPagePreload=false`, `DumpEngineShaders=false`,
  `EnableNativeOcclusionProbe=false`, `EnablePaperdollUIProbe=false`,
  `EnableBamUiTextureProbe=false`, `EnableCreatureSpriteP4Probe=false`.
- Gain : supprime des coûts de diagnostic sur les installations existantes ; base saine pour
  les benchmarks. (Modification de manifeste release : sur demande explicite uniquement.)

**P0-5 Établir la référence avant toute optimisation** (§6) : sans elle, aucun gain ne pourra
être attribué.

### P1 — saccade carte, disque lent, RAM 8 Go

**P1-1 Inflate rapide bit-exact (G3).**
- Détourner le wrapper zlib `0x4000F0` uniquement pour l'adresse de retour exacte
  `Demand+0x164` (frontière déjà prouvée et outillée B0/B1) et appeler `libdeflate`
  (`libdeflate_zlib_decompress`) dans le buffer alloué par le moteur ; tout écart → zlib original.
- Gain attendu : inflate 2–3× plus rapide [HYP, ordre de grandeur publié pour libdeflate] →
  AR0900 ≈ −250 à −350 ms, AR0700N ≈ −700 ms+. Aucun changement d'octet (vérifier par CRC).
- Bonus : réduit aussi le coût du worker B2f.

**P1-2 Préparation hors frame généralisée (MAP-PERF-001).**
- Reprendre B2f (consommation à la frontière zlib) mais : préparation des pages du **viewport
  initial pendant l'écran de chargement** (`LoadArea` connaît WED/tileset), puis anneau de
  voisinage autour de la caméra ; plus de limite fixe à 4 revendications ; budget mémoire
  handoff lié à la RAM disponible.
- Gain : sortir l'essentiel du résiduel des frames de jeu ; cible : aucune frame > 50 ms après
  l'écran de chargement. Qualification déjà définie dans `docs/map-page-offframe-preparation.md`.

**P1-3 Effets : têtes asynchrones et budgets adaptatifs (G5, G9).**
- Ne plus attendre `warm()` dans la barrière (ou se limiter à la phase 0) ; trier les têtes par
  offset physique pour des lectures séquentielles.
- Budgets par défaut calculés au démarrage : RAM physique ≤ 8 Go → CPU 256–384 Mio, têtes
  64–128 Mio ; VRAM dédiée ≤ 2 Go ou iGPU → GPU 128 Mio. Les clés INI restent prioritaires.
- Gain : démarrage HDD (−10 s ou plus [HYP]) ; −400 à −500 Mio privés sur 8 Go.

**P1-4 WATER_ROUTE2 (G6).**
- Corriger d'abord le registre contre le payload alpha.16 (236 fichiers divergents) — sujet
  fonctionnel distinct, à confirmer en jeu.
- Remplacer le SHA-256 au démarrage par : vérification complète une fois à l'installation
  (WeiDU/`bg2hd-steam.ps1`) + empreinte `(taille, LastWriteTime)` contrôlée au lancement.
- Gain : évite +2–3 s de SHA-256 de 680 Mio une fois le registre réparé.

**P1-5 Sprites lazy hors rendu (G7).**
- À la première apparition d'une animation (signal déjà disponible pour les shards), pré-lire
  sur worker les frames de la séquence/direction courante ; le rendu ne fait qu'un lookup.
- Validation d'intégrité par shard (déjà SHA-256 au chargement) ou CRC32C par frame au lieu de
  SHA-256 logiciel par frame ; table de hachage pour le cache lazy.
- Gain : supprime les lectures disque synchrones en combat ; HDD [HYP] 5–15 ms par miss évité.

**P1-6 Logger non bloquant (G8).** `flush_on(warn)` + `spdlog::flush_every(1s)` (ou sink
asynchrone) ; garder un flush explicite dans les gestionnaires d'arrêt/crash. Lignes de télémétrie
périodiques effets seulement si `PerformanceLogs=true`.

### P2 — à décider après mesures sur PC modestes

| Id | Proposition | Condition de déclenchement | Effet visuel |
|---|---|---|---|
| P2-1 | Pool de textures GL réutilisées (`glTexSubImage2D`) pour composites Character (G11) | coût mesuré sur iGPU Intel/AMD | aucun |
| P2-2 | Regrouper les PVRZ de carte hors `override` (BIFF + `chitin.key` via WeiDU) | coût d'indexation `override` mesuré (ProcMon) | aucun |
| P2-3 | Pré-compilation/prechauffe des programmes GLSL au menu | stutter de première utilisation mesuré | aucun |
| P2-4 | Effets en BC7 au lieu de RGBA (VRAM et upload ÷4) | pression VRAM mesurée | quasi nul, **QA obligatoire** |
| P2-5 | Plafond du cache PVR natif (128 slots × 16 Mio) via patch moteur | VRAM saturée mesurée sur 2 Go | aucun, risque moteur élevé |
| P2-6 | Composant optionnel « PC modeste » (cartes x2 / UI x2) | si P0–P1 insuffisants | **dégradation assumée, opt-in seulement** |
| P2-7 | Mipmaps tuiles (`EnableTileMipmaps`) | aliasing/bande passante iGPU mesurés | change le filtrage ; +33 % VRAM ; QA |

Écartés : DXT5→DXT1 (alpha utilisé, §1.2) ; LZMA pour les PVRZ installés (le moteur ne lit que
zlib ; `map-pvrz-lzma-20261122-v1` reste un format de transport installateur) ; stockage PVRZ
non compressé (×2,5 disque, pire sur HDD).

---

## 4. Plan priorisé

| Ordre | Id | Effort | Gain principal | Dépend de | Validation minimale |
|---|---|---|---|---|---|
| 1 | P0-5 référence | 0,5 j | attribution des gains | — | §6 S1–S4, M1–M3 sur PC réf. + 1 PC modeste |
| 2 | P0-3 préfiltre FNV | < 0,5 j | −13 ms/page 4096² | — | M1 AR0900 : `residualMs` ↓, octets uploadés identiques |
| 3 | P0-2 hooks groupés | 0,5 j | −2,5 s démarrage | — | S1/S2 barrière, tests hôte |
| 4 | P0-1 atlas UI à la demande | 1–2 j | −1,3/−2,8 s, −2,1 Gio | — | S1/S2, U1, RAM privée menu |
| 5 | P0-4 INI release | < 0,5 j | coûts diag. supprimés | demande explicite (manifeste) | INI après install/mise à jour |
| 6 | P1-1 libdeflate | 1–2 j | inflate ÷2–3 | frontière B0 | M1–M3, CRC identiques, fallback |
| 7 | P1-3 effets async + budgets | 1–2 j | HDD, RAM 8 Go | — | S1 HDD, C1, RAM |
| 8 | P1-6 logger | < 0,5 j | micro-saccades | — | M1/C1 frames > 50 ms |
| 9 | P1-5 sprites lazy | 2–3 j | combat HDD | — | C1 HDD |
| 10 | P1-2 préparation hors frame | 3–5 j | saccade carte | P1-1 | campagne MAP-PERF-001 A/B |
| 11 | P1-4 WATER_ROUTE2 | 1 j + QA eau | démarrage + correctif | décision eau | QA eau en jeu |
| 12 | P2-* | selon mesures | — | §6 sur PC modestes | — |

Un changement = un renderer candidat neuf (`tools/install_renderer_candidate.py`), jeu et
InfinityLoader fermés, mesure A/B, puis décision. Aucune intégration release déduite.

---

## 5. Risques sur PC modestes

| Profil | Risque principal | Cause | Mitigation |
|---|---|---|---|
| 8 Go RAM | pagination dès le menu, saccades longues | 3,3 Go privés au menu (G1, G9) | P0-1, P1-3 |
| HDD 5 400–7 200 tr/min | démarrage +20 à +45 s ; saccades combat | 2,4 Gio séquentiels + ~2 800 lectures aléatoires (G1, G5) ; lectures sprites sur rendu (G7) | P0-1, P1-3, P1-5, P1-2 |
| CPU 4 cœurs basse fréquence | saccade carte ×1,5–2 | inflate + FNV mono-thread (G3, G4) | P0-3, P1-1, P1-2 |
| iGPU (Intel UHD/Iris Xe, Vega) | VRAM partagée prise sur la RAM ; upload 16 Mio coûteux ; churn de textures | pages 16 Mio, atlas UI ×16, effets RGBA, G11 | P1-3 budgets GPU, P2-1, P2-4/P2-5 si mesuré |
| GPU 2 Go dédiés | éviction/pagination pilote en zones 4096² | jusqu'à 416 Mio par tileset + cache natif 128 pages | mesurer ; P2-5/P2-6 |
| Antivirus temps réel | coût par ouverture de fichier ×N | 12,5 k fichiers override, flush logs | P1-6, P2-2 |

---

## 6. Méthode de benchmark avant/après

### 6.1 Outils

| Besoin | Outil / commande |
|---|---|
| Temps de frame | PresentMon : `PresentMon.exe --process_name BaldurReal.exe --output_file pm.csv --timed 120` |
| RAM, I/O, fautes dures | `typeperf "\Process(BaldurReal)\Private Bytes" "\Process(BaldurReal)\Working Set" "\Process(BaldurReal)\IO Read Bytes/sec" "\Memory\Pages Input/sec" -si 1 -o perf.csv` |
| VRAM (dédiée/partagée) | `typeperf "\GPU Process Memory(*)\Dedicated Usage" "\GPU Process Memory(*)\Shared Usage" -si 1 -o gpu.csv` |
| Cache disque froid | redémarrage, ou Sysinternals `RAMMap64.exe -Et` (vide la liste standby) |
| Profil CPU/disque fin | `wpr -start CPU -start DiskIO -start GPU` … `wpr -stop trace.etl` (WPA) |
| Télémétrie interne | `PerformanceLogs=true` seul (tous autres diagnostics `false`) : barrière, `Map load telemetry`, `PVR demand phase telemetry`, `Frame presentation perf`, `process resource telemetry` |
| Indexation override | Process Monitor filtré `BaldurReal.exe` + `Path contains override` |

`PerformanceLogs=true` installe lui-même le hook de télémétrie `Demand` : comparer A/B toujours
avec la même valeur ; refaire une passe finale sans télémétrie (PresentMon seul).

### 6.2 Scénarios

| Id | Scénario | Mesures |
|---|---|---|
| S1 | Lancement à froid → menu principal | lancement→menu (chrono + horodatage barrière), I/O lues, privé au menu |
| S2 | Lancement à chaud (2e lancement) | idem |
| M1 | Charger une sauvegarde AR0900 (4096² DXT5), immobile 20 s | frames > 50/100 ms, max, `demandMs`, `residualMs` |
| M2 | AR0700N et AR1000 (beaucoup de pages) + scroll fixe 30 s | idem + VRAM |
| M3 | Dézoom maximal (wide view) à l'arrivée | burst telemetry, max frame |
| M4 | Retour dans la zone (cache chaud) | doit être sans pic |
| C1 | Combat scripté AR0602 avec sorts (effets streaming) | frames > 50 ms, `cpuMisses`, `firstSubmitMisses`, RAM |
| U1 | Ouvrir inventaire, grimoire, carte, journal | max frame à l'ouverture (P0-1) |
| L1 | Session 30 min (5 zones) | dérive privé/VRAM, fautes dures |
| V0 | Mêmes scénarios en **vanilla** (patch désinstallé ou renderer désactivé) | référence absolue |

Sauvegardes de test fixes (une par zone), même résolution, même zoom, même `Baldur.lua`.
Rappel QA : téléportation `C:MoveToArea("AR0900")` pour atteindre une zone sans sauvegarde.

### 6.3 Configurations

| Profil | Matériel | Émulation possible sur PC réf. |
|---|---|---|
| REF | PC de dev (NVMe, GPU dédié haut de gamme) | — |
| LOW-A | iGPU Intel Iris Xe/UHD ou AMD Vega, 8 Go, SSD SATA | portable réel recommandé (iGPU non émulable) |
| LOW-B | GPU 2 Go (GTX 1050/RX 560), 8 Go, HDD 7 200 tr/min | copie du jeu sur HDD/USB-HDD ; RAM limitée par `msconfig` → Mémoire maximale (machine de test uniquement) |
| LOW-C | CPU 4 cœurs | `start /affinity 0xF BaldurReal…` (lancement via InfinityLoader à adapter) |

### 6.4 Protocole et critères

1. 5 répétitions par scénario, ordre ABBA entre candidats ; médiane + pire valeur.
2. Froid = après redémarrage ou `RAMMap -Et` ; chaud = 2e passage immédiat.
3. Même binaire `BaldurReal.exe`, même EEex, même INI hors clé testée ; noter SHA-256 de la DLL.
4. Un seul changement par candidat ; reçus d'installation/restauration conservés.
5. Corrélation obligatoire : un gain n'est retenu que si la télémétrie interne et PresentMon
   vont dans le même sens.

Cibles proposées (à valider) :

| Mesure | REF actuel | Cible REF | Cible LOW |
|---|---:|---:|---:|
| Barrière init DLL (chaud) | 4,3 s | < 0,6 s | < 1,5 s |
| Barrière init DLL (froid) | 7,4 s | < 1,5 s | < 5 s (HDD) |
| Privé renderer au menu | ~3,3 Go | < 1,2 Go | < 1,2 Go |
| Frames > 100 ms après écran de chargement (M1) | non isolé | 0 | ≤ 1 |
| Frames > 50 ms (M1, 20 s) | non isolé | ≤ 2 | ≤ 5 |
| `residualMs` AR0900 | 809 ms | < 300 ms | < 600 ms |
| p99 frame C1 | non mesuré | < 40 ms | < 50 ms |

### 6.5 Extraction des journaux

```powershell
$log = "$env:BG2EE_GAME_ROOT\InfinityEngine-Enhancer.log"
Select-String $log -Pattern 'initializing\.\.\.|startup barrier released'
Select-String $log -Pattern 'Map load telemetry|PVR demand phase telemetry \(area total\)'
Select-String $log -Pattern 'Frame presentation perf' | Where-Object { $_ -match 'max=(\d+)' -and [double]$Matches[1] -gt 50 }
Select-String $log -Pattern 'process resource telemetry'
```

Un script d'extraction CSV (barrière, demandes par zone, pics de frame, mémoire) serait utile
avant P0-5 ; non créé dans cet audit.

---

## 7. Confirmé / hypothèse / non couvert

Confirmé (mesure ou code + bench) : G1, G2 (motif temporel), G3, G4, G6 (code + divergence de
tailles), G9 (mémoire privée), recensement des formats de pages, rejet DXT1.

Hypothèses à mesurer : mécanisme exact du coût de G2, impact HDD de G5/G7, G8, VRAM réelle
(G10), coût iGPU de G11, indexation `override` (G12), compilation de shaders, comportement
8 Go.

Non couvert : aucun test sur matériel modeste ; aucun profil GPU (WPA/Nsight) ; coût propre
d'EEex et d'InfinityLoader ; vidéos (VP8 3,5 Mbit/s, décodage moteur) ; projectiles ; vérification
en jeu de la régression WATER_ROUTE2.

## 8. Fichiers clés

- `engine/InfinityEngine-Enhancer/source-patchee/src/iee/dll_main.cpp` — séquence d'init.
- `…/src/iee/hooks.cpp:5872` — `install_all` ; `…/core/hooking.h` — `enable`/`queue_enable`.
- `…/src/iee/biglogo_ui_upscale.cpp` — atlas UI (`prepare`, `try_replacement`, `fnv1a64`).
- `…/src/iee/shader_probe.cpp:2247` — `detour_glCompressedTexImage2D`.
- `…/src/iee/water_route2_registry.cpp` — validation SHA-256 au démarrage.
- `…/src/iee/effect_animation_x4_registry.cpp:926` — warm des têtes ; `core/effect_frame_cache.cpp:246`.
- `…/src/iee/creature_sprite_x2.cpp:1281` — lecture lazy synchrone ; `:168` composites Character.
- `…/src/iee/core/logger.cpp:28` — `flush_on(info)`.
- `…/docs/map-page-offframe-preparation.md`, `…/docs/validation/map-page-offframe-phase3b*.md` — MAP-PERF-001.
- `releases/BG2-HD-Upscale/manifests/runtime-compatibility.json` — clés INI imposées.
- `releases/BG2-HD-Upscale/manifests/optimization-release.json` — tailles installées.
