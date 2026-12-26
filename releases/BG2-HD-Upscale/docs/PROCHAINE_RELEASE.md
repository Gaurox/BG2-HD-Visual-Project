# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r10 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r10-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r10--dll-sans-bêta-et-notices-publiques--2026-12-26) · Phase 6B réussie ; installée sur un jeu vierge et sur Steam, parcours automatique complet sans régression. **Pas encore vue par l'utilisateur** |
| Dernier ZIP installé sur Steam | **1.0.0 r10** (2026-12-26, à la place de la r9, EEex 1.2.0 conservé) · 627/627 composants, [contrôle](historique/RELEASES_1.0.0.md#r10--dll-sans-bêta-et-notices-publiques--2026-12-26) ; jeu pas encore lancé |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Publier la r10, [points à régler](#avant-publication) ; le [lot des armes](#delta-à-intégrer) demande un nouveau ZIP |

## Delta à intégrer

| Lot | Candidat | Test |
|---|---|---|
| **Armes entières à 30 i/s** (améliore les sprites créatures, composant 4200) : 26 formes de corps à corps, arcs, arbalète, fronde ; attaques, repos, marche ; 4 tailles, 78 modèles | [`…candidate-v3.json`](../manifests/creature-sprites-30fps-release-candidate-v3.json) · catalogue `E88CA6C3…`, 952 feuilles remplacées (+32 Mo), 952 BAM `WQ*` nouveaux dans `override` (36 Mo) ; DLL et INI inchangés | Validé en jeu sur Steam (utilisateur, 2026-12-26) |
| **Relevé sans recul** (composant 4200, par-dessus les armes) : le moteur lit le cycle à l'envers, l'image créée était du mauvais côté. Personnages, casques, boucliers, armes : image refaite ; monstres et PNJ : images retirées du cycle commun chute/relevé (15 i/s) | [`…candidate-v4.json`](../manifests/creature-sprites-30fps-release-candidate-v4.json) · catalogue `C3B40107…`, 1 644 feuilles (98 corps, 116 casques/boucliers, 192 armes, 1 238 monstres/PNJ), 406 BAM ; DLL inchangée · [outils](../release-inputs/creature-getup-30fps-20261226-v1/source/) | Essai de 42 feuilles validé en jeu (utilisateur, 2026-12-26) ; extension : poses natives identiques, sonde DLL 1 524 175 + 670 479 images, prise de neuf acteurs propre |
| **Armes, têtes et membres qui disparaissaient une image sur deux** (composant 4200, par-dessus le relevé) : images créées où il manquait une partie du sujet, dans toutes les actions. Armes de monstres redessinées (25 248 images) ; ailleurs, image fautive retirée (44 434) | [`…candidate-v5.json`](../manifests/creature-sprites-30fps-release-candidate-v5.json) · catalogue `CD1EE874…`, 3 636 feuilles, 301 BAM ; DLL inchangée · [outils](../release-inputs/creature-damaged-30fps-20261226-v1/source/) | Automatique seulement : poses natives identiques, sonde DLL 1 689 287 + 786 963 images, même combat filmé avec et sans. **Pas encore vu par l'utilisateur** |

À l'intégration :
- Projecteur des lots v3 et suivants : `project_creature_corrections.project(parent, metadata)`.
- Livrer ensemble chaque feuille et son BAM à marge élargie ; retirer du paquet les 952 feuilles remplacées.
- [ ] À décider et à essayer : mods qui remplacent des `WQ*.BAM`, avant ou après BG2 HD.
- Steam porte déjà ce lot à la main : [retour](../../../.work/toutes-armes-jeu-20261226-v1/README.md) (`pose_steam.py restore`) **avant** tout retrait ou remplacement de la r10.
- Non corrigé : pas à reculons (même lecture à l'envers sur la marche, rare) ; demande une nouvelle DLL.
- Non inclus : boucliers, armes des modèles 0x6400–0x6406, bras effacés sur quelques images (jugés non visibles en jeu, utilisateur).

## Points ouverts hérités

### À voir en jeu · r9 et r10

- [ ] r10 sur Steam : regard de l'utilisateur en jeu (démarrage, menus, infobulles, fluidité, une zone avec eau et combat).
- [ ] Copies à supprimer sur accord de l'utilisateur : `backups/compat-tests/r3-mods/R10/`, `backups/compat-tests/2026-12-26-r10-zip/` (ZIP extrait ; fichiers liés à `R10`), `.work/installer-hardening-20261225-v1/r10{a,b,c}/`.

- [x] r9 sur Steam, EEex 1.2.0 : menus sur le nouveau fond, infobulles (interface et TAB), options EEex, fluidité, cascades d'AR2300 : « Tout est correct » (utilisateur, 2026-12-25). EEex 1.3.1 : parcours automatique seulement.
- [ ] Copie `backups/compat-tests/2026-12-25-eeex-131/` (50 Go, hors Git, r9 + DLL de la r10, EEex 1.3.1, profil `Documents/BG2EE - BG2HD r3 QA EEex131`) : QA finie, à supprimer sur accord de l'utilisateur. `steam_appid.txt` sorti du dossier (Steam Cloud) : le remettre avant tout retrait ou réinstallation.
- [ ] Décision ultérieure : poser la 1.3.1 par défaut au lieu de la 1.2.0.

- [x] Contours de sélection des personnages, terrain, eau et interface (cinq shaders changés) : normaux sur les captures du parcours `suite-all-r7-01`, RTX.
- [x] Carte du monde de BP-BGT Worldmap, BG2 HD installé après le mod : correcte, [détail](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).
- [ ] Portable à deux puces graphiques : essai par le joueur du rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, s'il accepte. **Retirer d'abord son réglage manuel**, puis installer.

### Avant publication

- [x] Nom public du ZIP court : `BG2HD-1.0.0.zip`. Avec le nom local (54 caractères sans extension), « Extraire tout » dans le dossier Steam dépasse 260 caractères ; chemin interne le plus long : 136. Consigne : extraire à côté de `Baldur.exe`.
- [x] **1. Antivirus** · DLL de la r10 `2A3AA91C…` : [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87), Microsoft compris. Autres programmes identiques à la r9, tous à 0. Ne recompiler ni la DLL ni l'installeur : tout nouveau binaire est à réanalyser.
- [x] **2. Notices publiques** · livrées dans la r10. Restent :
  - Manifestes livrés qui se disent encore bloqués (`release.json`, `components.json`, `licenses-and-exclusions.json`…) : inchangés dans la r10, à mettre à jour selon la décision du point 4.
  - Place annoncée : 70 Go pendant l'installation, 50 Go ensuite (mesuré : ZIP 19,3, extrait 24,4, installé 24,8). Le site n'annonce que 19,3 Go.
  - Mise à jour depuis la bêta r15 : procédure écrite dans les notices (retirer, puis installer), **jamais essayée**.
- [ ] **3. Utilisateur** · accord de Nexus pour le téléchargement d'EEex ([règle](https://help.nexusmods.com/article/28-file-submission-guidelines)) ; consigne sur les modules EEex dans la notice et la page du mod ; relecture native des nouveaux textes, dont les trois `eeexMismatch*`. Page du mod : « EEex 1.2.0 ou 1.3.1 ; inutile de l'installer soi-même ». [Détail r5](historique/RELEASES_1.0.0.md#installation-automatique-deeex).
- [ ] **4. Utilisateur** · décision sur les droits des images HD, dérivées du jeu et sans autorisation établie (`GUIBG` : plus rien de LeUI depuis la r9, dessin du BG2 classique) : `KNOWN_ISSUES.md`, `licenses-and-exclusions.json`.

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
