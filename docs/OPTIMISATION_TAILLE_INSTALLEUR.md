# Optimisation de la taille de l'installeur

> **Règle documentaire : écrire pour des agents IA. Densité d'information, chemins/commandes vérifiables, pas de prose longue.**

- Ouvert : 2026-11-22 (projet de production terminé). Document **vivant** : compléter la section « Journal des tests » à chaque mesure.
- Phase 1 = sans perte (octets ou rendu identiques). Phase 2 = pertes légères (non commencée).
- Base : release `0.1.0-alpha.14`, `releases/BG2-HD-Upscale/manifests/content.json` (24 903 entrées, 36,14 Gio) et ZIP `dist-local/alpha14-complete-20261122-v2/BG2HD-0.1.0-alpha.14-windows-local-alpha-deflate.zip` (24,86 Gio).
- Statut des chiffres : **mesuré** = échantillon réel ; **estimé** = extrapolation ; **non testé**.
- Unités : Go = 2^30 octets.

## 1. Fichiers de référence

| Rôle | Chemin |
|---|---|
| Contrat / étapes release | `releases/BG2-HD-Upscale/docs/INSTALLER_AND_UPSCALE_WORKFLOW.md`, `docs/MANIFESTS.md` |
| Builder alpha.14 (part du ZIP alpha.13) | `releases/BG2-HD-Upscale/tools/build_complete_candidate.py` |
| Staging / package | `tools/Stage-BG2HDPayload.ps1`, `tools/Build-BG2HD-LocalReproducible.ps1` |
| Expansion du transport côté installeur | `releases/BG2-HD-Upscale/bootstrap/Expand-BG2HDPayload.cpp` (zlib, plafond 128 Mio/asset) |
| Table des copies de pages partagées | `manifests/payload-layout.json` (`map_copy_sources`) |
| Effets : tuiles partagées | `effects/research/rgba-tile-sharing-20261121-v1/README.md` (`IEETSHR1`, lecteur moteur `src/iee/core/effect_shared_tile_index.h`) |
| Animations de zones : pack tuilé | `pipeline/recipes/area-animation-tiles-20261121-v1/` |
| Sprites : registre IEECSXN (V6) | `pipeline/scripts/palette_registry.py` ; transport compact `pipeline/recipes/sprite-compact-representatives-20261121-v1/build.py` |
| Scripts de mesure de ce rapport | `docs/measurements/installer-size-20261122-v1/` |

## 2. Base chiffrée (mesurée)

Installé = octets de `content.json` ; ZIP = membres du ZIP alpha.14.

| Domaine | Fichiers | Installé | ZIP | Format actuel |
|---|---:|---:|---:|---|
| Effets | `EffectSharedTiles-X4.bin` (9,23) + `.dictionary.rgba` (1,82) + index | 11,35 | 5,9 | RGBA brut en tuiles ; ZIP deflate 51–53 % |
| Maps | 8 001 PVRZ (+ WED/TIS/MOS) | 8,68 | 8,0 | PVRZ = zlib de DXT1 (fmt 7) / DXT5 (fmt 11) ; ZIP 99,6 % |
| Sprites | 14 331 `.registry` | 6,62 | 4,86 | IEECSXN : en-tête 568 o/frame, plans I/F en XPRESS-Huffman ; transport `.compact` 5,45 Go brut |
| Animations de zones | `AreaAnimations-X4.zip` (stocké) | 4,88 | 2,39 | 7 622 frames RGBA brutes, ZIP interne non compressé |
| UI | 159 `.dxt5` + 73 PVRZ | 2,13 | 1,18 | DXT5 brut x4 (≈ 16 Mio/fichier) ; ZIP 55 % |
| Films | 37 `.wbm` | 2,00 | 2,00 | VP8 1080p30, Vorbis ; stockés |
| Icônes | 2 `.registry` | 0,49 | 0,49 | stockés |

Autres constats :

- Doublons par SHA-256 dans `content.json` : 746 maps = 637 Mio, 318 effets = 57 Mio. Le transport les dédoublonne déjà ; l'installé non (copies WeiDU depuis `map-shared-pages`).
- Le disque du jeu (`G:`) est NTFS.
- Hors patch : le dossier de dev contient `iee-assets/effects-before-*` (≈ 78 Go) ; `iee-assets/creature-sprites` y pèse 13,93 Go contre 6,62 Go dans la release (à expliquer avant tout calcul de taille installée).

## 3. Mesures par domaine

Scripts dans `docs/measurements/installer-size-20261122-v1/`. Échantillons : voir colonne « Base ».

| Domaine | Mesure | Résultat | Base |
|---|---|---|---|
| Effets `.bin` | ratio taille compressée / brute sur 48 Mio à 3 offsets | zlib6 35 / 66 / 49 % ; LZMA3 27 / 51 / 36 % ; avec delta ou plans séparés : variable, ±10 pts | `effects_bin_codecs.py` |
| Animations | 30 frames RGBA | zlib6 48 % ; LZMA3 38 % ; WebP lossless 30 % (sur 24 % des octets échantillonnés) | `anim_frames_codecs.py` |
| Animations | pixels alpha=0 | 23,8 % des pixels ; 98 % d'entre eux portent un RGB non nul | idem |
| Sprites | registre 277 Ko, 135 frames | en-têtes 77 Ko ; I XPRESS 101 Ko ; F XPRESS 99 Ko ; LZMA entier : en-têtes 9 Ko, I 41 Ko, F 44 Ko (−66 % au total) ; zlib9 par frame : I 61 Ko, F 60 Ko | `sprites_and_pvrz_codecs.py` |
| Sprites | registre 1,07 Mo, 846 frames | en-têtes 481 Ko ; I XPRESS 322 Ko ; F 258 Ko ; LZMA entier : en-têtes 26 Ko, I 173 Ko, F 158 Ko (−67 %) ; zlib9 par frame : I 235 Ko, F 198 Ko | idem |
| Sprites | uniformité des blocs 2x2 du plan I | 95 % (registre 277 Ko), 73 % (registre 1,07 Mo) ; échantillon limité aux 400 premières frames | `sprites_registry_planes.py` |
| Maps PVRZ | 25 pages tirées au hasard | zlib9 = octets identiques à l'original (déjà niveau 9) ; LZMA6 −23 % | `sprites_and_pvrz_codecs.py` |
| Maps PVRZ | 4 zones, tous les pages d'une zone | LZMA par page −16 à −27 % ; LZMA joint (dico 256 Mio) gagne seulement 1 à 14 % de plus ; blocs DXT uniques 18–59 % (surtout blocs plats) | `pvrz_cross_page.py` |
| Films | flux vidéo INTRO15F par langue | MD5 vidéo et audio distincts dans les 4 langues : pas de dédup | commande `ffmpeg -map 0:v -c copy -f md5` |
| ZIP | compression par groupe | voir tableau §2 | `zip_members_by_group.py` |

## 4. Pistes sans perte

Gains = **estimés** à partir de §3 sauf mention.

| # | Piste | Cible | Gain installé | Gain installeur | Moteur | Risque / vérification |
|---|---|---|---|---|---|---|
| A1 | Compression NTFS (WOF : LZX ou XPRESS16K) par l'assistant Core | effets, animations, UI, icônes (≈ 18 Go bruts) | ≈ −9 à −10 Go | 0 | non | coût CPU/latence du streaming du `.bin` de 9,4 Go (mmap) ; NTFS seulement ; à mesurer en jeu |
| A2 | Liens physiques NTFS des fichiers identiques | 746 PVRZ + effets | ≈ −0,64 Go | 0 | non | WeiDU ne les crée pas ; désinstallation et réparation Steam à tester |
| B1 | Registre sprites V10 : en-têtes compactés, plans I/F en zlib9/zstd par frame | sprites | 6,6 → ≈ 2,5 Go | 4,9 → ≈ 2,5 Go | lecteur DLL | décodage déjà à la demande ; requalification QA en jeu ; compat avec sprites V6/V7/V9 |
| B2 | Codec RGBA sans perte par tuile/frame (type WebP-lossless ou LZMA + filtre) | effets + animations | 16,0 → ≈ 6 Go | 8,3 → ≈ 6 Go | lecteur DLL | point d'insertion : reconstruction directe dans le tampon RGBA du cache d'effets ; coût de décodage au streaming ; delta temporel entre frames non testé |
| B3 | Idem B2 pour DXT5 de l'UI | UI | 2,1 → ≈ 1,0 Go | 1,2 → ≈ 1,0 Go | lecteur DLL | gain LZMA sur DXT5 non mesuré (estimé ≈ 45 %) |
| B4 | PVRZ en LZMA par page + chargeur dans le DLL | maps | 8,0 → ≈ 6,2 Go (−22 %) | idem | hook du chargeur PVRZ | **risque élevé** : chargeur natif du moteur ; en dernier |
| B5 | Recompresseur deflate (zopfli) des PVRZ | maps | ≈ −3 à −5 % (non testé) | idem | non | octets différents mais lisibles par le moteur ; à mesurer |
| C1 | Transport ZIP → LZMA2/zstd | tout | 0 | 24,9 → ≈ 22 Go | helper d'expansion | obsolète si B1–B3 appliquées |

