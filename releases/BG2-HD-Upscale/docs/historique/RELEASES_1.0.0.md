# Releases 1.0.0 r1 à r11 et bêta.2 r14 à r16 · historique

> **Archive, ne pas utiliser pour préparer une release.** État courant : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md).

## r11 · Créatures à 30 i/s corrigées · 2026-12-26

- Parent r10. `py -3.11 -B releases/BG2-HD-Upscale/tools/prepare_final_r11_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 299 214 810 o, SHA-256 `7D321F0E779574EC3D3BE6AB9FA9D5EB201B1F608E315053D3374085CC9E80CA`, 26 076 membres.
- Composant 4200 seul : 5 426 feuilles remplacées, 1 467 BAM à marge élargie ajoutés dans `override`, catalogue `CD1EE874…` ; huit fichiers de description. DLL `2A3AA91C…`, installeur et notices identiques à la r10 (résultats VirusTotal inchangés).
- Phase 6B et `--verify` réussis. Sur le ZIP : `test_eeex_131.py` et `test_eeex_auto_install.py` réussis.
- **Installation sur jeu vierge** (`vanilla.tar`, 2.7.3.0) : EEex 1.2.0 posé par BG2 HD, 627/627. 26 072 destinations relues, seul `override/AR0516.WED` diffère (`182506C3…`, attendu). Copie `backups/compat-tests/r3-mods/R11/`.
- **Parcours automatique, RTX 5090, EEex 1.2.0**, `suite-all-r11-01` : X01–X05, six modules, 15/15 branches, 0 échec, 0 avertissement nouveau, 0 événement HD perdu, 76 images comparées et lues ; médiane 58,5 i/s (r10 : 58,3), 0 repli, P95 du retard ≤ 0,575 ms. Relevé (neuf acteurs) et combat de monstres armés filmés sur cette installation : corrects. Même parcours avec EEex 1.3.1, `suite-131-r11-01` : même résultat, 58,4 i/s, 0 repli.
- **Retrait complet** (`full-vanilla`, EEex 1.3.1) sur cette copie : jeu d'origine rétabli, 0 fichier dans `iee-assets`, 0 BAM dans `override`. La copie R11 est donc sans BG2 HD.
- **Installée sur Steam le 2026-12-26** : armes posées à la main retirées (`pose_steam.py restore`), r10 retirée complètement (`keep-eeex`), 5 426 feuilles périmées de `bg2hd/payload` supprimées, 6 902 fichiers écrits, installation complète 127 s, 627/627. 26 072 destinations relues, même seul écart. INI et profil du joueur identiques (944 fichiers). État d'avant, hors images : `backups/bg2ee-installations/2026-12-26-steam-r10-avant-r11/` ; retour arrière : ZIP r10.
- Copie H: relue : `installateur/1.0.0/archive-20261226-r11-x2-splash/`.
- Non fait : jeu Steam lancé, regard de l'utilisateur, autre carte graphique, passage bêta r15 → 1.0.0.

### Lots livrés

Projecteur commun : `project_creature_corrections.project(parent, metadata)`. DLL inchangée, corrections par données.

- **Armes entières à 30 i/s** · [candidat v3](../../manifests/creature-sprites-30fps-release-candidate-v3.json) · 952 feuilles, 26 formes, 78 modèles. Validé en jeu sur Steam (utilisateur).
- **Relevé sans recul** · [candidat v4](../../manifests/creature-sprites-30fps-release-candidate-v4.json) · le moteur lit le cycle à l'envers, l'image créée était du mauvais côté. 1 644 feuilles : personnages, casques, boucliers, armes refaits ; images retirées du cycle commun chute/relevé des monstres et PNJ (15 i/s). Essai de 42 feuilles validé en jeu (utilisateur), extension contrôlée automatiquement.
- **Images créées abîmées** · [candidat v5](../../manifests/creature-sprites-30fps-release-candidate-v5.json) · arme, tête ou membre absent une image sur deux. 3 636 feuilles : 25 248 images d'armes de monstres redessinées, 44 434 images fautives retirées. Contrôle automatique et prise comparée ; **pas vu par l'utilisateur**.
- Non inclus : boucliers, armes des modèles 0x6400–0x6406, bras effacés sur quelques images (jugés non visibles, utilisateur), pas à reculons (demande une DLL).

## r10 · DLL sans bêta et notices publiques · 2026-12-26

- Parent r9. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r10_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 331 679 222 o, SHA-256 `4C41719698467CFC44252982DDA41BDE4F12E4CE3F1A94017C0828A01DF4379C`, 24 609 membres.
- 20 fichiers changés, plus `checksums.sha256` : la DLL, huit manifestes, 11 notices ; huit documents de travail retirés. Installeur, images et options identiques à la r9.
- Phase 6B (sommes de tous les membres) et `--verify` réussis. Defender : aucune menace dans `renderer`, `tools`, `options`, `startup`, les deux GUI et WeiDU. VirusTotal : DLL [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87). Bloc `defender` du reçu hérité de la r1.
- Sur le ZIP : `test_eeex_131.py --zip` (vrais installeurs 1.2.0 et 1.3.1) et `test_eeex_auto_install.py --zip` réussis. Le premier comparait la DLL à celle de la r9 : il lit maintenant celle du ZIP.
- **Installation sur jeu vierge** (`vanilla.tar`, 2.7.3.0) comme un joueur : EEex 1.2.0 posé par BG2 HD, 243 s, 627/627. 24 605 destinations relues : seule différence, `override/AR0516.WED`, généré par le composant 6000 (`182506C3…`, comme en r9) ; fond des menus 19/19. Retrait complet de la r10 non joué ; celui de la r9, mêmes scripts, réussi sur Steam. Copie `backups/compat-tests/r3-mods/R10/`.
- **Parcours automatique, RTX 5090** : X01–X05, six modules, 15/15 branches, 0 échec, 0 avertissement nouveau, 0 événement HD perdu, 76 images comparées et lues.
  - r10 installée, EEex 1.2.0, `suite-all-r10-01` : médiane 58,3 i/s, 24 445 attentes, 0 repli, P95 du retard ≤ 0,575 ms.
  - Même DLL, EEex 1.3.1, `2026-12-25-eeex-131/suite-131-dll-v2-01` : même résultat, 0 repli.
  - `lakebridge` photographiée trop tard au premier passage, rejouée : correcte (`branche-lakebridge-r10-02`). Écran-titre, campagnes et création de personnage sur le nouveau fond : `title-r10-01`.
  - Arrêts passés « QA window is not foreground » : cause probable, une fenêtre du navigateur qui s'ouvre et prend le premier plan (vue deux fois pendant ces passages).
- **Installée sur Steam le 2026-12-26** : r9 retirée complètement (`keep-eeex`, 140 s ; `iee-assets` vide, seuls les fichiers d'EEex restent dans `override`), fichiers du ZIP posés (21 écrits, les autres déjà identiques), huit documents de travail de la r9 supprimés, installation complète en 135 s, 627/627. 24 605 destinations relues : seul `override/AR0516.WED` diffère, comme attendu. INI et profil du joueur identiques (944 fichiers). État d'avant, hors images : `backups/bg2ee-installations/2026-12-26-steam-r9-avant-r10/` ; retour arrière : ZIP r9.
- Non fait : regard de l'utilisateur, autre carte graphique, passage bêta r15 → 1.0.0.
- Pas de copie sur H:.

### Lots livrés

- **DLL sans restes de la bêta** · [candidat](../../manifests/renderer-sans-beta-20261226-v2.json) · `project_renderer_dll.project(parent, metadata)` · [changements](../../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/dll-sans-beta.md). Remplace la DLL et ses épingles ; modèle pour la prochaine DLL.
- **Notices publiques, français et anglais** · [candidat](../../manifests/public-notices-20261226-v1.json) · `project_public_notices.project(parent, metadata)` · source `release-inputs/notices-public-1.0.0-v1/`. Textes validés par l'utilisateur le 2026-12-25 ; seule retouche, prévue : ligne antivirus de `KNOWN_ISSUES.md` retirée, l'alerte étant levée. Bibliothèques citées : spdlog 1.15.3, fmt 11.2.0, zlib 1.3.2, MinHook 1.3.4, libdeflate 1.26. Contact : issues GitHub.
- `Test-BG2HD-Phase6BPackage.ps1` : refuse les documents de travail à partir de la r10, les exige avant.

## r9 · EEex 1.3.1 et fond des menus · 2026-12-25

- Parent r8. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r9_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 331 738 850 o, SHA-256 `D027A83DB4BD2EA8452E7F7B8C09EA70C242F3CDA13F72AC2FFBBC477B4E13F3`, 24 617 membres.
- 43 fichiers changés, plus `checksums.sha256` : 19 pour le fond des menus, la DLL, trois fichiers de l'installeur, les deux GUI, manifestes et notices (README, KNOWN_ISSUES, CHANGELOG).
- Phase 6B et `--verify` réussis ; 24 616 fichiers relus dans le ZIP et comparés à `checksums.sha256` ; aucune empreinte périmée des fichiers remplacés. ZIP r8 inchangé.
- Sur le ZIP : `test_eeex_131.py --zip <zip r9>` (vrais installeurs 1.2.0 et 1.3.1) et `test_eeex_auto_install.py --zip <zip r9>` réussis. Ce dernier exige un `Baldur.exe` officiel : celui de `BG2_Vanilla_23534562` est modifié par Autoroll.
- Defender : aucune menace dans les deux GUI, la DLL, `Install-BG2HD.ps1` et `bg2hd-steam.ps1`. VirusTotal : [une détection Microsoft sur la DLL, 1/70](../NEXUS_VIRUS_SCAN.md#r9--une-détection-microsoft-sur-la-dll-2026-12-25), cinq autres fichiers à 0. Bloc `defender` du reçu hérité de la r1.
- Installée sur Steam le 2026-12-25 : r7 retirée (`keep-eeex`, EEex 1.2.0 conservé), fichiers du ZIP posés, installation complète en 113 s, 627/627. 24 605 destinations relues : seule différence, `override/AR0516.WED`, généré par le composant 6000 (`182506C3…`, attendu). INI et profil du joueur identiques. État d'avant, hors images : `backups/bg2ee-installations/2026-12-25-steam-r7-avant-r9/` ; retour arrière : ZIP r7.
- En jeu sur Steam, EEex 1.2.0 : « Tout est correct » (utilisateur, 2026-12-25), après la liste menus, infobulles, options EEex, fluidité, cascades d'AR2300. Joués avant, à part : le lot EEex sur r8 ([parcours](../../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-131-compat.md#parcours-automatique--rtx-5090--2026-12-25)), le fond sur Steam r7.
- Pas de copie sur H:.

### Lots livrés

- **Fond des menus `GUIBG` refait depuis le BG2 classique** (composant 120) · [candidat](../../manifests/menu-background-classic-20261225-v1.json) · `project_menu_background.project(parent, metadata)`.
  - Pages 9080–9085 (PVRZ, atlas ×2 et ×4) et six lignes de `ui-review-atlases.txt` ; `GUIBG.MOS` et `UI.MENU` inchangés. Les 19 fichiers du ZIP sont identiques à ceux posés sur Steam et vus par l'utilisateur (2026-12-24).
  - Images sur G: seulement, hors Git : ne pas supprimer [`background-classic-20261224-v1`](../../../../interface/menus-options-bg2ee/background-classic-20261224-v1/manifest.json)`/runtime/`.
- **EEex 1.2.0 et 1.3.1 acceptés** · [candidat](../../manifests/eeex-131-20261225-v1.json) · `project_eeex_131.project(parent, metadata)`. Contient et remplace le lot « message clair » ([candidat](../../manifests/eeex-version-message-20261224-v1.json), jamais intégré).
  - Installeur : garde la version présente, sans mélange (tous les fichiers d'une même version) ; pose toujours la 1.2.0 lui-même. EEex mis à jour après BG2 HD est reconnu. Réparation : seulement avec l'installeur de la version présente. Toute autre version : refus sans écriture, avec la marche à suivre en 12 langues. [Contrat](../DEPENDENCY_BOOTSTRAP.md#etats-eeex).
  - Moteur : attente 60 FPS trouvée par signature, nouvelle DLL `F069E829…` ; [détail](../../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-131-compat.md).
  - 16 membres : `Install-BG2HD.ps1`, `bg2hd-steam.ps1`, `bg2hd-locales.txt`, les deux GUI, la DLL et les manifestes qui l'épinglent, les deux contrats EEex. Source `release-inputs/installer-eeex-131-20261225-v1/`, base du prochain lot installeur.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_eeex_131.py --game <copie BG2EE> --eeex <EEex-v1.2.0.exe> --eeex-131 <EEex-v1.3.1.exe> --work <nouveau dossier, même disque>` (30 s) : socle posé et retiré par WeiDU avec chaque version, mise à jour d'EEex sous BG2 HD puis retour en 1.2.0, `keep-eeex` et `full-vanilla`, mélange et autre version refusés. Passé avec le **vrai** installeur officiel 1.3.1 (2026-12-25 ; les huit binaires posés ont les empreintes du contrat) ; sans `--eeex-131`, cette version est simulée. Sept cas de `test_uninstall_later_mods.py` rejoués avec les nouveaux scripts. Fenêtre capturée en anglais.
  - EEex 1.3.1 : corrige un échec de lancement d'InfinityLoader sur certains PC ; scripts d'infobulles et `InfinityLoader.ini` identiques à la 1.2.0. Origine : joueur bloqué avec la 1.3.1 (2026-12-24).
  - Parcours automatique complet avec 1.3.1 puis 1.2.0 : aucun défaut dû au lot. Changement d'EEex 1.3.1 → 1.2.0 sous BG2 HD complet : 627/627 composants remis par WeiDU en 6 min.

