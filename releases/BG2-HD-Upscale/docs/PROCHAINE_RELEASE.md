# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r8 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r8-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r8--retrait-de-bg2-hd-sous-dautres-mods--2026-12-24) · Phase 6B et relecture complète réussies ; pas encore installée sur Steam |
| Dernier ZIP installé sur Steam | 1.0.0 r7 · « fonctionnelle » (utilisateur, 2026-12-24) ; [parcours automatique](historique/RELEASES_1.0.0.md#r7--cascades-dar2300-et-puce-graphique--2026-12-24) complet OK. Mêmes images et même moteur que la r8 |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Non définie ; parent r8 |

## Delta à intégrer

- **Fond des menus `GUIBG` refait depuis le BG2 classique** (remplace la version dérivée de LeUI) : [manifeste](../../../interface/menus-options-bg2ee/background-classic-20261224-v1/manifest.json). Composant 120 ; remplacer pages 9080–9085 (PVRZ, atlas ×2 **et** ×4) et six lignes de `ui-review-atlases.txt` ; `GUIBG.MOS` et `UI.MENU` inchangés. 18 fichiers à remplacer dans `bg2hd/payload/ui-gameplay/` du ZIP r8, plus le registre ; ne pas utiliser `prepare_menu_background_candidate.py` (ancien fond). Fichiers sur G: seulement, hors Git : ne pas supprimer `background-classic-20261224-v1/runtime/`. Affiché en jeu sur Steam r7 (utilisateur, 2026-12-24).

- **Message clair quand un autre EEex est installé** (1.3.1, ou 1.2.0 avec LuaJIT) · parent r8 · [candidat](../manifests/eeex-version-message-20261224-v1.json) · `project_eeex_version_message.project(parent, metadata)`.
  - Fenêtre et console, 12 langues : version demandée, désinstallation par `setup-EEex.exe`, puis pose automatique de la 1.2.0 ; avertissement si WeiDU doit réinstaller des mods posés après EEex. Toujours aucune écriture. Textes : `eeexMismatch`, `eeexMismatchMods`, `eeexMismatchNext` dans `bg2hd-locales.txt`. [Contrat](DEPENDENCY_BOOTSTRAP.md#etats-eeex).
  - Membres : `Install-BG2HD.ps1`, `bg2hd-locales.txt`, les deux GUI, `BUILD` et manifeste d'interface. Source `release-inputs/installer-eeex-version-20261224-v1/gui`, à prendre comme base du prochain lot installeur.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_eeex_version_message.py --game <copie BG2EE> --eeex <EEex-v1.2.0.exe> --work <nouveau dossier, même disque>` : refus en 12 langues sans fichier changé, puis marche à suivre jusqu'à EEex 1.2.0 `compatible`, avec et sans mod après. Fenêtre capturée en français et en anglais ; texte mesuré sur deux lignes dans les 12 langues.
  - [ ] Intégrer : appeler le projecteur dans le générateur de la prochaine révision, avec le lot `GUIBG` ; ajouter le lot à `integrated_lots` ; passer le candidat à `integrated-in-…`.
  - [ ] `CHANGELOG.md`, `README_FR.md`, `README_EN.md`, `KNOWN_ISSUES.md` et page du mod : « EEex 1.2.0 seulement ; ne pas l'installer soi-même, BG2 HD s'en charge ».
  - [ ] Essai avec le vrai `EEex-v1.3.1.exe` : l'autre version est **simulée** (binaires 1.2.0 modifiés).
  - [ ] VirusTotal sur la GUI et `Install-BG2HD.ps1` ; relecture native des trois textes.
  - Non couvert : EEex mis à jour **après** BG2 HD. `Get-GameState` refuse avant (« Version du jeu incompatible »), car `InfinityLoader.exe` a changé (lu dans le code).

## Points ouverts hérités

### À voir en jeu (r7 ou r8, contenu de jeu identique)

- [ ] AR2300 : les deux cascades (le ZIP livre un `.grouped`, Steam dev lit des images séparées).
- [x] Contours de sélection des personnages, terrain, eau et interface (cinq shaders changés) : normaux sur les captures du parcours `suite-all-r7-01`, RTX.
- [x] Carte du monde de BP-BGT Worldmap, BG2 HD installé après le mod : correcte, [détail](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).
- [ ] Portable à deux puces graphiques : essai par le joueur du rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, s'il accepte. **Retirer d'abord son réglage manuel**, puis installer.

### Avant publication

- [x] Nom public du ZIP court : `BG2HD-1.0.0.zip`. Avec le nom local (54 caractères sans extension), « Extraire tout » dans le dossier Steam dépasse 260 caractères ; chemin interne le plus long : 136. Consigne : extraire à côté de `Baldur.exe`.
- [ ] r8 : VirusTotal sur la nouvelle GUI et les scripts changés depuis la r5 : `Install-BG2HD.ps1`, `bg2hd-renderer.ps1`, `bg2hd-steam.ps1` (il écrit dans le registre) et ceux de la r6 ; bloc `defender` des reçus hérité de la r1.
- [ ] Accord de Nexus pour le téléchargement d'EEex ([règle](https://help.nexusmods.com/article/28-file-submission-guidelines)) ; consigne sur les modules EEex dans la notice et la page du mod ; relecture native des nouveaux textes. [Détail r5](historique/RELEASES_1.0.0.md#installation-automatique-deeex).
- [ ] Droits des images HD (`GUIBG` : plus rien de LeUI une fois le nouveau fond intégré, dessin du BG2 classique) : `KNOWN_ISSUES.md`, `licenses-and-exclusions.json`.

### À étudier : compatibilité EEex 1.3.1

- [ ] Accepter EEex [1.3.1](https://github.com/Bubb13/EEex/releases/tag/v1.3.1) (2026-10-07), en gardant la 1.2.0 acceptée. Rien de commencé ni testé.
- Origine : joueur bloqué après installation de la 1.3.1 (2026-12-24). r15 publique : « Installation partielle. Réparez EEex » (déduit du code, sans journal) ; r8 : « Version installée incompatible », sans dire quoi faire.
- Intérêt : la 1.3.1 corrige un échec de lancement d'InfinityLoader sur certains PC.
- À adapter : version, URL et empreintes dans [`dependency-bootstrap.json`](../manifests/dependency-bootstrap.json) et [`runtime-compatibility.json`](../manifests/runtime-compatibility.json) ; repères d'attente 60 FPS dans `EEex.dll` ([`build_manifest.cpp`](../../../engine/InfinityEngine-Enhancer/source-patchee/src/iee/game/build_manifest.cpp), `EeexFramePacingRuntime` ; sinon réglage désactivé) ; `Install-BG2HD.ps1`, qui n'admet qu'une version.
- `EEex_UncapFPS_Patch.lua` (infobulles) absent du diff 1.2.0 → 1.3.1 ; `EEex_UncapFPS.lua`, options, `EEex.dll` et chargeur modifiés.
- Essais : 60 FPS, infobulles, menus d'options, sauvegardes, installation et retrait.
- En attendant : message clair préparé, [delta](#delta-à-intégrer).

### Essais non faits

- [ ] EET : rejouer `lakebridge` et `dungeon` ; `tob`, `warrior`, `wards` non joués ; fenêtres graphiques, EEex posé par BG2 HD, autres mods et changements de campagne non testés. [Détail r6](historique/RELEASES_1.0.0.md#eet--enhanced-edition-trilogy).
- [x] Sur le ZIP r7 : EE Fixpack puis BG2 HD, LeUI puis BG2 HD, BG2 HD puis Ascension, [corrects](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication). [Détail r4](historique/RELEASES_1.0.0.md#r4--trois-lots-de-compatibilité--2026-12-23).
- [x] Retrait `keep-eeex` avec sept mods : jeu relancé.
- [ ] Cinématiques depuis le menu en jeu. Mises à jour entre révisions non testées : installation propre uniquement (décision utilisateur).
- [ ] Effets sur le paquet : toile et pièges d'AR0202, Piège à crâne, Piège temporel, Colonne de feu. [Origine](historique/REVISIONS_ALPHA20_BETA2.md#vérifications-du-candidat-et-décisions-de-publication).

### Technique

- `Copy-BG2HD-LicenseFiles.ps1` vise encore WeiDU 249 : à adapter avant un assemblage complet depuis les sources.
- Édition décor ×4 : dernière archive beta.2 r10. Tout ce qui suit la r10 reste à y reporter si elle doit être publiée.

## Tenir ce document à jour

- Lot accepté : l'ajouter au delta le jour même, avec son candidat épinglé et son test.
- ZIP fabriqué : déplacer les lots intégrés vers [`historique/RELEASES_1.0.0.md`](historique/RELEASES_1.0.0.md), mettre à jour la base, garder ici les points encore ouverts.
- `historique/` ne sert jamais de base de travail.