## 5. Projections

| Scénario | Installé | Installeur |
|---|---|---|
| Actuel (alpha.14) | 36,1 Go | 24,9 Go |
| A1 + A2 | ≈ 26 Go (−27 %) | 24,9 Go |
| B1–B3 + A2 | ≈ 20 Go (−44 %) | ≈ 20 Go (−19 %) |
| B1–B4 + A2 | ≈ 18 Go (−49 %) | ≈ 18 Go (−26 %) |

Détail B1–B3 + A2, installé (Go) : effets 4,5 ; maps 8,0 ; sprites 2,5 ; animations 1,7 ; UI 1,0 ; films 2,0 ; icônes 0,5.

Installeur ≈ installé après B1–B3, car le transport tire déjà ≈ 50 % des RGBA bruts. Maps et films ne baissent pas sans B4 ou phase 2.

## 6. Pièges

- RGB sous alpha=0 : non nul sur 98 % des pixels transparents. Ne pas le mettre à zéro en phase 1 (flag ARE Blended, débordement du filtrage bilinéaire). Candidat phase 2, à décider par ressource.
- Les films localisés ont des flux vidéo distincts : aucun gain par mutualisation.
- Tout changement de format (B1–B4) change les octets runtime : l'acquis QA par octets ne tient plus, requalification en jeu nécessaire ; garder la lecture des anciens formats.
- Fermer le jeu et InfinityLoader avant de remplacer des fichiers installés (AGENTS.md).

## 7. Phase 2 (pertes légères) — étude du 2026-11-22

Principe : réduire seulement ce qui est volumineux ET tolérant. Les gains sont **par ressource** (mesure de tolérance), pas par famille. Mesures = échantillons ; résultats bruts dans `docs/measurements/installer-size-20261122-v1/` (`res_tol_fx.json`, `res_tol_anim.json`, `survey_bc.json`).

### 7.1 Effets et animations : résolution stockée x2/x3 au lieu de x4

Méthode (`res_tolerance_fx.py`, `res_tolerance_anim.py`) : frame x4 → réduction BOX à x2 ou x3 → agrandissement bilinéaire → SSIM/PSNR sur RGBA prémultiplié ; 2 à 3 frames par ressource, pire valeur retenue. Poids = octets denses (avant rognage/tuiles/dédup), appliqués tels quels à l'installé (**estimation**).

| Seuil SSIM | Effets (733 ress., 34,8 Go denses) x2 | Effets x3 | Animations (212 ress., 4,12 Go) x2 | Animations x3 |
|---|---:|---:|---:|---:|
| ≥ 0,995 | 50 % | 82 % | 6 % | 12 % |
| ≥ 0,99 | 78 % | 91 % | 13 % | 29 % |
| ≥ 0,98 | 89 % | 96 % | 27 % | 58 % |

- **Correctif (2026-11-22)** : la colonne « Animations » de ce tableau est biaisée (212 ressources, frames non rognées seulement, 4 295 frames sur 7 622 ignorées). Chiffres corrigés sur toutes les frames : voir §10.
- Effets : 57 % des octets sont dans 60 ressources. Les plus lourdes tolèrent x2 à ≥ 0,994 : `BDWOFOGA`/`X58WFOG` (1,2 Go denses chacune, 1342 frames, brouillard), `SPGENHLA`/`X33N13` (0,85), `BDFORCEW` (0,79), `SPHORPUF`/`X33N22` (0,62), `SPRDRABU`/`Y31N058`/`Y31P059` (0,57), `SPCMWOUI`, `BDETHREA`. Mauvais candidats (< 0,98 en x2) : `SPSUMGTE`, `SPDIMNDR`, `SPBDRAE2`, `AMDEMGT`/`SP_DEMGT` (0,93), `XMWN04`.
- Animations : peu tolérantes (détail eau/feu). Hors x2 : `AM0205A/B` (0,90), `AM0516LB` (0,95), `AM0300A` (0,94). Candidats x3 : `AM3000A`, `AM3017A–D`, `AM2000A/B`.
- Gain installé estimé (avant codec lossless B2) : effets 11,1 → ≈ 5,4 Go (seuil 0,995 : x2 si possible, sinon x3) ou ≈ 4,0 Go (0,99) ; animations 4,9 → ≈ 4,1 Go (0,99) ou ≈ 3,2 Go (0,98).
- **Contrainte moteur** : l'échantillonneur des textures d'effets est `NEAREST` (`effect_animation_x4_registry.cpp`, L325–328). Une frame x2 doit être ré-agrandie à x4 au chargement (CPU, dans le tampon RGBA du cache, GPU inchangé) ou passer en `LINEAR` ; l'agrandissement CPU garde le rendu actuel. Contrat registre / géométrie par ressource à étendre (échelle par ressource) : non vérifié.
- Cumul avec B2 (codec sans perte) à mesurer : le contenu lissé se compresse mieux, estimation effets ≈ 2–2,5 Go au total.
- Le RGB sous alpha=0 (24 % des pixels) reste à traiter : neutraliser hors Blended gagne en entropie, mais le débordement du filtrage doit être vérifié ressource par ressource.

#### Test eau hors jeu (2026-11-22) : AR3000 (Tour de Garde) et AR0700 (Promenade de Waukyne)

Simulation x2/x3 → x4 (BOX puis bilinéaire, prémultiplié) sur une frame d'animation d'eau ; planches `docs/measurements/installer-size-20261122-v1/water-test/` (original | x3 | x2 | différence ×8), script `water_panels.py`. Aucun fichier du jeu modifié.

| Zone | Ressource | Frames | SSIM x2 / x3 | Constat visuel |
|---|---|---:|---|---|
| AR3000 | `AM3000A` (lac, 992×884) | 48 | 0,992 / 0,996 | x2 et x3 indiscernables de l'original ; différence ×8 quasi noire. **Confirmé en jeu (x2 simulé) : identique.** |
| AR3000 | `AM3000H` (456×476) | 30 | 0,946 / 0,973 | à regarder ; x3 prudent |
| AR3000 | poissons `FISH*` | 36–43 | 0,86–0,99 | petits sprites : gain négligeable, garder x4 |
| AR0700 | `AM0700A–D` (cascade/jets, ≈ 700×650) | 14 | 0,90–0,93 / 0,95–0,96 | x2 **détruit** les filets fins (flou net) ; x3 flou léger. **Garder x4.** |

- Cause : l'eau lisse et basse fréquence (lac) supporte la réduction ; les jets fins à fort contraste (cascade) non. La décision est par ressource, pas par « eau ».
- AR3000 `AM3000A` pèse 161 Mo denses : gain x2 ≈ −120 Mo sur cette seule ressource (avant codec lossless).
- Non couvert : eau des maps (overlays WTLAKA–D partagés avec AR6300, contours alpha DXT5 des PVRZ), rendu animé en mouvement, jour/nuit/pluie. Les contours alpha restent exclus de toute réduction tant que non testés.
- Suite proposée : installer en jeu la variante `AM3000A` « x2 simulé » (frames x4 produites par réduction/agrandissement, sans changement moteur) pour validation visuelle sur AR3000 ; garder AR0700 inchangé comme témoin négatif.

### 7.2 Films : débit VP8 plus bas

Masters 1080p30 H.264 ; actuel VP8 2 passes 8 Mbit/s (37 fichiers, 2,0 Go). Test : 15 s de OUTRO (master → VP8 `-b:v`, `-cpu-used 3`), PSNR vs master (`movie_test.sh`) :

| Encodage | Taille | PSNR moyen |
|---|---:|---:|
| VP8 8 Mbit/s | 14,0 Mo | 42,2 dB |
| VP8 5 Mbit/s | 8,8 Mo (−37 %) | 40,5 dB |
| VP8 3,5 Mbit/s | 6,2 Mo (−56 %) | 39,3 dB |
| VP8 2,5 Mbit/s | 4,5 Mo (−68 %) | 38,3 dB |
| VP9 CRF 38 | 6,8 Mo (−52 %) | 41,8 dB |