## r8 · retrait de BG2 HD sous d'autres mods · 2026-12-24

- Parent r7. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r8_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 319 989 386 o, SHA-256 `3CA09425DFAFE0D1354F3C26FBEE71FD73C406608798080C4D6FD76952146A2E`, 24 617 membres.
- 14 fichiers changés, plus `checksums.sha256` : trois scripts, les deux GUI, manifestes et notices. Aucun changement dans le jeu.
- Phase 6B et `--verify` réussis ; 24 616 fichiers relus dans le ZIP et comparés à `checksums.sha256` ; `test_eeex_auto_install.py --zip <zip r8>` et `test_uninstall_later_mods.py` réussis.
- Copie `R7Avant`, fichiers du ZIP r8 posés sur un vrai blocage de la r7 : réinstallation complète code 0 (312 s) ; Ascension remis après BG2 HD ; retour au jeu d'origine code 0 (189 s), 15 dialogues intacts, LeUI et Ascension présents, `Baldur.exe` d'origine. Journaux `r8-rejeu/`. Jeu non lancé.
- Defender : aucune menace dans les scripts et exécutables de l'installeur. VirusTotal à faire. Bloc `defender` du reçu hérité de la r1.
- Pas de copie sur H:.

### Lot livré

- **Retrait de BG2 HD sous un mod installé après** · [UNINSTALL-MOD-001](../../../../pipeline/PROBLEMES_A_RESOUDRE.md#uninstall-mod-001--retrait-de-bg2-hd-sous-un-mod-installé-après) · [candidat](../../manifests/uninstall-later-mods-20261224-v1.json) · `project_uninstall_later_mods.project(parent, metadata)`.
  - Trois scripts et la GUI qui les épingle, source `release-inputs/installer-uninstall-20261224-v1/gui`. [Essais réels du lot](../PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).

## r7 · cascades d'AR2300 et puce graphique · 2026-12-24

- Parent r6. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r7_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 319 988 153 o, SHA-256 `7CFB6BF105A492AFFCF5FC4DA7EBD80E939CAD37971A1DEA0CD87D6BB9037877`, 24 617 membres.
- Phase 6B et `--verify` réussis ; 24 616 fichiers relus dans le ZIP et comparés à `checksums.sha256` ; `test_eeex_auto_install.py --zip <zip r7>` (vrai EEex, jeu 2.7.3.0) et tests des cinq lots réussis. Installé sur Steam par l'utilisateur : « fonctionnelle » (2026-12-24) ; octets installés conformes au ZIP, hors `payload/` ; préférence GPU posée.
- Parcours automatique complet, un passage, 2026-12-24 : X01–X05, six modules et 15 branches OK en 352,8 s ; comparateur contre `suite-all-02` et `-03` de la r3 : 0 échec, 0 avertissement nouveau, 0 événement HD perdu. 79 captures lues, aucune anomalie ; trois captures de menus prises une étape trop tard. Copie `backups/compat-tests/r3-mods/R7/`, preuves `suite-all-r7-01/`. Non couverts : cascades d'AR2300, BP-BGT Worldmap, portable à deux puces.
- Première fabrication refusée par `--verify` : `components.json` réécrit à l'identique, pris pour un changement manquant. Contrôle corrigé, contenu du ZIP inchangé.
- Defender : aucune menace dans le lot installeur. VirusTotal à faire : [points ouverts](../PROCHAINE_RELEASE.md#avant-publication). Bloc `defender` du reçu hérité de la r1.
- Pas de copie sur H:.

### Lots livrés

- **AR2300 · deux cascades personnalisées** (composant 3039) · validées sur Steam dev le 2026-12-24 : [gauche](../../../../maps/AR2300/qa/ar2300-fall1-video-20261224-v2.json), [droite](../../../../maps/AR2300/qa/ar2300-fall2-video-20261224-v2.json).
  - Contenu : `FALL1A`, `FALL1B`, `FALL2` refaits ; `FALLA1`, `FALLA2` masqués. 8 fichiers, dont 4 BAM nouveaux et `FALL2.BAM` remplacé. Aucun changement de DLL.
  - [Candidat épinglé](../../manifests/ar2300-cascades-release-candidate.json) · fichiers figés dans `release-inputs/ar2300-cascades-20261224-v1/` (hors Git, G: seulement). Ne pas recopier le pack Steam dev.
  - Intégration : faite dans `prepare_final_r7_area_x2.py`.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_ar2300_cascades.py` (projection sur le ZIP r6). 386 images relues par le lecteur C++ du moteur, pixels visibles identiques à Steam dev.
  - **Piège** : le moteur ignore un `.grouped` de plus de 128 Mio ; toutes les animations HD de la zone disparaissent. Pack brut 214 Mio, ramené à 127,1. Toute autre cascade ajoutée à AR2300 dépassera : relever `kMaxGroupedBytes` dans la DLL ou réduire le pack.
  - À voir en jeu sur le ZIP : les deux cascades (Steam dev lit des images séparées, pas le `.grouped`). Une sauvegarde où `FALL2` a été éteinte la garde éteinte : `C:Eval('AmbientActivate("FALL2",1)')`.
- **Carte du monde d'un mod conservée** (composant 120) · corrige [WORLDMAP-MOD-001](../../../../pipeline/PROBLEMES_A_RESOUDRE.md#worldmap-mod-001--image-hd-posée-sur-la-carte-dun-mod), demande utilisateur du 2026-12-24.
  - Règle TP2 : `WORLDMAP.MOS` n'est pas posée si une carte dessinée avec `WORLDMAP`, dans `WORLDMAP.WMP` ou `WORLDM25.WMP`, n'est pas en 1470 × 700. Exclusion EET gardée. Image absente des contrôles de réinstallation ; ni script, ni GUI, ni DLL modifiés.
  - [Candidat](../../manifests/worldmap-mod-20261224-v1.json) · `project_worldmap_mod.project(parent, metadata)`, déjà appelé par le générateur r7.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_worldmap_mod.py` (WeiDU du ZIP r6, 7 cas, pose, réinstallation, retrait) ; copie `Worldmap` dans l'ordre mod → EEex → BG2 HD, composant 120 corrigé réinstallé : carte, voyage et carte de Throne of Bhaal corrects (`mod-then-r7fix-01`).
  - Limite : BG2 HD installé avant le mod, puis composant 120 réinstallé sans retirer le mod : non essayé en jeu.
- **Shaders `fpSEAM` et `fpTone` en ASCII** (moteur) · rapport bêta `f6dc531242294473af8f70fabc503b7f`, [TERRAIN-INTEL-001](../../../../pipeline/PROBLEMES_A_RESOUDRE.md#terrain-intel-001--terrain-découpé-en-rectangles-sur-puce-intel) · demande utilisateur du 2026-12-24.
  - Contenu : 9 tirets longs remplacés par `-` dans les commentaires, code identique. Seuls shaders non ASCII des 8 de la r6 ; aucun autre dans la DLL.
  - [Candidat](../../manifests/shader-ascii-20261224-v1.json) · `project_shader_ascii.project(parent, metadata)`, appelé par le générateur r7, qui refuse aussi tout `.glsl` non ASCII. Réutiliser `require_ascii` dans le générateur suivant.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_shader_ascii_projection.py` (ZIP r6) et `python -m unittest pipeline.tests.test_shader_ascii` (sources). Même correction jouée en AR0700 sur RTX avec la paire r15, pas avec celle de la r7.
  - **Ne corrige pas le terrain découpé sur Intel** (retour du joueur, 2026-12-24). Lot gardé comme simple mise en conformité GLSL.
- **Shaders `fpDraw`, `fpSprite`, `fpSELECT` conformes GLSL 1.10** (moteur) · demande utilisateur du 2026-12-24.
  - Défaut, présent en r6 : tableau passé en paramètre de fonction, permis à partir de GLSL 1.20 ; le moteur compile sans `#version`. Mesa 20.0.6 refuse les trois shaders : interface blanchâtre, personnages invisibles, terrain intact. NVIDIA tolère. Aucun rapport de joueur connu.
  - Contenu : tableau `region` global, même calcul. Source : `assets/shader-suite/creature-hd-common.glsl`, sorties par `build_shader_suite.py --run`. Aucun changement de DLL.
  - [Candidat](../../manifests/shader-glsl110-20261224-v1.json) · `project_shader_glsl110.project(parent, metadata)`, appelé par le générateur r7.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_shader_glsl110_projection.py` (ZIP r6) et `python -m unittest pipeline.tests.test_shader_glsl110` (sources). Octets joués en AR0700 avec le moteur r15 : normal sous Mesa et RTX, `backups/compat-tests/r3-mods/IntelGPU/{mesa,nvidia}-r15-conforme/`. Pas joués avec le moteur r7.
  - À voir en jeu sur le ZIP : contours de sélection des personnages, seul calcul touché.
- **Puce graphique rapide demandée à Windows** (installeur) · contourne [TERRAIN-INTEL-001](../../../../pipeline/PROBLEMES_A_RESOUDRE.md#terrain-intel-001--terrain-découpé-en-rectangles-sur-puce-intel) sur les portables à deux puces · demande utilisateur du 2026-12-24.
  - Pose : `HKCU\Software\Microsoft\DirectX\UserGpuPreferences`, nom `<jeu>\BaldurReal.exe`, valeur `GpuPreference=2;`. Un choix existant est gardé, même « Laisser Windows décider » (`0`). Un échec donne un avertissement, sans arrêter l'installation.
  - Retrait : seulement si la valeur est encore la nôtre (`gpu_preference` dans `bg2hd/state/steam-launcher.json`).
  - Source : [`installer-gpu-20261224-v1/gui`](../../release-inputs/installer-gpu-20261224-v1/gui/build.ps1), copie d'`installer-eet-20261224-v1` ; seul `bg2hd-steam.ps1` change, GUI recompilée car elle épingle les scripts. `bg2hd/tools/` n'est pas la source livrée.
  - [Candidat](../../manifests/gpu-preference-20261224-v1.json) · `project_gpu_preference.project(parent, metadata)`, appelé par le générateur r7. Ligne « Puce graphique Intel » ajoutée à `KNOWN_ISSUES.md`.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_gpu_preference.py` (script livré, mini copie du jeu : pose, réinstallation, retrait, choix du joueur, registre refusé).
  - Non vérifié : effet réel sur un portable à deux puces. Essai par le joueur du rapport, s'il accepte : **retirer d'abord son réglage manuel**, puis installer.

## r6 · compatibilité EET · 2026-12-24

- Parent r5. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r6_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 301 625 089 o, SHA-256 `7F7EB04EB3D0F408E46438ED30B87658BA804B642BB7DAA45C011858F48F175E`, 24 613 membres.
- 15 membres changés, hors `checksums.sha256` : TP2, trois scripts, GUI, notices et manifestes ; contenu du jeu repris octet pour octet.
- Phase 6B, `--verify`, `test_eet_compatibility.py` et `test_eeex_auto_install.py --zip <zip r6>` réussis. ZIP r6 lui-même non installé, ni sur Steam ni sur EET.
- Defender : aucune menace dans les sources et binaires du lot. **À faire avant publication** : VirusTotal sur la nouvelle GUI et les trois scripts. Le bloc `defender` du reçu est hérité de la r1.
- Pas de copie sur H:.

### EET · Enhanced Edition Trilogy

- Symptômes, r5 sur EET 15.0 : tous les composants refusés (`GAME_IS ~bg2ee~`). En forçant : carte du monde de BG2EE sans les lieux d'EET, écrans de chapitre SoD remplacés par ceux de BG1, emblèmes de campagne décalés, carré noir sur l'emblème SoD, films jour/nuit posés sur les films vides d'EET.
- Correctif, sur EET seulement : 16 images d'EET conservées (`BIGLOGO`, `GUICHP0B`–`6B`, `GUIDRM2`–`7`, `ULGOTHST`, `WORLDMAP`), `fpYUV.glsl` d'EET conservé (transparence des films), films HD posés sous `daynite_.wbm` / `niteday_.wbm`, profil lu et créé dans `Baldur's Gate - Enhanced Edition Trilogy`.
- Corrigé pour tous : langue des composants choisie malgré `lang_dir` en minuscules (WeiDU) ; auparavant, anglais.
- Détection : `GAME_IS ~eet~` dans le TP2, `override/EET.flag` dans les scripts.
- Source : [`installer-eet-20261224-v1/gui`](../../release-inputs/installer-eet-20261224-v1/gui/build.ps1), copie modifiée d'`installer-eeex-auto-20261223-v1` ; GUI recompilée car elle épingle les scripts. [Empreintes](../../manifests/eet-compatibility-20261224-v1.json).
- Intégration : `project_eet_compatibility.project(parent, metadata)` appelé par `prepare_final_r6_area_x2.py`.
- Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_eet_compatibility.py` (WeiDU et scripts réels ; BG2EE identique à la r5, EET, réinstallation, retrait). Copie réelle EET + EET_end + EEex : retrait complet (13 136 fichiers `override` présents aux tailles d'origine, `chitin.key` identique), installation des 627 composants par `Install-BG2HD.ps1`, code 0, relance sans réinstallation.
- En jeu sur EET : titres, cartes du monde BG1 et Amn, chapitres SoD, zones BG2 HD, films jour/nuit, repos ; essais de l'utilisateur « ok » (2026-12-24, avant ce lot, mêmes fichiers posés à la main).
- Ordre : EET, mods, EET_end, EEex, BG2 HD. Cartes BG1 et SoD en images d'origine.
- Cycle express sur la copie EET, fichiers du lot, 2026-12-24 (`G:/AI/EET_Test/protocole/`, hors dépôt : pilote adapté au menu et au chapitre 13, `Q-PROM-2` convertie) : X01–X05 et six modules OK en 104 s ; comparateur contre le témoin r3 : aucune étape perdue, aucun avertissement nouveau, aucun événement HD absent. Branches OK : `gate`, `worldmap`, `basin`, `adalon`, `shipwreck`, `pit`, `vines`, `eyes`, `carston`, `spellhold`.
- **À rejouer** : `lakebridge` (pas de transition HD du pont AR0204 en 25 s) et `dungeon` (Imoen encore dans le groupe à la fin). L'utilisateur se servait du clavier et de la souris pendant le passage ; cause non prouvée. Non joués : `tob` (interrompu), `warrior`, `wards`. r6 fabriquée sans les rejouer, décision utilisateur.
- Non testé : fenêtres graphiques, installation d'EEex par BG2 HD sur EET, autres mods sur EET, transitions entre campagnes, retour vanilla complet.

## r5 · installation automatique d'EEex · 2026-12-23

- Parent r4. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r5_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 301 624 311 o, SHA-256 `FDE0228B848EAB45C15A86DC4A272E4FF2170E4D903DA4581E6E80BFCAC0201B`, 24 613 membres.
- 14 membres changés, hors `checksums.sha256`, tous côté installateur et notices ; contenu du jeu repris octet pour octet.
- Defender (signatures 1.467.135.0) : aucune menace dans les sources et binaires du lot. VirusTotal : GUI 0/70, `Install-BG2HD.ps1` 0/61 ([détail](../NEXUS_VIRUS_SCAN.md)). Le bloc `defender` du reçu est hérité de la r1 et ne couvre pas ces fichiers.
- Pas de copie sur H:. Mise à jour r4 → r5 non testée.

### Installation automatique d'EEex

- Origine : joueurs coréens bloqués à l'étape EEex (café Naver D&D Realm Next, fil 131608). La langue seule ne bloque pas : `ko_KR`, dossier coréen et console 949 réussissent. Cause individuelle non prouvée sans journaux ; la r15 publique refuse aussi le journal de WeiDU 251, corrigé depuis la r3.
- Défauts traités : questions d'EEex non décrites (langue du mod, langue du jeu, readme en boucle), mauvais dossier, « installation partielle » sans détail, erreurs en français seulement, copie locale renommée « (1) » refusée.
- Comportement : [contrat](../DEPENDENCY_BOOTSTRAP.md). Réparation refusée si un mod suit EEex dans `WeiDU.log` (WeiDU le réinstallerait) ou si un fichier présent vient d'une autre version.
- Corrigé en plus : titres « Complète / Personnalisée » figés dans la langue de Windows.
- Source : [`installer-eeex-auto-20261223-v1/gui`](../../release-inputs/installer-eeex-auto-20261223-v1/gui/build.ps1), copie modifiée d'`installer-1.0.0-r3`. [Empreintes](../../manifests/eeex-auto-install-20261223-v1.json).
- Intégration : `project_eeex_auto_install.project(parent, metadata)` appelé par `prepare_final_r5_area_x2.py`.
- Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_eeex_auto_install.py --game <copie BG2EE> --eeex <EEex-v1.2.0.exe> --work <nouveau dossier, même disque> [--zip <zip r5>]` : vrai EEex, `en_US` / `ko_KR` / `fr_FR`, réparations, refus, échecs. Fenêtres d'installation et de désinstallation capturées en coréen.
- Steam réel, 2026-12-24 : EEex posé par la r5, composants 0 et 1 inscrits, 8 fichiers conformes, dossier temporaire supprimé. Sur mini-copies, 281 fichiers identiques entre installation manuelle « Minimal » et automatique, hors journaux.
- Modules EEex optionnels (2 à 7) : à installer avec EEex **avant** BG2 HD, qui n'y touche pas ; la réparation les conserve. Après BG2 HD, les ajouter un par un : le menu « Full » réinstalle 0 et 1, donc tous les mods suivants, BG2 HD compris.
- **À faire** : relecture native des nouveaux textes ; consigne sur les modules dans la notice et la page du mod ; avant publication, demander l'accord de Nexus pour le téléchargement d'EEex ([règle](https://help.nexusmods.com/article/28-file-submission-guidelines) : interdit sauf nécessité, code source à fournir). Reportés par l'utilisateur.

## r4 · trois lots de compatibilité · 2026-12-23

- Parent r3. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r4_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 301 615 877 o, SHA-256 `7D60E740C405F49036D4151162BBDBEAFDE560A6D1A0802073D35B7E536714A2`, 24 613 membres.
- 16 membres changés ou ajoutés, hors `checksums.sha256` ; tous les autres repris octet pour octet.
- Lots : [OH5000 avec EE Fixpack](#oh5000-et-ee-fixpack), [LeUI](#interface-leui), [Ascension](#spsumgte-et-ascension). `KNOWN_ISSUES.md` : ordre Fixpack / BGGO, boucliers d'Item Revisions.
- **Installation propre uniquement**, décision utilisateur : rien n'est publié depuis l'alpha, aucune mise à jour r3 → r4 à gérer. Les notes de mise à jour des lots ci-dessous sont sans objet.
- Hors jeu : tests des trois lots, Phase 6B, `--verify`. **À faire** : installation propre complète, un cycle, puis Fixpack → r4, LeUI → r4, r4 → Ascension. Pas de copie sur H:.

### OH5000 et EE Fixpack

- Symptôme : Fixpack → EEex → r3, Cœur Radieux du mariage entièrement brouillé. Fixpack donne à `OH5000.WED` l'ordre de tuiles d'AR0903 ; le TIS HD d'OH5000 suit l'ordre d'origine.
- Correctif : [`oh5000-fixpack.tph`](../../release-inputs/oh5000-fixpack-20261223-v1/oh5000-fixpack.tph), inclus à la fin du composant 2340. Si les 1073 cellules du WED actif sont dans l'ordre 0…1072, pose `AR0903.TIS` et ses 16 pages sous les noms OH5000. Tout autre plan garde le TIS OH5000. Aucun nouveau payload.
- Intégration : `project_oh5000_fixpack.project(parent, metadata)` dans le futur générateur r4 ; ajoute le TPH et la ligne `INCLUDE` du TP2. [Empreintes](../../manifests/oh5000-fixpack-20261223-v1.json).
- Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_oh5000_fixpack.py` (WeiDU 251 du ZIP r3 ; plans original, Fixpack, étranger ; installation, réinstallation, retrait). En jeu sur clone Fixpack → r3 : zone, carte locale, retour, identiques au témoin.
- **Mise à jour r3 → r4 non couverte** : l'installateur ne réinstalle pas 2340 déjà présent. Joueur touché : retirer puis réinstaller BG2 HD, ou `--force-install-list 2340`. Ne pas épingler OH5000 dans `refresh_components` : deux résultats valides, l'épingle unique ferait échouer l'installation avec Fixpack.
- Note de version à prévoir : installer Fixpack **avant** BG2 HD.

### Interface LeUI

- Symptôme 1 : LeUI → r3, médaillons des campagnes et icônes du HUD décalés ; 65 BAM/MOS de mêmes noms, ordre d'images différent.
- Symptôme 2, **présent dans la r3 livrée, tout ordre plaçant LeUI après** : 22 de ces fichiers sont épinglés dans `refresh_components` (composant 120). À chaque relance de `Install-BG2HD.ps1`, l'empreinte diffère → réinstallation du 120 → LeUI reposé → `Actualisation du composant 120 echouee`.
- Correctif : [`leui-interface.tph`](../../release-inputs/leui-interface-20261223-v1/leui-interface.tph) reconnaît le `UI.MENU` de LeUI (`frame lua 'getBigLogo()'`). Les 65 copies passent sous `ACTION_IF NOT bg2hd_leui_interface`. Les 22 empreintes quittent `runtime-compatibility.json` ; les autres du composant 120 restent. `Install-BG2HD.ps1` et GUI inchangés.
- Intégration : `project_leui_interface.project(parent, metadata)`, combinable avec `project_oh5000_fixpack` dans les deux sens. [Fichiers et empreintes](../../manifests/leui-interface-20261223-v1.json).
- Limite : une future release qui ne changerait que ces 22 fichiers ne serait plus détectée par eux ; épingler alors un autre fichier du même lot.
- Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_leui_interface.py` (WeiDU 251, menus original et LeUI, installation, réinstallation, retrait, combinaison avec OH5000). Clones réels : 326/326 fichiers LeUI conservés dans les deux ordres, fichiers `override` présents identiques en liste et en taille hors sonde ; fonction `Test-BG2HDAssetHashes` de la r3 : échec avant, succès après. En jeu, LeUI → r3 : `title-fix-01`, `ui-fix-01` corrects. **Non joué : `Install-BG2HD.ps1` complet** avec LeUI.
- Mise à jour depuis la r3 : 120 déjà posé après LeUI n'est pas réinstallé ; réinstaller LeUI, ou `--force-install-list 120`.

### SPSUMGTE et Ascension

- Symptôme : r3 → Ascension 2.1.0, composant 0 refusé. `make_blank_bam_copy` attend un BAM compressé ; celui du jeu l'est (`BAMC`), le nôtre non.
- Origine : les générateurs d'effets écrivent tous `BAM V1` à images brutes ; aucun des 714 BAM de la r3 n'est en `BAMC`. Format valide pour le jeu, aucune raison consignée. Défaut dans Ascension, qui ne traite pas ce cas.
- Correctif : [`build_ascension_spsumgte.py`](../../tools/build_ascension_spsumgte.py) réécrit ce seul fichier en images RLE dans `BAMC`. RLE nécessaire : Ascension redirige la table RLE vers une seule valeur pour vider sa copie `FINBLANK`. Pixels, centres, cycles et palette identiques ; 1 835 709 → 522 146 octets.
- Intégration : `project_ascension_spsumgte.project(parent, metadata)`, combinable avec les deux autres lots. Actualise le BAM, le manifeste des effets et quatre manifestes. [Empreintes](../../manifests/ascension-spsumgte-20261223-v1.json).
- Mise à jour depuis la r3 : `iee-assets/effects/manifest.json` change et il est épinglé dans `refresh_components` ; le composant 4100 doit donc être réinstallé. Non joué avec `Install-BG2HD.ps1`.
- Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_ascension_spsumgte.py`. En jeu : porte identique avant/après, toujours HD (`gate-old-02`, `gate-new`) ; Ascension 0, 1300, 1400 installés après, code 0, `FINBLANK` vide, début de Throne of Bhaal correct.
- Autres mods lisant un BAM HD à l'installation : non recensés. Ne pas convertir les 713 autres sans cas concret.
- Gain de taille d'une conversion générale, mesuré sur le ZIP r3 (19,3 Go) : 670 `BAM V1` = 176,6 Mo bruts, 44,2 Mo dans le ZIP, 42,7 Mo en `BAMC` zlib 9 (images brutes, sans RLE). Soit ~1,5 Mo au téléchargement, ~134 Mo par copie installée (`payload` et `override`). Les 44 autres sont des `BAM V2`, non concernés. Poids réel du ZIP : `registry` 7,2 Go, `pvrz` 6,8 Go, `bin` 1,7 Go.
- Sans rapport avec UPX, qui compressait l'exécutable WeiDU ([suivi antivirus](../NEXUS_ANTIVIRUS_REMEDIATION.md)) : `BAMC` est une donnée de jeu en zlib. Fichier non soumis à VirusTotal.

## r3 · blocage EEex de la r2 corrigé · 2026-12-23

- Parent r2. `python -B releases/BG2-HD-Upscale/tools/prepare_final_r3_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 301 738 779 o, SHA-256 `8A32FABF3C086414F0B7C0373039FDA181313BBAE9B7837BE177D3F39BA664EB`, 24 611 membres.
- Symptôme r2 : `EEex n est pas compatible apres son installeur : partial`. Cause : WeiDU 251 (`setup-bg2hd.exe`) met à jour `setup-EEex.exe` (auto-update WeiDU, plus récent dans le dossier) et journalise `EEEX\EEEX.TP2` ; WeiDU 249 écrivait `EEEX/EEEX.TP2`. Regex limitées à `/` dans `Install-BG2HD.ps1` (`Get-WeiDUComponentCount`) et `bg2hd-steam.ps1` (`Assert-Base`, `Test-EEexComponentInstalled`) → `[/\\]`. Tout nouveau parseur de `WeiDU.log` doit accepter les deux séparateurs.
- `BG2HD-ContentWorker.ps1` : en-tête descriptif, comparaison directe au lieu de Base64 ; faux positif Microsoft levé. GUI recompilée (empreintes des scripts embarquées). Sources r3 : `release-inputs/installer-1.0.0-r3/`.
- Copies plus anciennes non alignées, ne pas en repartir : `bg2hd/tools/Install-BG2HD.ps1`, `bg2hd/tools/bg2hd-steam.ps1`, `interface/menus-options-bg2ee/bg2hd-options/BG2HD-ContentWorker.ps1`.
- Vérifié sur copie isolée (`Baldur.exe` officiel, EEex 1.2.0 via son `setup-EEex.exe`, mise à jour WeiDU reproduite) : r2 `partial`, r3 `compatible` ; installation complète 627/627 par `Invoke-BG2HDGui.ps1` ; cinématiques off/on ; retrait `full-vanilla` (`Baldur.exe`, `chitin.key` d’origine). GUI du ZIP ouverte, Defender 0.
- Steam propre : installation et fonctionnement validés par l’utilisateur le 2026-12-23, sans détail par fonction. **Sans test explicite** : mise à jour r1 → r3, retrait `keep-eeex`, cinématiques depuis le menu en jeu.

## r2 · binaires sans détection antivirus · 2026-12-23

- Parent r1. Générateur `python -B releases/BG2-HD-Upscale/tools/prepare_final_r2_area_x2.py` (`--plan`, `--build`, `--verify <zip>`). 19 301 738 419 o, SHA-256 `924AD1FEFA6289FFD24A1B0B345673E232E4AAEF448426E9F1D922AEA1E65FDA`, 24 611 membres.
- Remplacés : 2 GUI (v5), splash v3, DLL/menu/Lua options, `setup-bg2hd.exe` (WeiDU 251 `204EA856…`, source 291 fichiers sous `sources/weidu-251.00/`), `Install-BG2HD.ps1`. Ajoutés : `Install-BG2HD.cmd`, `Uninstall-BG2HD.cmd`, `Invoke-BG2HDGui.ps1`, `BG2HD.ico`, `BG2HD-Installer.png`. Retirés : les 2 EXE en mode texte. Pins et documents alignés. [Candidats et SHA](../../release-inputs/antivirus-candidates-20261223/README.md).
- Comparaison CRC r1/r2 : aucun membre `bg2hd/payload/`, `bg2hd/renderer/` ni `bg2hd.tp2` modifié.
- Décision utilisateur : icône du projet pour le splash. `BG2EE-icone-HD-remaster.ico` écartée : [essais v4–v6](../NEXUS_ANTIVIRUS_REMEDIATION.md#essai-isolé--splash-simplifié-2026-12-23).
- Hors jeu : Phase 6B, Defender 0, deux GUI extraites du ZIP ouvertes, `tests/test_map_script_reinstall.py` avec WeiDU 251 (4/4 cartes).
- **À qualifier sur vrai jeu avant diffusion** : installation, mise à jour r1 → r2, réinstallation, lancement Steam avec bannière, menu options et cinématiques, désinstallation (deux modes).
- `Copy-BG2HD-LicenseFiles.ps1` (assemblage complet depuis les sources) vise encore WeiDU 249 ; sans effet sur la projection r2, à adapter avant un futur assemblage complet.

## Historique · quatre lots r16 intégrés dans r1

- **Moteur** · rendu 60 FPS / simulation 30 Hz, synchronisation QPC de l'interpolation déjà présente, préchargement sprites/équipements/atlas UI, délai des infobulles, migration EEex.
- **Interface** · boutons de création de personnage ×4, 89 images, composant 120.
- **Installateur** · correctif de réinstallation WeiDU AR2100, AR1504, AR1512, AR3021.
- **Eau** · paire GLSL compatible PC pro, intégration globale.

Hérité de r15 : 331 créatures interpolées à 30 i/s, déplacement des projectiles lissé, options HD/interpolation séparées, corrections multiparties et autres lots des anciennes révisions.

À chaque nouvelle archive fabriquée : reporter son reçu comme nouvelle base, retirer du delta les lots effectivement intégrés, garder les détails datés en historique. Les adaptations de version finale et la qualification du paquet sont suivies séparément.

## r16 · fluidité moteur et création de personnage · QA Steam dev acceptée le 2026-12-22

- Parent : r15 x2 splash. [Projection r16 v4 épinglée](../../manifests/beta.2-r16-projection-candidate-v4.json) remplace le [plan v3](../../manifests/beta.2-r16-projection-candidate-v3.json) et intègre les correctifs WeiDU et eau ci-dessous. Source moteur `7f5620d1475d6141895d8d13d2c86f8e9b1cb68e`, DLL `CF386A231D4EEA236B087CE28EB72B9C646C1BA94060397F67E9BC9F6B38A00D` dans `release-inputs/renderer/beta.2-r16-60fps/` (3 173 376 o).
- Rendu fixe 60 FPS, simulation 30 Hz, nouvelle synchronisation QPC de l'interpolation personnages/équipements déjà livrée en r15, préchargement MDR1 et poses/armes proches de la caméra, atlas UI anticipés, attente Windows haute résolution dans EEex. Correctif infobulles natif (500 ms, mesuré 516,2 ms). [Détails et QA](../../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-60fps-beta.md).
- `M_IEEE.lua` r16 projeté depuis `engine/InfinityLoader/patches/BG2HD_Renderer60fps.lua` ; applique la cadence aux options EEex en mémoire, y compris les anciens profils à 30 FPS, garde sauvegarde vanilla et préférences persistantes. `bg2hd-renderer.ps1` publie le helper Lua et génère la substitution d'une ligne à partir de la copie officielle EEex 1.2.0 vérifiée SHA-256 ; journal et restauration du script d'origine, refus des modifications externes.
- **UI 120** : boutons et contrôles de création de personnage, 12 BAM / 89 images SeedVR2 7B ×4 LAB, atlas MOS7077, 15 fichiers (13 ajouts + 2 remplacements), +16 996 112 o. [Candidat](../../manifests/ui-chargen-buttons-20261222-release-candidate.json) · [QA et recette](../../../../interface/gameplay-hud-bg2ee/BOUTONS_CHARGEN_20261222.md). Le projecteur intègre les COPY, le contenu et les empreintes d'actualisation du composant 120 ; données source 7B épinglées.
- Projection v4 : 41 membres réécrits/ajoutés, 24 090 membres prévus, 24 385 entrées contenu. DLL, helper, initialisation, outil installateur et pins alignés (rapporteur, Carte, paire GLSL compatible, contrat eau, quatre patches WeiDU). Renderer manifesté 9 596 293 o ; aucun cache de carte 1,3 Gio. Les 15 fichiers UI et leurs routes/pins ont été vérifiés en mémoire sur r15.
- Générateur historique : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_r16_area_x2.py --plan` ; `--stage <dossier>` extrait les fixtures renderer r15/r16 et le delta UI. Projection réutilisée par `tools/prepare_final_r1_area_x2.py` pour fabriquer 1.0.0 r1.
- Vérification hors jeu : `iee_tests` passé ; projection vérifiée ; `Test-BG2HD-R16RendererMigration.ps1 -StageRoot <dossier> -OfficialEEexPatch <EEex/copy/EEex_scripts/EEex_UncapFPS_Patch.lua>` : installation neuve, migration r15→r16, idempotence, retrait et conflit externe passés. La validation ingame porte sur Steam dev ; validation de l'installeur complet, archive et publication en attente.

## Eau AR0703 · retour PC pro · 2026-12-22

- Rapport bêta `41071b12efb94afda4e2d67828aa5ff2` : flashs noirs du temple d'Ilmater reproduits sur portable r16 au PC pro, absents sur PC perso. Phase native seule et q0,10 insuffisants. La paire shader historique du 26/11, effet + Route 2 actifs, force 1,00, restaure une eau jugée belle et sans flash par l'utilisateur.
- [Résultats et source exacte de la paire testée](../../../../pipeline/water/requests/ilmater-water-compatibility-20261222-v1/README.md). Qualification acquise AR0703 sur PC pro, trois autres cartes d'eau et AR0900. AR0408 partage le chemin de rendu ; non attestée individuellement dans ce rapport. Décision utilisateur : valider et intégrer globalement la paire compatible.
- Sources canoniques `engine/InfinityEngine-Enhancer/source-patchee/assets/override/fpSEAM.glsl` et `fpTone.glsl` alignées. Projection r16 v4 intègre automatiquement `fpSEAM` `F7D8CF21…9854F` + `fpTone` `648099ED…E116D` avec SHA-256, tailles, `renderer-bundle`, `runtime-compatibility` et `release-reconciliation` cohérents. Conserver la DLL r16 et les q par identité. `prepare_beta2_r16_area_x2.py --plan` doit correspondre à v4 ; pour une autre voie de reconstruction, reprendre exactement cette paire à partir des sources épinglées, sans récupérer les shaders v5 du parent r15.
- Test de projection v4 et `tools/Test-BG2HD-R16RendererMigration.ps1` passés sur fixture isolée : empreintes v5 vérifiées chez le parent r15, empreintes compatibles après upgrade et installation neuve, réinstallation idempotente et retrait vérifiés pour les deux GLSL.

## Hotfix WeiDU · réinstallation de quatre cartes · 2026-12-22

- Rapport anonyme `8e0048b8a78f40d3b5be8f58d3c7a1d5` : composant 2650 absent de WeiDU.log, 114 fichiers déjà présents, `AR2100.BCS` 16 622 o (HD), échec de la recherche du bloc natif. AR1504/3290, AR1512/3370 et AR3021/3960 présentaient le même défaut de réapplication.
- [Candidat et empreintes](../../manifests/map-script-reinstall-20261222-v1.json) · sources `release-inputs/map-script-reinstall-20261222-v1/`. Les quatre TPH acceptent l'état natif et l'état déjà traité ; cas ambigus refusés. Résultats BCS vanilla→HD SHA-256 inchangés. Sources historiques conservées pour les anciens manifestes.
- Test réel WeiDU 249, fixture isolée : `python -B releases/BG2-HD-Upscale/tests/test_map_script_reinstall.py` (4/4 : installation, réinstallation, retrait, reprise script HD orphelin et rejet conflit). La reprise préserve l'état de départ ; le retrait d'une installation réparée ne supprime pas les fichiers HD orphelins antérieurs.
- ZIP autonome r15 : `dist-local/0.1.0-beta.2/hotfixes/BG2HD-beta.2-r15-map-script-reinstall-v1.zip` (3 332 o, SHA-256 `F7827EE5D3567AC9064000C69F4E4BE1F9335B6ABC4154AD9553AB1254DA57BF`). Extraire à la racine du jeu fermé, remplacer les quatre TPH puis relancer l'installation des cartes manquantes. Archive r15 complète intacte.
- Reconstruction finale : `prepare_beta2_r16_area_x2.py` appelle `project_map_script_reinstall.py` ; `--plan` doit correspondre à la v4 et inclure les quatre TPH corrigés + quatre manifestes de scène actualisés dans le paquet. Pour une autre voie de reconstruction, appliquer le même projecteur au parent contenant les anciens TPH avant génération des checksums. Ne pas reprendre les quatre TPH historiques seuls.

## Parent r15 · dernier ZIP bêta (historique)

- **Parent r15** : [projection](../../manifests/beta.2-r15-projection-candidate.json), [reçu ZIP](../../manifests/local-archive-beta.2-r15-area-animations-x2-splash.json), `AFA6141821FDD7A3DCF07AC7D157A3049DE7D1982241B8B2D0C5D2F4D7E71C54`, 19 301 568 765 o. Parent r14 ; DLL v21 acceptée en jeu, Phase 6B réussie, 24 076 membres/24 372 entrées contenu. Dix membres réécrits (DLL, pins, métadonnées et changelog), payload sprites/décors/effets identique. [Sauvegarde H: vérifiée](../../../../docs/SAUVEGARDE_INSTALLATEUR_H.md#ajout-du-2026-12-19). Parcours visuel r15 accepté par l’utilisateur le 2026-12-21 ; cycle mise à niveau/retrait à qualifier séparément.
- Générateur r15 : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_r15_area_x2.py` (`--plan`, `--verify <zip>`). Source runtime `2db9f3395043884b368c81330161eab1c50c97c1`.

## QA Steam r15 · 2026-12-21

- Décision utilisateur : « tous les tests sont ok. je pense que la beta est prete ». Parcours réduit A01–A07, S01–S04, E01–E04, M01–M06, I01–I03 accepté ; installation vérifiée r15 + DLL v21 (`7E712F2B…`). QA exhaustive sprites 331/331 héritée.
- Dernier journal 11:35:17–11:44:02 · 3 888 lignes, 0 erreur, 1 avertissement de prologue EEex, 4 appels sans réalisation de sprite (0x6200, 0x6310, 0x7F09, 0x6110 ; compositions HD confirmées ensuite pour chacun). 12 résultats multiparties sans fallback ; 5 composites sol HD, 2 `no-draw`, aucun retour vanilla signalé au sol. Effets 7 048 dessins, 3 défauts de cache ponctuels, aucun échec de lecture.
- Animations personnalisées : 12 démarrages, rectangle Carte v21 rejoué. AR2900 `Eye01` : `TearEye1=0` rouvre l’œil par le script natif ; test correct `C:SetGlobal("TearEye1","GLOBAL",1)` puis `C:Eval('CloseDoor("Eye01")',0)`, accepté. AR2806 VINE3 vidéo 4992² ; parasites jour/nuit observés. Brume ×2 ancien SAV confirmée par le test du 2026-12-19.
- Conclusion : candidat r15 accepté visuellement, aucune nouvelle correction demandée. Qualification exhaustive upgrade/réparation/retrait et décision de publication restent distinctes.

## Base r14

- Parent local : [r13 x2 splash](../../manifests/local-archive-beta.2-r13-area-animations-x2-splash.json), `AA694B88…`. [Projection r14 vérifiée](../../manifests/beta.2-r14-projection-candidate.json). [Archive locale r14](../../manifests/local-archive-beta.2-r14-area-animations-x2-splash.json) produite, Phase 6B réussie, SHA `9F6027C6…`, 19 301 563 865 o. Publication et cycle Steam du paquet en attente.
- Générateur : `python -B releases/BG2-HD-Upscale/tools/prepare_beta2_r14_area_x2.py` (`--plan`, `--verify <zip>`). Ne pas réutiliser les anciens plans de catalogue `04EF48D5…`.

## Nouveautés r14 validées sur Steam dev

| Domaine | Contenu | Source / preuve |
|---|---|---|
| Créatures (4200) | 331/331 animations HD ×2, 30 i/s, xBR ; recalage des poses natives, suppression pixels clairs et scintillement, palettes/équipements, corrections des ombres et transparences. Exception CHWRAITH : cadence native. | [QA V2 complète](../../../../sprite/QA_CLUA_R13_V2.md) · [candidat v2](../../manifests/creature-sprites-30fps-release-candidate-v2.json) |
| Créatures multiparties | Passes FX natives, marges de texels voisins, maintien HD au changement de pose, masques alpha internes. Ombres entre membres des 9 dragons et entre jambes des 6 PNJ assis conservées. | [QA V2](../../../../sprite/QA_CLUA_R13_V2.md) · [diagnostic historique](../../../../pipeline/PROBLEMES_A_RESOUDRE.md#sprite-multipart-001--tuiles-vanilla-sur-les-créatures-découpées) |
| Palettes et équipement | Routage boucliers WQS, Burning Man MFIE, Efreeti et six banques G2 ; 14 retours vanilla corrigés ; correctifs catalogue/générateur. | [QA V2](../../../../sprite/QA_CLUA_R13_V2.md) |
| Objets au sol (4320) | 67 assets xBR lissés hérités ; clipping vanilla corrigé globalement par la DLL v16. | [v16](../../../../docs/measurements/ground-clip-v16-20261218/README.md) |
| Effets de mort (4100) | Rendu HD des particules SPBLOOD/SPCHUNKS, palettes et préchargement. Contours Bézier SPBLOOD et X33N31 ; 6 fichiers d'index/stockage remplacés, registre/dictionnaire conservés. SPBLOOD accepté en jeu, compagnon et SPCHUNKS contrôlés techniquement. | [v17](../../../../docs/measurements/death-particles-path-20261219-v1/README.md) · [QA contours](../../../../effects/batches/spblood-bezier-20261219-v1/README.md) · [candidat](../../manifests/spblood-bezier-release-candidate.json) |

- Catalogue final `C2A3F9440FBC3BCF44254DED1226BE084E41B92E1EE4FCD97FF3A967364783D1` ; 13 378 feuilles / 63 869 routes ; source figée `release-inputs/creature-sprites-30fps-20261219-v1/`, [inventaire SHA-256](../../manifests/sprite-inventories/creature-sprites-30fps-C2A3F9440FBC3BCF.json). 1 600 feuilles ajoutées, 2 552 obsolètes retirées, 840 routes ajoutées, 5 237 modifiées / 0 retirée ; aucune CRE témoin QA distribuée.
- DLL MPFIX v19 `704C7C51EE549FA61540879551C2CB84E6391EEF010E3D8AF60261BDF90116F3`, entrée `release-inputs/renderer/beta.2-r14-mpfix-v19/`. Registre eau r10 conservé, header `7D2B9FEC…`. Restauration Steam dev v18 documentée dans QA V2.
- Projection : 1 607 fichiers payload modifiés/ajoutés, 13 métadonnées, 24 076 membres ZIP finaux ; TP2, contenu, compatibilité/refresh 4200 et 4100, renderer bundle, plan carte et rapporteur alignés.

## Livré dans le parent r13 et hérité

- r13 : choix agrandissement / 30 i/s séparés dans l'installeur et les options BG2 HD ; dépendance de l'interpolation à l'agrandissement ; plein écran sur profil neuf, profil existant conservé ; refonte options, boutons/polices chinois/coréen/russe/ukrainien, sélecteur aligné.
- r12 : splash durci Defender, journal InfinityLoader, icônes Windows posées par DLL.
- r11 : objets au sol xBR lissés, masques d'occlusion WED lissés, progression de réparation et accès au journal.
- r10 : boutons HD, marqueurs carte, pause animée, coches options ; réglages eau Route 2 et retouches AR0603, AR1401, AR5204.
- r9/r6/r5 : correctifs WeiDU AR0606/AR1607/AR2102/AR2804, libdeflate PVRZ, curseur main du rapporteur, correctifs de cartes/décors et ponts-levis, Peau de pierre, toile au sol et préchargement de pièges/sorts. [Historique complet](REVISIONS_ALPHA20_BETA2.md#prochaine-release-après-r5).

## Relecture des notes historiques et contrôle du ZIP r14 (2026-12-19)

Contrôle ciblé du ZIP `9F6027C6…`, de `content.json`, des sommes de contrôle, du plan d'ouverture rapide, des pins runtime et des candidats cités dans `CHANGELOG.md`, `MANIFESTS.md`, `maps/SUIVI.md`, `maps/custom-animations/SUIVI.md`, `SUIVI_OPTIMISATION_HD.md`, `projectiles/README.md` et la file eau du 2026-12-13. Aucun correctif prévu pour l'édition décor ×2 identifié comme absent.

| Notes / correctif hérité | Preuve dans r14 |
|---|---|
| Lissage visuel du déplacement des projectiles jusqu'à 60 FPS, rebonds et impacts natifs | `EnableProjectileMotionPrototype=true` dans Core et clé dans INI/DLL v19 ; [candidat](../../manifests/projectile-motion-release-candidate.json). |
| Ouverture rapide de la carte locale | Composant 6000, 400 variantes sur le plan, 61 pluie dans le CSV ; plan épinglé à v19. `ZV0413.TIS` : 12 sentinelles corrigées dans `BG2HDMapOpening.cs`, SHA généré `51CA70FC…` inscrit dans le refresh. |
| Eau Route 2, AR0603/AR1401/AR5204 | 15/15 fichiers de carte et 2/2 shaders aux SHA de `reprise-release.json` ; 40/40 forces dans le registre r10, contrat du renderer v19 vérifié. |
| Adalon AR2102, lac AR0204, port AR1600 | 7/7, 18/18 et 70/70 fichiers respectivement conformes aux candidats. |
| Pont-levis AR1300/AR1304, nuit GATE02 AR2800, nuit AR2806 | 7/7 médias v5 des deux propriétaires 1200/1360 ; `night-ratio.bgra` conforme ; marqueur de teinte AR2806 dans v19. |
| Décors AR0309, AR2300, OH7300, AR2804, jet Ilmater | Registre des deux papillons et index pack présents ; `FALL2.BAM` `4602BB8B…` + `A230077.PVRZ` `824CE0D1…` ; alias `OH73NECR` + ARE/registre/index, ancien BAM effet conservé ; candidat cascade AR2804 et jet partagé AR0408/AR0703 conformes. |
| Cinématiques et décor H.264, AR0516 | 51/51 médias attendus (49 SHA identiques au candidat H.264, deux vidéos du pont remplacées par v5 approuvée) ; Kalah, Promenade, naufrage Saemon et vidange du bassin : médias/assets aux SHA candidats ; AR0516 195 fichiers, registre x4 `44BD0E6D…`. |
| Peau de pierre, éclats, autres effets | `SPSTONES.bam` `AC51708F…`, 70 frames ; manifestes r13/r14 : 71 971 frames, modifications limitées aux 110 SPBLOOD et 110 X33N31 ; Peau de pierre et SPCHUNKS conservés. |
| Optimisations démarrage / UI | 36/36 fichiers du lot boutons/horloge, 2 outils épinglés ; 6 atlas GUIBG ×2 ; cache tête effets 0, atlas différés, hooks groupés, validation eau parallèle ; archive Carston 602 frames et films 37 hérités. |

- **Édition décor ×4** : la dernière archive de cette variante est r10. Les améliorations communes r11–r14, dont la QA sprites v19, restent à projeter vers ×4 si cette édition doit être publiée. r14 actuelle = décor ×2, sprites ×2, cartes ×4. Variante à qualifier séparément.
- **Publication** : les vérifications Steam du paquet et des effets restantes sont ci-dessous ; droits GUIBG et autres assets HD encore à confirmer (voir `KNOWN_ISSUES.md`/`licenses-and-exclusions.json`). Les 38 essais de contours de sorts écartés et les réserves AR3017/AR0011 ne sont pas des correctifs manquants.

## Qualification du paquet

- Parcours de retest Steam r14 : [liste de tests numérotée, commandes et critères](QUALIFICATION_BETA2_R14.md), avec 15 familles de sprites sur 20 CRE stock (QA exhaustive déjà acquise).
- [x] Phase 6B r14 et reçu ZIP local ; [copie H: avec SHA-256 relu et `completed.json`](../../../../docs/SAUVEGARDE_INSTALLATEUR_H.md#ajout-du-2026-12-19).
- [ ] Steam installation neuve, mise à niveau r13 (et profil existant), désinstallation/restauration vanilla ; options sprites (HD seul, HD+30 i/s, désactivées), profil vidéo neuf, interface et démarrage.
- [ ] Après installation du paquet : sprites HD/30 i/s, multiparties/ombres, objet de cuir au sol, SPBLOOD ; AR0202 toile, piège à crâne, piège temporel et colonne de feu selon [suivi qualification](REVISIONS_ALPHA20_BETA2.md#vérifications-du-candidat-et-décisions-de-publication).

### Correctifs post-qualification r14 · v20 (QA partielle, remplacée par v21)

- M09 OH7300 : rectangulation des brumes `OH73NECR` (capture 20261219160217_1). 31/31 frames ×2 : RGB périphérique nul, alpha résiduel ≤2. Garde RGBA neutre sur 1 texel logique et fondu suivant pour les décors Blended à périmètre neutre ; transfert d’occlusion préserve le transparent. Perte RGB mesurée 0,000093 %. Cause visuelle à confirmer en jeu.
- C01 AR1300/AR1304 : vidéo de pont décalée dans `AREA_MAP` (captures 20261219160332, 160337, 160402). Projection des vidéos liée à chaque `CGameArea::Render`/Seam/ground au lieu du cache par présentation ; lecture de carte conservée, correctif commun. Trace `V20 map video projection` à contrôler en jeu.
- DLL v20 Steam `C8F481FE8B273FD928021DEEF9EDEF6F4A477DFD0F1CECFB0DD199122CAEDBD2`, build `.work/map-video-fog-20261219-v20/build-release2/`, [reçu et sauvegarde v19](../../../../backups/bg2ee-installations/2026-12-19_v19-before-v20-map-video-fog/installation-v20.json). À intégrer à la prochaine révision après QA ; ZIP r14 et catalogue inchangés.

### Correctifs post-v20 · v21 (QA Steam acceptée le 2026-12-19)

- M09 : anciens SAV (`test sprites`, `Sauvegarde-Rapide`) 14× `OHHNECR`, ARE installée 14× `OH73NECR`. Ancien BAM 122×73 centre (63,34), alias 8 géométries natives ; 31/31 phases HD ×2 vérifiées et placées sans rééchantillonnage dans le canevas 244×146. Résolution d'alias limitée au registre résident OH7300 et géométrie validée ; VVC et SAV inchangés. Trace `V21 OH7300 fog HD bound` distingue source, facteur et dimensions.
- C01 : carte locale `CGameArea::Render` callsite `0x18986E` → `0x415920` (signature et appel validés), rectangle vert natif différé après les vidéos à projection identique. Trace `V21 area map rectangle replayed after custom video`.
- DLL v21 Steam `7E712F2B54BE259A86F6EF5EC28EC4E75C404A964EAD5BAC66811DC3C40E4A0F`, build `.work/map-video-fog-20261219-v21/build-release2/`; [reçu et sauvegarde v20](../../../../backups/bg2ee-installations/2026-12-19_v20-before-v21-map-video-fog/installation-v21.json). Accepté par l’utilisateur (2026-12-19) ; source de release figée `release-inputs/renderer/beta.2-r15-v21/InfinityEngine-Enhancer.dll`. Session v21 17:03:21–17:04:56 : 0 erreur, garde x2 active, binding OH7300 `OHHNECR → OH73NECR`, 122×73 → 244×146, rectangle rejoué et ouverture AR1300. Intégré dans r15, Phase 6B réussie.

## Étapes historiques du recalage (catalogue intermédiaire remplacé)

| État Steam dev | Correctif acquis et source locale sous `.work/clua-sprites-r13/` | Catalogue de l’étape |
|---|---|---|
| Squelette et H06 validés | `character_old` · essai C d’abord sur le Combattant squelette `0x6403` (`skeleton-6403-full-v1`), puis sur les sept modèles `0x6400–0x6406` (`character-old-full-v1`). Feuilles partagées mutualisées. | `90A5FA23A40479FD` → `8DA34A823A602F85` |
| H02 validé | `monster_layered`, owner 8 · banshee `FIRMON01/0x2000`, ogre mage `IOGREMAG/0x2200` et cinq autres modèles. 63 feuilles corrigées. `monster-layered-full-v1`. | `116A076E6FFADE99` |
| H06 validé | `monster_old`, owner 7 · demi-ogre `OGRHAL01/0x7000`, ogrillon `OGRILL01/0x7001` et 44 autres modèles. 192 feuilles corrigées. `monster-old-full-v1`. | `D3036707418C4073` |
| H06 validé | Gardesinistre `BODFGT01/0x6405` et Autel de l’Ombre `SHALT01/0x6406` · remplacement HD rejeté en `Box` sur les feuilles V9/SDF. Routage vers 952 feuilles V7 x2 partagées déjà présentes, mêmes pixels, palettes et créneaux. `doom-guard-box-v1`. | `641931804E4AB7D1` |
| H16 validé | `monster_large`, owner 10 · ogre `OGRE01/0x9000`. Sept feuilles `MOGR*` corrigées pour toutes ses animations. Sonde · 856 créneaux, 543 intermédiaires. `ogre-9000-full-v1`. | `04EF48D57E2AE823` |


Sources des étapes : `.work/clua-sprites-r13/` ; [recette C](../../../../pipeline/recipes/creature-native-recalage-r13/README.md). Les défauts multiparties et le reste des lots signalés dans l’ancien suivi sont clos par la QA V2.
