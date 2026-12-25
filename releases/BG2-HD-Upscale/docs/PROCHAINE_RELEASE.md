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

- **EEex 1.2.0 et 1.3.1 acceptés** · parent r8 · [candidat](../manifests/eeex-131-20261225-v1.json) · `project_eeex_131.project(parent, metadata)`. **Parcours automatique OK avec les deux versions ; regard de l'utilisateur en attente.** Contient et remplace le lot « message clair » ([candidat](../manifests/eeex-version-message-20261224-v1.json), jamais intégré) : n'appeler que ce projecteur.
  - Installeur : garde la version présente, sans mélange (tous les fichiers d'une même version) ; pose toujours la 1.2.0 lui-même. EEex mis à jour après BG2 HD est reconnu. Réparation : seulement avec l'installeur de la version présente. Toute autre version : refus sans écriture, avec la marche à suivre en 12 langues. [Contrat](DEPENDENCY_BOOTSTRAP.md#etats-eeex).
  - Moteur : attente 60 FPS trouvée par signature, nouvelle DLL `F069E829…` ; [détail](../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-131-compat.md).
  - 16 membres : `Install-BG2HD.ps1`, `bg2hd-steam.ps1`, `bg2hd-locales.txt`, les deux GUI, la DLL et les manifestes qui l'épinglent, les deux contrats EEex. Source `release-inputs/installer-eeex-131-20261225-v1/`, base du prochain lot installeur.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_eeex_131.py --game <copie BG2EE> --eeex <EEex-v1.2.0.exe> --eeex-131 <EEex-v1.3.1.exe> --work <nouveau dossier, même disque>` (30 s) : socle posé et retiré par WeiDU avec chaque version, mise à jour d'EEex sous BG2 HD puis retour en 1.2.0, `keep-eeex` et `full-vanilla`, mélange et autre version refusés. Passé avec le **vrai** installeur officiel 1.3.1 (2026-12-25 ; les huit binaires posés ont les empreintes du contrat) ; sans `--eeex-131`, cette version est simulée. Sept cas de `test_uninstall_later_mods.py` rejoués avec les nouveaux scripts. Fenêtre capturée en anglais.
  - Copie de jeu pour l'essai : `backups/compat-tests/2026-12-25-eeex-131/game/Baldur.exe` (50 Go, hors Git) : retrait de la r7, r8 + lot, EEex 1.3.1, puis 627/627 composants par l'installeur. **Actuellement en EEex 1.2.0.** Profil `Documents/BG2EE - BG2HD r3 QA EEex131`. `steam_appid.txt` sorti du dossier (Steam Cloud) : le remettre avant tout retrait ou réinstallation. À supprimer après la QA.
  - [x] Parcours automatique complet avec 1.3.1 puis 1.2.0 (2026-12-25) : aucun défaut dû au lot, 60 i/s stables, sauvegarde et rechargement OK. [Résultats](../../../engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-131-compat.md#parcours-automatique--rtx-5090--2026-12-25). Changement d'EEex 1.3.1 → 1.2.0 sous BG2 HD complet : 627/627 composants remis par WeiDU en 6 min.
  - [ ] Regard de l'utilisateur : infobulles (interface et TAB), options EEex, fluidité en marchant et en défilant. Décision ultérieure : poser la 1.3.1 par défaut.
  - [ ] Intégrer : appeler le projecteur dans le générateur de la prochaine révision, avec le lot `GUIBG` ; ajouter le lot à `integrated_lots` ; passer le candidat à `integrated-in-…`.
  - [ ] `CHANGELOG.md`, `README_FR.md`, `README_EN.md`, `KNOWN_ISSUES.md` et page du mod : « EEex 1.2.0 ou 1.3.1 ; inutile de l'installer soi-même ».
  - [ ] VirusTotal sur la GUI, la DLL, `Install-BG2HD.ps1` et `bg2hd-steam.ps1` ; relecture native des trois textes `eeexMismatch*`.
  - EEex 1.3.1 : corrige un échec de lancement d'InfinityLoader sur certains PC ; scripts d'infobulles et `InfinityLoader.ini` identiques à la 1.2.0. Origine : joueur bloqué avec la 1.3.1 (2026-12-24).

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