- Projection films 2,0 Go : 5 Mbit/s → ≈ 1,3 Go ; 3,5 Mbit/s → ≈ 0,9 Go ; VP9 → ≈ 1,0 Go.
- **VP9 écarté pour BG2EE 2.7.3.0 (2026-11-23)**. Extrait `OUTRO` VP9 CRF 38 (0:40–0:55) accepté visuellement hors jeu, SHA vérifié après copie et décodage FFmpeg complet. `C:PlayMovie("V9OUTRO")` bloque `BaldurReal.exe` (Windows `AppHangB1`, 01:13:26). Alias retiré. Lot hors jeu `video/.work/vp9-crf38-20261123-v1/` : 37 fichiers, 635 101 528 o. Garder VP8 pour la lecture native.
- **VP8 3,5 Mbit/s, 2 passes (2026-11-23)**. `OUTRO` et `INTRO` validées en jeu via `V8OUTRO` et `V8INTRO`. Lot complet installé en dev : 37 WBM, 956 431 810 o contre 2 149 334 182 o dans l’alpha.15. Nombre d’images, audio Vorbis et PTS audio identiques à l’alpha.15, 37 SHA-256 actifs vérifiés. Recette `pipeline/recipes/video-vp8-35mbit-20261123-v1/`. Reçu `config://bg2ee_game_root/iee-qa-backups/vp8-35mbit-all-20261123-v1/receipt.json`. Retour `python -B pipeline/recipes/video-vp8-35mbit-20261123-v1/install.py restore`.
- **Sous-titres des WBM HD (2026-11-23)**. 37 destinations auditées, 15 avec entrées dans `movies` (`BGEE.LUA`). Trois films passés de la grille de sous-titres 15 à 30 i/s : `END15FPS` (5 lignes, 4 fichiers), `INTRO15F` (12 lignes, 4 fichiers) et `MELISSAN` (4 lignes, 3 fichiers). `M_E15SUB.lua`, `M_I15SUB.lua` et `M_MELSUB.lua` installés sous `override/`, alignement vanilla bas-droite. Les deux premiers recalages sont validés en jeu, `MELISSAN` vérifié côté données. `INTRO` reste sur la grille commune 29,97 i/s des sous-titres, `BLACKPIT` passe de 29,97 à 30 i/s (écart théorique ≤15 ms sur ses repères). Les 22 autres destinations de ce lot n’ont pas de ligne dans cette table. Les trois scripts accompagnent les WBM HD concernés. Les retirer si retour aux WBM vanilla à 15 i/s pour ces films.
- Mesure INTRO invalide (PSNR ≈ 29 dB même pour x264 CRF 12 : appariement de frames de la référence, non résolu). Vérifier avec SSIM/VMAF sur plusieurs plans, y compris le grain et les dégradés, avant de choisir un débit global. Un débit par film (ex. `rest*` déjà à 5 Mbit/s) est possible.
- Jugement visuel final à l'écran, pas seulement PSNR.

### 7.3 Maps (PVRZ) : peu de marge

- Inventaire (pages uniques) : DXT1 5 169 pages (4,79 Go compressés, 47 % du brut) ; DXT5 2 257 pages (3,24 Go, 31 %) + 4096² et 2112² ; aucune page DXT5 entièrement opaque (médiane 81 % de blocs opaques) : conversion DXT1 directe impossible. Les maps x4 opaques sont déjà en DXT1 (`build_upscaled_area.py`).
- Prototype RDO naïf (remplacement d'un bloc par son voisin si MSE ≤ T, `rdo_lite.py`, 9 pages) : T=4 → −0,3 à −9 % (typique −5 %) à ≥ 53 dB ; T=8 → −1 à −13 % à ≥ 48 dB ; T=16 → −1 à −22 % à ≥ 42 dB. Borne basse : un vrai RDO piloté par l'image source (type bc7enc_rdo) fait mieux, non testé.
- Balayage RDO-lite sur 6 pages d'AR3000 (`rdo_sweep.py`, erreur mesurée vs bloc d'origine ; taille zlib / PSNR moyen) : 4 candidats voisins : T=16 90,8 % / 45,8 dB ; T=32 86,5 % / 41,6 ; T=64 80,9 % / 38,1 ; T=128 76,0 % / 34,6. 10 candidats voisins : T=16 86,5 % / 44,6 ; **T=32 79,9 % / 40,4** ; T=64 71,1 % / 36,8 ; T=128 62,3 % / 33,4 ; T=256 57,3 % / 30,3. Le test installé (T=16, 4 candidats) est le moins agressif. Candidat suivant : T=32 avec 10 candidats (≈ −20 %). PSNR non comparable au flou du x2→x4 (erreur par blocs recopiés, pas lissage), à juger en jeu.
- Projection maps : −5 à −10 % (0,4–0,8 Go) en qualité invisible. Pas de piste de réduction de résolution (x4 est le produit).
- BC7 non applicable : le moteur lit des PVRZ DXT1/DXT5.

### 7.4 UI

- 159 `.dxt5` (2,1 Go) : 82 % de blocs opaques mais seulement 0,19 Go de fichiers 100 % opaques → DXT1 limité. Plusieurs fichiers 16 Mio (4096²) semblent contenir du bourrage ; à vérifier (crop sans perte si le contrat le permet).
- Réduction avec perte : RDO comme 7.3 ; gain faible, risque visuel direct (texte/HUD). Faible priorité.

### 7.5 Sprites

- Aucune réduction avec perte proposée : palettes Q3m, silhouettes et plans I/F validés sur de longs travaux ; le gain sans perte (B1) est de −60 %. Toute perte exige une comparaison visuelle par famille.

### 7.6 Récapitulatif phase 2 (estimé, en plus de la phase 1)

| Domaine | Installé après B1–B3 | Après phase 2 | Condition |
|---|---:|---:|---|
| Effets | ≈ 4,5 | ≈ 2–2,5 | x2/x3 par ressource (SSIM ≥ 0,99), agrandissement au chargement |
| Animations | ≈ 1,7 | ≈ 1,3–1,5 | x3 sur ≈ 30–60 % des octets (SSIM ≥ 0,98–0,99) |
| Films | 2,0 | ≈ 0,9–1,3 | VP8 3,5–5 Mbit/s après validation visuelle |
| Maps | ≈ 8,0 | ≈ 7,3–7,6 | RDO piloté par la source |
| UI | ≈ 1,0 | ≈ 0,9 | marginal |
| Sprites | ≈ 2,5 | ≈ 2,5 | — |
| Total | ≈ 20 | ≈ 15–16 | |

## 8. À tester (file de travail)

| ID | Test | Statut |
|---|---|---|
| T1 | WOF LZX / XPRESS16K sur une copie des fichiers effets+animations : taille réelle, temps de chargement de zone, fluidité en jeu | non fait |
| T2 | Ratios réels de B2 : codec choisi (WebP-lossless, LZMA+filtre, zstd) sur tuiles `.bin` et `.dictionary.rgba` complets, vitesse de décodage par tuile | non fait |
| T3 | Delta temporel entre frames consécutives d'une animation | non fait |
| T4 | B1 complet : registre V10 sur 3 registres de familles différentes, aller-retour octet-exact vers les plans I/F | non fait |
| T5 | Gain LZMA/zstd sur DXT5 UI (16 Mio/fichier) | non fait |
| T6 | zopfli sur un échantillon de PVRZ | non fait |
| T7 | Liens physiques : désinstallation WeiDU, mise à jour Steam, copie vers autre volume | non fait |
| T8 | Expliquer l'écart `creature-sprites` 13,93 Go (jeu de dev) vs 6,62 Go (release) | non fait |
| T9 | Icônes `ItemDescriptions-X4.registry` (0,49 Go) : contenu déjà compressé ou non ? | non fait |
| T10 | Effets : SSIM sur toutes les frames (pas 2) des 60 plus lourdes ressources ; test visuel en jeu d'une ressource x2 (`BDWOFOGA`) avec agrandissement CPU | non fait |
| T11 | Effets : alias (mêmes frames sous plusieurs noms) : pondération réelle par octets installés au lieu des octets denses | non fait |
| T12 | Films : SSIM/VMAF sur 5 plans par film (grain, dégradés), 3,5 / 5 Mbit/s ; corriger la référence INTRO | non fait |
| T13 | Lecteur BG2EE : lit-il VP9 dans un `.wbm` ? | non fait |
| T14 | Maps : vrai RDO (bc7enc_rdo ou équivalent) sur 10 pages DXT1/DXT5, PSNR/SSIM + rendu en jeu | non fait |
| T15 | UI : bourrage des `.dxt5` 4096² (crop) | non fait |
| T16 | Coût CPU en jeu des méthodes qui décodent à l'exécution (voir ci-dessous) | non fait |

### T16 — Coût CPU runtime

Méthodes concernées : codecs sans perte B1–B3 (décodage par frame/tuile), WOF A1 (décompression noyau à la lecture), agrandissement CPU x2/x3 → x4 (§7.1). Sans coût CPU : films à débit réduit, RDO des maps, liens physiques A2, sampler `LINEAR` (change le rendu).

Estimations non mesurées : zstd/zlib ≈ 0,5–1 Go/s par cœur (≈ 4–8 ms par frame x4 de 4 Mo) ; LZMA ≈ 100–200 Mo/s (≈ 20–40 ms par frame, trop lent sur le fil de rendu) ; agrandissement bilinéaire x2→x4 d'une frame 600×400 ≈ 1 ms.

Mesures à faire :
1. Microbenchmark hors jeu : débit de décodage par codec candidat (zstd niveaux 3/10/19, zlib 9, WebP lossless, LZMA) sur 50 frames réelles d'effets et d'animations, 1 fil ; temps d'agrandissement x2→x4 et x3→x4 (BOX/bilinéaire/Lanczos).
2. Cas pire : `BDWOFOGA` / `X58WFOG` (1 342 frames), `SPGENHLA` (192 frames de 752×1552), une zone d'animations dense (ex. AR3017). Mesurer dans le moteur : temps de remplissage du cache par frame, p50/p95/p99, et durée des trames de rendu (saccades > 16,7 ms / 33 ms).
3. Comparer 3 configurations sur le même parcours : actuelle (RGBA brut), codec sur le fil de rendu, codec sur fil de fond avec préchargement. Critère d'acceptation : aucune régression visible du p99 des trames par rapport à l'actuelle.
4. WOF (A1) : même parcours sur copie compressée LZX puis XPRESS16K ; relever CPU noyau et lectures disque (Process Monitor ou compteurs Windows).
5. Consigner la configuration retenue dans le journal ; ne retenir LZMA que sur un chemin hors temps réel.

Références : risques du fil de rendu (mutex, upload GL, journalisation synchrone) dans `docs/EFFETS_STREAMING_MEMOIRE_2026-10-15.md` ; préchargement existant et lecteur de tuiles dans `effects/research/rgba-tiles-20261121-v1/README.md` (test hôte `--streaming`).

## 9. Journal des tests

| Date | ID | Résultat |
|---|---|---|
| 2026-11-22 | — | Mesures initiales §3 (échantillons) |
| 2026-11-22 | — | Étude phase 2 §7 : tolérance x2/x3 effets+animations, films VP8/VP9, inventaire PVRZ, RDO naïf, alpha UI |
| 2026-11-22 | T10 | **Installé en jeu (test réversible)** : `AM3000A` (AR3000) x2 simulé. 48 frames `iee-assets/areas/AR3000/AAX4-AM3000A-frame*.rgba` remplacées (réduction BOX → agrandissement bilinéaire, canaux RGBA droits) ; `area-animation-pack/AR3000.index` retiré pour que le DLL lise les fichiers loose (repli prévu dans `area_animation_x4_registry.cpp`, `prepare_impl`). Loose = archive vérifié avant (48/48 SHA, registre identique). Sauvegarde : `iee-qa-backups/optim-test-am3000a-x2sim-20261122-v1/` (frames + index + `receipt.json`). Script : `docs/measurements/installer-size-20261122-v1/water-test/am3000a_x2sim.py` (`install` / `status` / `restore`, jeu fermé). **Verdict utilisateur (2026-11-22) : eau d'AR3000 identique à l'original.** Valide visuellement `AM3000A` en x2 (frames fixes, jeu à vitesse normale) ; non couvert : pluie, nuit, autres ressources, coût CPU d'un vrai chargement x2. Le jeu reste dans l'état de test jusqu'à `restore`. |
| 2026-11-22 | T10 (AR3000 entière) | **Installé en jeu (test réversible), en plus d'`AM3000A`** : les 8 autres ressources d'animation (`AM3000E/H`, `BUTRFLY`, `FISH1L/1S/2L/2S/3S`, 314 frames) en x2 simulé sans seuil SSIM (pour voir ce qui casse) ; les 42 pages `override/A300000–A300041.PVRZ` en RDO-lite (T=16) : 56,7 → 52,0 Mo (−8,3 %), PSNR 43,9–46,0 dB. Non touchés : pages d'overlay du lac `YT*30*` (partagées avec AR6300, déjà x2), TIS/WED. Sauvegarde `iee-qa-backups/optim-test-ar3000-full-20261122-v1/` ; script `water-test/ar3000_full_test.py` (`install`/`status`/`restore`). Restauration complète = ce script puis `am3000a_x2sim.py restore`. **Résultat en jeu (captures avant/après, décor fixe dôme+anneau, JPEG 2000×1070)** : PSNR 39,4 dB, SSIM 0,949, écart max 20 niveaux, netteté inchangée (variance du laplacien 97,1 → 97,9). Sans test : première comparaison (captures 1/2) invalide car la capture « après » datait d'avant le chargement des pages (écart 0 attendu avec pages d'origine). **Verdict utilisateur : « reste ok »** (écarts mesurables mais non gênants) ; le lac n'apparaît sur aucune capture : eau à vérifier séparément. Gain réel des pages : −4,7 Mo sur 56,7 Mo (RDO-lite T=16), faible. Planches : `water-test/AR3000-ingame-diffx8.png`, `AR3000-ingame-crop-before_after.png`. |
| 2026-11-22 | T10 / maps | **Tests précédents restaurés** (animations AR3000 + pages RDO-lite, SHA vérifiés). **Installé en jeu : AR3000 en x2 natif (non ré-agrandi)**, dérivé des pages x4 installées : chaque page 2048² → 1024² (moyenne 2×2 pondérée par l'alpha), cellules x4 264 px → x2 132 px (bordure 4 → 2 px), `AR3000.TIS` : coordonnées /2 et dimension de tuile 256 → 128 ; encodage BC3 `bc3_refined` (PSNR d'aller-retour 39,9 dB sur une page). Taille des 42 pages : 56,7 → 14,75 Mo (**26 %**, −74 %). WED, overlays du lac `YT*30*` et animations inchangés (x4 d'origine). Build : `maps/AR3000/runs/x2-native-from-x4-test-20261122-v1/` ; sauvegarde `iee-qa-backups/optim-test-ar3000-x2native-20261122-v1/` ; script `water-test/ar3000_x2_native.py` (`build`/`install`/`status`/`restore`). Limites : dérivé du x4 (pas une inférence SeedVR x2) ; support moteur du TIS x2 sur cette map non encore vérifié en jeu. **Verdict utilisateur : échec** (« tout cassé » et rendu flou) ; **abandonné**. Cause du « cassé » non diagnostiquée (pas de capture/journal analysé ; hypothèses : contrat TIS x2 non adapté à cette map, interaction avec les contours alpha/overlays x4 ou animations x4). **Restauré** : 43 fichiers, SHA vérifiés ; override AR3000 = manifeste release (60/60), `AR3000.index` présent, animations en x4 d'origine. **Conclusion : pas de réduction de résolution des pages de map** (le x4 est le produit) ; les gains maps restent limités au RDO (§7.3). |
| 2026-11-22 | T10 / maps | Après l'échec du x2 natif : **pages de map AR3000 réduites en x2 puis ré-agrandies en x4** (demande initiale de l'utilisateur, non faite jusque-là). 42 pages `override/A300000–A300041.PVRZ` : moyenne 2×2 pondérée alpha → agrandissement bicubique prémultiplié → BC3 `bc3_refined` ; TIS inchangé, géométrie x4 conservée (simulation, aucun gain de taille). PSNR vs pages x4 d'origine : min 33,1 / moyen 35,2 dB (RDO-lite : 43,9–46,0 dB). **Installé en jeu** ; sauvegarde `iee-qa-backups/optim-test-ar3000-map-x2to4-20261122-v1/` ; script `water-test/ar3000_map_x2to4.py` (`build`/`install`/`status`/`restore`). **Verdict utilisateur : trop flou** → rejeté, **restauré** (42 pages, SHA vérifiés ; override AR3000 = manifeste release). Conclusion confirmée : **aucune réduction de résolution des pages de map, ni stockée ni simulée** ; PSNR ≈ 35 dB = perte visible, alors que le RDO (≈ 45 dB) reste ok. |
| 2026-11-22 | T10 / maps | **RDO-lite T=16 réinstallé seul sur les 42 pages d'AR3000** (animations d'origine), pour comparer ressenti et performances avant/après. Octets identiques au premier test RDO (SHA égaux). 56,7 → 52,0 Mo. Sauvegarde `iee-qa-backups/optim-test-ar3000-rdo-pages-20261122-v1/` ; script `water-test/ar3000_rdo_pages.py` (`install`/`status`/`restore`). Gain perf attendu : négligeable (VRAM et taille décompressée inchangées) ; à vérifier via les journaux (`Map texture telemetry`, durées de chargement) sur le même parcours. **Verdict utilisateur : aucune différence visible sur la map.** Mesure sur captures avant/après (décor fixe) : écart moyen 2,0 niveaux, max 20, PSNR 39,4 dB, SSIM 0,949, netteté inchangée ; résultat identique à la première mesure RDO (reproductible, pages identiques). Performances non comparées. Planche : `water-test/AR3000-rdo-diffx8.png`. |
| 2026-11-22 | T10 / maps | **RDO-lite T=64 avec 10 voisins installé sur les 42 pages d'AR3000** (remplace le T=16 ; dérivé des pages d'origine) : 56,7 → 40,5 Mo (**71,5 %**, −28,5 %), PSNR min 35,2 / moyen 36,5 dB. Sauvegarde (originaux) `iee-qa-backups/optim-test-ar3000-rdo-t64-20261122-v1/` ; script `water-test/ar3000_rdo_t64.py` (`install`/`status`/`restore` → restaure l'ORIGINAL). Verdict en attente. |
| 2026-11-22 | T10 / maps | **Verdict utilisateur RDO T=64** (captures 7 = original, 9 = T=16, 8 = T=64, décor fixe) : T=64 : défauts visibles (motifs en damier/blocs sur les dégradés lisses du dôme, visibles au zoom ; PSNR 34,1 dB, SSIM 0,874, 48,9 % des pixels ≥ 6 niveaux, max 26, variance du laplacien 97,1 → 104,7 = bruit haute fréquence, pas de flou). T=16 : 39,4 dB, SSIM 0,949, imperceptible. **Projection toutes maps** (45 pages aléatoires DXT1/DXT5, `rdo_all.py`) : T=16/4 voisins = 88,8 % (PSNR moyen 46,5/45,6 dB) ; T=64/10 voisins = 70,9 % (36,7/36,1 dB). Maps installées 8,68 Go → ≈ 7,7 Go (T=16) / ≈ 6,2 Go (T=64) ; ZIP maps 8,0 → ≈ 7,1 / ≈ 5,7 Go. Patch complet 36,1 Go → ≈ 35,0 / ≈ 33,6 Go (RDO seul). Pistes : T=32/10 voisins (≈ −20 %), seuil adaptatif au contenu (strict sur dégradés lisses, large sur textures), RDO piloté par l'image source. |
| 2026-11-22 | T10 / maps | **RDO-lite T=32 avec 10 voisins installé sur les 42 pages d'AR3000** (remplace T=64 ; dérivé des pages d'origine). Sauvegarde (originaux) `iee-qa-backups/optim-test-ar3000-rdo-t32-20261122-v1/` ; script `water-test/ar3000_rdo_t32.py` (`install`/`status`/`restore` → ORIGINAL). Verdict en attente. |
| 2026-11-22 | T10 / maps | **RDO T=32 (10 voisins) mesuré sur captures** (10 = original, 12 = T=16, 11 = T=32 ; décor fixe) : vs original écart moyen 2,77, 28,0 % des pixels ≥ 6, 0,78 % ≥ 12, max 21, PSNR 37,0 dB, SSIM 0,921, variance du laplacien 97,1 → 99,6. Au zoom ×4 : trame en damier très légère sur les aplats verdâtres du dôme (nettement moindre que T=64). **Projection toutes maps** (45 pages, `rdo_all.py` variante T=32) : taille des pages 77,4 % (DXT1 75,6 %, DXT5 80,1 % ; PSNR moyen ≈ 40 dB). Maps installées 8,68 → ≈ 6,7 Go ; ZIP maps 8,0 → ≈ 6,2 Go ; patch (RDO seul) installé 36,1 → ≈ 34,2 Go, ZIP 24,9 → ≈ 23,1 Go. Comparatif patch installé / ZIP : T=16 ≈ 35,1 / 24,0 ; T=32 ≈ 34,2 / 23,1 ; T=64 ≈ 33,6 / 22,5. |
| 2026-11-22 | maps / RDO T=32 global | **Génération RDO-lite T=32 (10 voisins) sur toutes les pages de maps** (décision utilisateur : maximiser le gain ; portée choisie : générer seulement). Recette `pipeline/recipes/map-rdo-t32-20261122-v1/` (`build.py`, `verify.py`, `run/pages/<SHA256 source>.PVRZ`, ignoré par Git). 7 462 pages uniques (7 915 destinations ; pages issues du zip de partage lues dans `map-original-sharing-20261121-v1/run/restored/override`, SHA contrôlé). **Vérification** (`verify.py`) : 7 462/7 462 présentes, SHA source OK, zlib valide, en-têtes PVR et longueurs décompressées identiques ; 7 444 réduites, 18 inchangées (original conservé si pas de gain). **Taille** : pages uniques 8,050 → 6,352 Gio (78,9 %) ; installé toutes destinations 8,671 → 6,866 Gio (79,2 %, −1,80 Gio) ; ZIP maps ≈ −1,70 Gio. Patch complet (RDO seul) ≈ 36,1 → 34,3 Gio installé, 24,9 → 23,2 Gio ZIP. **PSNR par page** : min 36,5 dB, médiane 39,7, aucune sous 34 dB. Non fait : branchement release (`content.json`, payload, manifestes), installation en jeu hors AR3000, contrôle visuel hors AR3000 (pages DXT1 validées seulement par mesure). Les x4 d'origine restent intacts. Incident : deux lancements simultanés (collision `.tmp`), sans effet sur les octets produits (sorties déterministes) ; `build.log` écrasé. |
| 2026-11-22 | maps / RDO T=32 global | **Installé dans le jeu (override)** par `pipeline/recipes/map-rdo-t32-20261122-v1/install.py` (74 s) : 7 915 destinations, 0 ignorée (aucune dérive), 7 897 en T=32 + 18 inchangées (original conservé). Sauvegarde des ORIGINAUX 8,7 Go : `iee-qa-backups/optim-rdo-t32-all-maps-20261122-v1/` (+ `receipt.json`). Retour : `install.py restore` (jeu fermé ; liens physiques existants non rétablis, ≈ +0,6 Go). Remplacement par fichier temporaire + `os.replace`. Release non touchée. Verdict visuel hors AR3000 en attente. |
| 2026-11-22 | maps / RDO T=32 global | **Verdict utilisateur : validé** après tests en jeu de plusieurs maps (zones non détaillées). Reste : branchement release (`content.json`, payload, manifestes) non fait, accord explicite requis ; QA par octets à refaire pour ces maps. |
| 2026-11-22 | T10 (partiel) | Eau hors jeu : `AM3000A` (AR3000) x2 indiscernable ; `AM0700A–D` (AR0700) x2 détruit les filets, x3 léger. Installation en jeu non faite |

## 10. Étude animations de zones — traitement proposé (lecture seule, 2026-11-22)

Aucun fichier du jeu ni de la release modifié. Mesures : `docs/measurements/installer-size-20261122-v1/anim_all_frames.py` (lecture seule des frames complètes du jeu, SHA identiques au manifeste), `anim_all_report.py`, résultats `anim_all_frames.json`, `anim_all_resources.json`, `anim_all_resource_summary.json`.

### 10.1 Périmètre
- 234 zones, 624 ressources, 19 390 frames logiques, **7 622 frames uniques** (dédup déjà faite), **5,75 Go complets** (4,86 Go une fois rognées/tuilées dans le pack installé).
- Pixels : 38,7 % à alpha 0, 7,3 % à alpha partiel ; **22,2 % des pixels ont un RGB non nul sous alpha 0** (extension de bord utile au filtre LINEAR : ne pas le mettre à zéro).

### 10.2 Constats moteur (`area_animation_x4_registry.cpp`)
- Échantillonneur des textures d'animation de zone : **LINEAR** (min et mag, L619–622). Une frame x2 dessinée sur la géométrie native est agrandie par le GPU sans coût CPU. Équivalent à la simulation « BOX puis bilinéaire » déjà validée sur `AM3000A` (verdict : identique).
- Le moteur lit **toutes les frames de la zone** à l'entrée (AR3000 : 225 Mo résidents) : des frames réduites baissent aussi temps de chargement, RAM et uploads (÷4 en x2, ÷1,8 en x3).
- `kScale = 4` constant : utilisé pour tailles physiques (L573–574, L701, L825–826, L1259) et contrôle d'en-tête (L742). Changement requis : registre **v4 avec échelle par ressource** (2, 3 ou 4), remplacement de `kScale` par l'échelle de la ressource, adaptation du décodeur d'archive tuilée (`core/area_animation_archive.h`) et des outils de pack/vérification. Registres v1–v3 restent lisibles (échelle 4).

### 10.3 Tolérance mesurée (toutes frames, SSIM RGBA prémultiplié, réduction BOX + agrandissement bilinéaire)
Décision par ressource : x2 si SSIM min de ses frames ≥ seuil 1, sinon x3 si ≥ seuil 2, sinon x4 ; une frame partagée par plusieurs ressources prend l'échelle la plus prudente (x4 > x3 > x2).

| Seuils x2 / x3 | Frames x2 / x3 / x4 | Taille (sur 5,75 Go) | Gain |
|---|---|---:|---:|
| 0,995 / 0,997 | 510 / 92 / 7 020 | 5,38 Go | −0,38 Go (7 %) |
| 0,99 / 0,995 | 1 255 / 14 / 6 353 | 4,94 Go | −0,81 Go (14 %) |
| **0,985 / 0,99** | 1 849 / 526 / 5 247 | **4,41 Go** | **−1,34 Go (23 %)** |
| 0,98 / 0,99 | 2 333 / 95 / 5 194 | 4,35 Go | −1,41 Go (25 %) |
| 0,97 / 0,985 | 3 262 / 72 / 4 288 | 3,58 Go | −2,17 Go (38 %) |
| 0,95 / 0,98 | 4 673 / 0 / 2 949 | 2,83 Go | −2,92 Go (51 %) |

Par ressource (octets uniques par ressource, doublons inter-zones comptés) : x2 ≥ 0,99 : 91 ressources (21 %) ; ≥ 0,985 : 199 (32 %) ; ≥ 0,98 : 233 (36 %) ; ≥ 0,97 : 313 (55 %).
- Candidats x2 forts : `BDFORCEW` (OH8100, 0,39 Go, 0,994), `AM6200A/B` (AR6200, 0,997), `AM3000A` (AR3000, 0,988, validé en jeu), `SMOKE` (AR1004/1601/2012, 0,986), `AM3020D`, `AM0602M`, `AM2008A`.
- À garder x4 (x2 < 0,95) : `AM0516LB`, `SPDIMNDR` (AR6108), `AM28ADD` (AR2804), `AM0902L`, `AM0205A/B/C`, `AM0300A`, jets d'`AM0700A–D` (AR0700, validé négatif).
- Le gain réel sur le pack installé (4,86 Go) est proportionnel : ≈ −1,1 Go au seuil 0,985/0,99, ≈ −1,8 Go à 0,97/0,985.

### 10.4 Autres leviers mesurés
- **Delta temporel** (frames consécutives, LZMA3, 12 frames) : −12 à −32 % par rapport à l'intra (`AM3000A` 88 %, `AM3017D` 82 %, `AM0516LB` 68 % du coût intra). Gain modeste ; les frames sont chargées par zone, donc un décodage en séquence est possible. Priorité basse, après le codec sans perte intra (B2).
- **RGB sous alpha 0** : ne pas neutraliser (22 % des pixels, nécessaire au LINEAR).
- Déjà acquis : dédup des frames (19 390 → 7 622), rognage et tuilage.

### 10.5 Traitement proposé
1. **Gabarit de décision** : seuils 0,985 (x2) / 0,99 (x3) en première passe ; liste des ressources par échelle produite par script, relue par l'utilisateur ; exclusions manuelles possibles.
2. **Production** : réduction BOX des frames complètes à x2/x3 (RGB y compris sous alpha 0, étendu), rognage/tuilage et pack habituels ; versionné dans une nouvelle recette, sans toucher aux sources.
3. **Moteur** : registre v4 (échelle par ressource) ; chargeur adapté ; textures x2/x3 dessinées en LINEAR sur géométrie native (aucun coût CPU supplémentaire).
4. **Validation** : par famille (eau, fumée, feu, brouillard) : planches avant/après hors jeu, puis une zone par famille en jeu ; AR3000 `AM3000A` déjà validé ; AR0700 sert de témoin négatif. Mesure du temps de chargement et de la RAM avant/après.
5. **Cumul** avec le codec sans perte intra (B2, ≈ 30–38 % du brut) : estimation pack animations 4,86 → ≈ 1,3–1,5 Go.

### 10.6 Tests à ajouter
| ID | Test | Statut |
|---|---|---|
| T17 | Planches avant/après x2/x3 hors jeu pour 1 ressource par famille de la liste candidate (`BDFORCEW`, `AM6200A`, `SMOKE`, `AM3020D`) | non fait |
| T18 | Variation temporelle : SSIM sur la séquence animée (pas seulement par frame fixe) pour les 10 plus gros candidats | non fait |
| T19 | Chargement de zone : temps et RAM de `AR3000` avec `AM3000A` en x2 (moteur v4 prototype) vs x4 | non fait |
| T20 | Choix du filtre de réduction (BOX / aire / Lanczos) : comparer sur 10 ressources | non fait |

### 10.7 Test en jeu : AR0602 (Donjon d'Irenicus, 1er étage) — toutes les animations en x2 simulé
- Installé 2026-11-22 (réversible) : 13 ressources, 392 frames ré-écrites en x2 puis ré-agrandies à x4 (BOX + bilinéaire), `AR0602.index` retiré (repli loose). Appliqué à TOUTES les ressources, sans seuil, pour juger l'affichage. Script `water-test/area_scale_sim.py AR0602 2 install|status|restore` ; sauvegarde `iee-qa-backups/optim-test-ar0602-x2sim-20261122-v1/`.
- SSIM x2 prévu : passent : `AM0602D` 0,987, `FLAME2S` 0,989 ; limites : `AM0602B` 0,967, `AM0602G` 0,964, `AM0602F` 0,957, `AM0602C` 0,952, `PORTL1B` 0,954 ; échouent : `AM0602E` 0,949, `PORTL1A` 0,925, `AM0602AC` 0,934, `AM0602AA/AB` 0,906/0,908, `BUBBLES2` 0,887. Verdict en attente.
- **Résultat (2026-11-22)** : installé 19:32:10 ; sessions de 19:35 et 19:41 : le DLL a lu les 392 frames loose (`frameFiles=392`, pas de flux d'archive), sans avertissement, 6 718 requêtes GPU et 1 742 uploads réussis sur la dernière session ; les 392 frames étaient bien dans l'état x2 simulé (392/392). **Verdict utilisateur : aucune différence visible**, y compris sur les ressources prévues limites ou en échec par SSIM (0,89–0,95). Le seuil SSIM est donc conservateur pour ces animations (halos, portails, flammes lisses) ; seuil effectif à recalibrer par test visuel sur une zone plus difficile (ex. AR0603 : SSIM x2 0,885–0,951).

### 10.8 Gain estimé si x2 partout sur les animations de zones
Base : pack installé 4,86 Go (ZIP 2,39 Go). Validé visuellement seulement : `AM3000A` (AR3000) et les 13 animations d'AR0602 ; contre-exemple : jets d'AR0700.

| Méthode | Pack installé | Gain installé | ZIP (estimé) |
|---|---:|---:|---:|
| x2 sur toutes les animations | ≈ 1,2 Go | ≈ −3,65 Go (−75 %) | ≈ 0,6 Go |
| x2 si SSIM ≥ 0,95, sinon x3 | ≈ 2,4 Go | ≈ −2,4 Go (−51 %) | ≈ 1,2 Go |
| x2/x3 seuils 0,985 / 0,99 | ≈ 3,7 Go | ≈ −1,1 Go (−23 %) | ≈ 1,8 Go |
Avec codec sans perte (B2) en plus : ≈ 0,4–0,5 Go installés. Patch complet installé ≈ 34,3 → ≈ 30,6 Go (x2 partout sur les animations). Effets (11,1 Go, sampler NEAREST) : hors de cette ligne.

### 10.9 Test en jeu : AR0603 (Donjon d'Irenicus, 2e étage) — toutes les animations en x2 simulé
- Zone choisie car plus difficile : SSIM x2 prévu 0,885–0,951 (`AM0603A` 0,915, `AM0603B` 0,930, `AM0603C1/C2` 0,936/0,906, `AM0603D1/D2/D3` 0,951/0,891/0,942, `AM0603H` 0,920, `AM0603I` 0,938, `PORTL2A` 0,885, `BUBBLES2` 0,887). Aucune ne passe le seuil prudent.
- Installé 2026-11-22 (réversible), même méthode que §10.7 : `water-test/area_scale_sim.py AR0603 2 install|status|restore` ; sauvegarde `iee-qa-backups/optim-test-ar0603-x2sim-20261122-v1/`. Verdict en attente.
- **Résultat AR0603 (2026-11-22)** : **verdict utilisateur : propre** (aucun défaut) alors que le SSIM x2 prévu était 0,885–0,951 sur toutes les ressources. Seuil SSIM fortement conservateur pour ces animations.

### 10.10 Test en jeu : AR0700 (Promenade de Waukeen) — fontaines et feux en x2 simulé
- Zone choisie pour le cas dur : jets/cascade `AM0700A–D` (712×652 et 676×660, 14 frames, filets fins ; planche hors jeu : x2 détruit les filets, SSIM 0,90–0,93) + `FIRE_1`, `FIRE_4`. Témoin négatif attendu.
- Installé 2026-11-22 (réversible), `water-test/area_scale_sim.py AR0700 2 install|status|restore` ; sauvegarde `iee-qa-backups/optim-test-ar0700-x2sim-20261122-v1/`. Verdict en attente.
- **Résultat AR0700 (2026-11-22)** : **verdict utilisateur : validé** (fontaines et feux en x2 sans défaut perçu), alors que la planche hors jeu montrait les filets d'`AM0700A` empâtés (SSIM 0,90–0,93). Le contre-exemple hors jeu ne se confirme pas à l'écran à la taille de jeu : la mesure SSIM sur frame fixe surestime la dégradation perçue.

### 10.11 Test en jeu : AR2300 (Cité sous-marine / cité des hommes-poissons) — animations en x2 simulé
- Zone la plus riche en effets d'eau : 12 ressources distinctes (14 entrées, `AM2300A` en 3 variantes positionnées), 336 frames loose : `AM2300A` (SSIM x2 0,997–0,998), cascades `FALL1A` 0,987, `FALL1B` 0,942, `FALL2` 0,984, `FALL3` 0,949, `FALL4` 0,977, `FALL5A/B/C` 0,959/0,960/0,976, `FALL6` 0,969, `FALLA1/A2` 0,975/0,976. Registre TimedTimeline multi-cycles (correctif AR2300).
- Installé 2026-11-22 (réversible) : `water-test/area_scale_sim.py AR2300 2 install|status|restore` ; sauvegarde `iee-qa-backups/optim-test-ar2300-x2sim-20261122-v1/`. Verdict en attente.
- **Résultat AR2300 (2026-11-22)** : verdict utilisateur : validé. Cumul des verdicts « validé / propre » : AR3000 (`AM3000A`), AR0602, AR0603, AR0700, AR2300.

### 10.12 Installation en jeu : x2 simulé sur TOUTES les animations de zones
- Décision utilisateur après validation des 5 zones tests. **Simulation** (x2 puis ré-agrandi à x4, même taille de fichier) : aucune économie d'espace tant que le stockage x2 réel (registre v4) n'existe pas.
- Zones d'essai individuelles restaurées d'abord. `water-test/all_zones_x2sim.py install|restore|status` (jeu fermé) : contrôle SHA des 19 390 frames loose contre le manifeste (OK), sauvegarde 8,2 Go (`iee-qa-backups/optim-all-zones-x2sim-20261122-v1/`, frames + index), simulation des 7 622 frames uniques (29 s), remplacement des 19 390 fichiers (2 284 inchangés : octets identiques après simulation), retrait des 234 index `area-animation-pack/<ZONE>.index` (repli loose du DLL). Durée totale 166 s.
- État vérifié : 234 zones, 19 390/19 390 frames à l'état test, 0/234 index présents. Release non touchée. Le pack `AreaAnimations-X4.zip` reste en place (inutilisé tant que les index sont absents).
- Retour : `python docs/measurements/installer-size-20261122-v1/water-test/all_zones_x2sim.py restore` (remet frames et index, SHA vérifiés).

## 11. Effets : filtre LINEAR (prérequis du stockage x2 des effets)

- **Sauvegarde avant essai (2026-11-22)** : tag Git `snapshot-before-effects-linear-20261122` (commit `eecee076d`) ; DLL et INI du jeu copiés dans `iee-qa-backups/optim-effects-linear-filter-20261122-v1/` (DLL `884199B0…` = DLL de la release, INI `56DF50CC…`).
- **Code moteur** (5 fichiers, +17/−3, CRLF conservés ; défaut inchangé) : option INI `EnableEffectTextureLinearFiltering` (`core/config.h/.cpp`), `Options::linearFiltering` transmise par `dll_main.cpp`, `effect_animation_x4_registry.cpp` : `effect_texture_filter()` remplace `NEAREST` dans `upload_frame_locked` (MIN/MAG) et `DrawGenTexture` ; journal `Effect textures: LINEAR sampling enabled (test option)`.
- **Build** : `source-patchee/build-effects-linear-20261122-v1` (Visual Studio 16 2019 x64, `-DIEE_BUILD_WINDOWS_DLL=ON -DBUILD_TESTING=OFF`, `cmake --build … --config Release --target InfinityEngine-Enhancer --parallel 12`) ; DLL 3 588 096 o, SHA-256 `C6EBADED8527748F589EE22A89C2DEE866F1F734A3FCC6DE885D7291CA780437`, chaînes de l'option présentes. Ne pas utiliser `/m` dans Git Bash (converti en chemin).
- **Installé en jeu (réversible)** : DLL candidat + `EnableEffectTextureLinearFiltering = true` après `EnableEffectAnimationX4`. Script `docs/measurements/installer-size-20261122-v1/effects-linear/effects_filter_test.py install|restore|status` (jeu fermé ; `restore` remet DLL et INI d'origine, SHA vérifiés). Données d'effets inchangées (x4) : ce test mesure seulement l'effet du filtre. Verdict en attente. Étape suivante si accepté : effets réellement en x2 (reconstruction du pack partagé).
- **Verdict utilisateur (2026-11-22) : effets en LINEAR sur données x4 : ok** (aucune dégradation signalée). Prérequis du stockage x2 des effets levé côté rendu. Reste : (1) effets réellement en x2 (reconstruction du pack partagé, ou prototype sur quelques ressources), (2) décision de promotion de l'option (défaut `false` tant que non promu).

## 12. Sprites : mesure complète du format lossless candidat (2026-11-22, lecture seule)

Script `docs/measurements/installer-size-20261122-v1/sprites_all_measure.py` (résultats `sprites_all_measure.json`) : 14 330 registres IEECSXN (V6/V7/V9), analyse structurelle exacte (somme des segments = taille du fichier), plans XPRESS décodés puis recompressés, chaque plan relu et comparé (aller-retour sans perte). Aucun fichier modifié.

### 12.1 Répartition et résultats (Gio)
| Élément | Actuel | Candidat |
|---|---:|---:|
| Fichiers | 6,613 | **4,205** zlib par plan (63,6 %) ; 4,053 zlib solide par fichier (61,3 %) |
| En-têtes (568 o/frame, profils, cycles) | 1,524 (23 %) | 0,188 (zlib, −88 %) |
| Plan I (stocké XPRESS) | 2,572 (logique 12,97) | 1,946 par plan / 1,853 solide |
| Plan F | 2,406 (logique 12,68) | 1,998 / 1,963 |
| Plans S, M (V9) | 0,111 | 0,073 / 0,050 |

Par version : V6 profil 1 (2,36 Gio) → 47 % (par plan) / 44 % (solide) ; V7 profil 8 (3,93 Gio) → 74 % / 73 % ; V7 profil 9 (0,14) → 55 % / 52 % ; V9 (0,19) → 54–74 %.
Échantillon LZMA (151 fichiers, 91,2 Mo) : zlib solide 59,5 Mo (65 %), **LZMA solide 50,1 Mo (55 %)**, LZMA par plan 57,5 Mo (63 %), LZMA et zlib par plan : écart faible.

### 12.2 Correction des estimations précédentes
- L'estimation « −66 % » venait de 2 registres V6 (en-têtes lourds) : **non représentative**. Le gain réel est **−2,4 Gio** installé (zlib par plan, accès frame par frame), **≈ −3,0 Gio** avec LZMA solide (≈ 55 %, décodage plus lent, par ressource entière).
- 56 % du gain vient des en-têtes (−1,34 Gio) ; les plans ne gagnent que −1,0 Gio (XPRESS déjà proche de zlib sur les plans de classes). V7 profil 8 (60 % du volume) ne descend qu'à 73–74 %.
- **Gain ZIP surévalué** : le transport `.compact` ZIP compresse déjà les tables de représentants (4,86 Gio pour 6,6 Gio installés). Le gain ZIP du nouveau format est ≈ **−0,65 Gio** (zlib par plan, 4,86 → ≈ 4,2) à ≈ −1,2 Gio (LZMA solide), pas −2,4.
- Lignes B1 du §4 et projections §5/§10.8 : remplacer « sprites 6,6 → ≈ 2,5 » par « 6,6 → ≈ 4,2 (zlib) / ≈ 3,6 (LZMA solide) ».

### 12.3 Bilan avec tous les traitements (maps RDO, animations x2, effets x2, sprites)
Installé ≈ **20,6 Gio** (sprites zlib par plan) ou ≈ 20,0 Gio (LZMA solide) ; installeur ZIP ≈ **16,6 Gio** (ou ≈ 16,1). Hypothèses : maps −1,8 ; animations −3,65 ; effets ≈ −7,7 ; sprites −2,4 (−0,65 en ZIP).

### 12.4 Suite
- Prototype V10 côté moteur : en-têtes compactés (zlib, une fois par fichier) + plans zlib par frame ; le lecteur lazy actuel décode déjà par frame. Coût CPU à mesurer (zlib ≈ 0,3–0,5 Go/s, frames x2 de quelques Ko à centaines de Ko).
- Gain modéré pour un chantier de format avec requalification des sprites (QA par octets) : à décider au regard des autres leviers.

### 12.5 V10 complet et atlas UI (2026-11-23)

- `sprite/research/registry-v10/build_v6.py` puis `verify_v6.py`, avec `--remaining` pour V7/V9. 14 291 registres convertis, 2 780 594 frames comparées à l’octet par le lecteur natif. Avec les 39 feuilles du prototype, le catalogue compte 14 330 feuilles V10. Contrôle du routage conservé.
- `package_all.py --output <nouveau-zip>` assemble la variante locale depuis l’alpha.15 avec Deflate sur les 71 atlas UI. Le composant 4200 copie directement les registres V10. 24 541 entrées ZIP vérifiées par SHA-256, 14 331 lignes `COPY_LARGE` vérifiées pour le composant 4200.
- Candidat `config://installer_backup_root/installateur/0.1.0-alpha.15/volume-v10-all-ui-deflate-test-20261123-v1/`. ZIP **17 310 239 779 o**, SHA-256 `140271ABDD938B0F704747006DE69E366B7004772E331ACF22182430C72F0DD3`. Taille du mod installé selon les manifestes **21 941 375 440 o**. Vérification détaillée dans `verification.json` à côté du ZIP.
- Verdict utilisateur sur ce candidat (2026-11-23) : « c’est ok ingame ». Scénarios testés non précisés. Statut : candidat local alpha.15.

## 13. Registre v4 des animations de zones — x2 réel (2026-11-22)

### 13.1 Format
- Registre **v4 = v3 + un u32 `échelle` (2..4) par ressource**, placé après le bloc de position ; en-tête inchangé (`échelle` = 4, valeur maximale). Les dimensions du registre restent logiques (x1) ; taille physique d'une frame = logique × échelle de sa ressource. v1–v3 restent lus (échelle 4).
- Archive et index inchangés : `<ZONE>.index` (`AAX4RUN1`, lignes de 56 o : rectangle rogné, offsets, CRC, bord de tuilage) ; le lecteur exige `largeur/hauteur` = tailles physiques demandées, donc il suit l'échelle de la ressource sans autre changement.

### 13.2 Moteur (`area_animation_x4_registry.cpp`, +23/−10)
`kScaleRegistryVersion = 4` ; `Resource::scale` et `Frame::scale` (défaut 4) ; version acceptée dans l'en-tête ; lecture de l'échelle (2..4, sinon erreur) ; tailles physiques (chargement, upload GL, journaux) = logique × échelle ; les conditions `version == v2 || v3` deviennent `>= v2` / `>= v3`. Échantillonnage LINEAR déjà celui des textures de zone : agrandissement GPU, aucun coût CPU.

### 13.3 Constructeur (`pipeline/recipes/area-animation-x2-20261122-v1/build.py`)
Lit les frames x4 d'origine sauvegardées (SHA du reçu vérifiés), convertit les registres v2/v3 en v4 (échelle 2), réduit chaque frame (BOX par canal, RGB sous alpha 0 inclus : identique à la simulation validée), dédupe, rogne et tuile, écrit `AreaAnimations-X4.zip` (stocké) et les 234 index ; chaque frame est restituée depuis l'archive et comparée à la frame réduite attendue (7 622/7 622). 19 s.
- **Résultat : archive 5,22 Go (4,86 Gio) → 1,316 Go (1,226 Gio)**, soit **−3,63 Gio** installé (estimation §10.8 : −3,65). 234 zones, 7 622 frames uniques, 19 390 frames logiques.

### 13.4 Installation en jeu (réversible)
`install.py install|restore|status` (jeu fermé) : sauvegarde `iee-qa-backups/optim-area-registry-v4-20261122-v1/` (DLL précédent, 234 registres v3, ancienne archive déplacée) ; installe archive x2, 234 index, 234 registres v4 et le DLL candidat (SHA `AFA42679C59603E0…`, contient aussi l'option LINEAR des effets). Vérifié : 234/234 index, 234 registres v4, archive x2. Retour : `install.py restore` (revient à l'état « x2 simulé » : sans index, registres v3, DLL précédent). Verdict en attente ; à contrôler dans `InfinityEngine-Enhancer.log` : `Area-animation pack telemetry … outcome=loaded` et `Area-animation archive stream` par zone, `frameBytes` ≈ 1/4.
- **Résultat (2026-11-22)** : journal de la session suivant l'installation : AR0602 `outcome=loaded`, archive (`Area-animation archive stream`), `frameBytes` **29,1 Mo contre 116,5 Mo** en x4 (÷4 : RAM et lecture), 392 frames, aucune erreur de registre (`invalid area-animation` : 0). **Verdict utilisateur : identiques** (rendu inchangé avec le stockage x2 réel). Gain installé réel des animations : −3,63 Gio ; ZIP estimé ≈ 0,6 Go (4,86 → ≈ 1,2 Gio installés, ZIP du pack à mesurer au packaging).

## 14. Effets en x2 réel par ressource — registre v4 (2026-11-22)

### 14.1 Format et moteur
- Registre d'effets **v4 = corps v3 + table finale de u32 d'échelle (2..4) par ressource** (ordre du registre) ; en-tête inchangé (échelle 4 = maximum). Lecteur : `effect_animation_x4_registry.cpp` (`kScaleRegistryVersion`, `Resource::scale`, `Frame::scale`, `BinaryReader::exclude_trailer`) ; tailles physiques, sources de stockage et dimensions GL = logique × échelle de la ressource. v1–v3 lus avec l'échelle 4. Le filtre LINEAR (§11) est actif dans l'INI de test.
- DLL candidat `5F40B657997C25B2…` : registre v4 des animations (§13) + effets v4 + option LINEAR.

### 14.2 Construction (`effects/research/rgba-x2-20261122-v1/build.py`, `run/` ignoré par Git)
- Source : `release-inputs/effects/accepted-shared-20261110-v1` (733 ressources, 65 849 frames physiques) ; politique : x2 si SSIM x2 mesuré ≥ 0,95 (`res_tol_fx.json`), x4 sinon ; ressources partageant une frame canonique forcées à la même échelle (union de groupes) : **631 ressources en x2, 102 en x4**.
- Chaîne existante réutilisée avec validation de registre v4 : ensemble réduit (BOX par canal, RGB sous alpha inclus) → pack rogné `IEECROP2` → pack tuilé `IEETILE1` → partage de tuiles `IEETSHR1` (outil C++ existant). Vérifications : 65 849 frames rogné restituées à l'identique, 65 849 supports tuilés identiques, **71 971 fichiers logiques originaux (alias inclus) identiques à l'octet**. Durée totale 226 s.
- **Résultat : 11,99 Go (11,17 Gio) → 3,60 Go (3,35 Gio), soit −7,8 Gio** installé : `EffectSharedTiles-X4.bin` 9,91 → 2,98 Go ; dictionnaire 1,96 → 0,60 Go ; indexes 88 → 29 Mo. Réduction brute des frames : 34,77 → 9,57 Go.

### 14.3 Installation en jeu (réversible)
`install.py install|restore|status` (jeu fermé) : anciens fichiers d'effets du jeu **déplacés** vers `iee-qa-backups/optim-effects-x2-20261122-v1/old-effects/` (SHA dans `receipt.json`), 7 fichiers du pack x2 copiés (SHA vérifiés), DLL candidat installé (précédent sauvegardé). **Attention : le jeu de dev avait un pack « live » de 743 ressources ; le pack x2 est celui de la release (733)** : les 10 ressources de développement retombent sur les BAM natifs. Verdict en attente ; contrôles : journal `Prepared effect animation x4 runtime pack`, `Effect shared tile storage`, avertissements de registre.
- **Résultat (2026-11-22) : échec.** Verdict utilisateur : bugs visuels + plantage. Journal : pack chargé sans erreur (`resources=733, frames=71971, rawBytes=10 614 425 968`, partage de tuiles `physicalFrames=65849`) ; arrêt brutal après `EFX_NATIVE_SURFACE resref=XIPLAUIN … source=135x100` (21:11:18.570), aucun nouveau dump. **Cause probable** : `core/effect_native_underlay.h::compose` (L32–45) et d'autres chemins gardent `*4` en dur ; avec une frame x2, lecture hors limites. À auditer : palettes smoke/indexed/sharea, `cropTop/cropBottom`, `g_effectSurfaceUnderlay`, occlusion. Pistes : rendre ces chemins indépendants de l'échelle, ou garder x4 pour les ressources concernées. Reprise : `docs/PROMPT_REPRISE_EFFETS_X2.md`.

