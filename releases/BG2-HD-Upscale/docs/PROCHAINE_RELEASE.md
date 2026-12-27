# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r11 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r11-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r11--créatures-à-30-is-corrigées--2026-12-26) · Phase 6B réussie ; installée sur un jeu vierge et sur Steam, parcours automatique complet sans régression ; copie relue sur H:. |
| Dernier ZIP installé sur Steam | **1.0.0 r11** (2026-12-26, EEex 1.2.0 conservé) · 627/627 composants, [contrôle](historique/RELEASES_1.0.0.md#r11--créatures-à-30-is-corrigées--2026-12-26). Ralentissement et Otyugh validés ensemble sur la DLL locale commune le 2026-12-27. |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Intégrer le delta au prochain ZIP à partir de la r11, puis traiter les [points avant publication](#avant-publication). |

## Delta à intégrer

- **Ralentissement (statut Lent) · sprites HD ×2** — `9ad54a172`. Interpolation entre positions confirmées avant découpage natif, corps et équipement synchronisés. Pose HD native commune si un intermédiaire manque. Sprites existants. Validé par l’utilisateur sur Steam r11 le 2026-12-27, DLL de test `774E58DCF7B773EA3C90C213E77DFF01CF527D760F5205C44A9FEE2ECE417B68`.
- **Otyugh · suppression des vibrations à 30 i/s** — `0x7F08` uniquement. RIFE du 15 décembre restauré à la place du recalage rigide du 18. Conserver le lissage par positions confirmées et le minutage du début d’attaque (`MOTYG2`, slot 0). Poses natives et Yochlol `0x7F43` inchangés. Sonde Steam · 6 948 créneaux natifs, 1 156 intermédiaires. Même combat validé par l’utilisateur le 2026-12-27 avec le catalogue ci-dessous et la DLL de diagnostic `7EF8ACDC3EEB3243C5FF811A690EA7ECB2B978A4A18F9F61CBE48F033E6E1549`.

**Entrées communes du prochain ZIP** · base r11 relue dans l’archive, delta hors ZIP.

- DLL unique pour les deux correctifs · `.work/creature-otyugh-rife-release-20261227-v1/ninja/InfinityEngine-Enhancer.dll`, SHA-256 `AA581D83E749E4E1AD1ED21A62EDEE5B7BD82ADA68E992477A5EA2084DA274EE`, remplace `2A3AA91C…`. Registre d’eau r11 conservé. Trace temporaire `OTYUGH_DRAW` retirée. `iee_tests` réussi. Validation utilisateur sur Steam r11 le 2026-12-27 avec cette DLL et le catalogue ci-dessous · Otyugh à 30 i/s (`22715e76d`, journal 04:55:32) et statut Lent (`9ad54a172`, 04:55:35). Analyse antivirus à faire avant publication.
- Composant 4200 · `.work/creature-otyugh-rife-release-20261227-v1/delta/` identique à Steam par SHA-256. Remplacer le catalogue r11 `CD1EE874…` par `A7C1C4373F12094DA481A12A08ED953EEFA525B88FF51856D00220244C5DA549` et substituer 9 registres (`MOTYG1`, `MOTYG11–15`, `MOTYG2`, `MOTYG21–22`). Conserver les 4 autres. [Reproduction](../../../pipeline/recipes/creature-rife-monster-pack-20261215-v1/restore_otyugh.py) · `python pipeline/recipes/creature-rife-monster-pack-20261215-v1/restore_otyugh.py --out .work/otyugh-rife-repro-v1` depuis la racine, sortie neuve. Conserver `.work/creature-rife-monster-pack-20261215-v1/{CreatureSprites-XN.catalog,shards/}`.

Idées non engagées, chacune demande une nouvelle DLL (donc une nouvelle analyse antivirus) :
- Pas à reculons : la marche est lue à l'envers, même défaut que le relevé, rare.
- Chute des monstres et PNJ : 15 i/s depuis la r11 (cycle commun au relevé) ; la DLL pourrait rendre les 30 i/s.

## Points ouverts hérités

### À voir en jeu · r9 à r11

- [ ] r11 sur Steam : regard de l'utilisateur en jeu (démarrage, menus, infobulles, fluidité, une zone avec eau et combat), et surtout les armes des monstres en attaque, lot qu'il n'a pas vu.
- [ ] À essayer : mods qui remplacent des BAM d'armes ou de créatures (`WQ*`, corps de personnages, armes de monstres : 1 467 BAM dans `override` depuis la r11), avant ou après BG2 HD.
- [ ] Copies à supprimer sur accord de l'utilisateur : `backups/compat-tests/r3-mods/{R10,R11}/`, `backups/compat-tests/2026-12-26-{r10,r11}-zip/` (ZIP extraits ; fichiers liés aux copies), `.work/installer-hardening-20261225-v1/r10{a,b,c}/`.

- [x] r9 sur Steam, EEex 1.2.0 : menus sur le nouveau fond, infobulles (interface et TAB), options EEex, fluidité, cascades d'AR2300 : « Tout est correct » (utilisateur, 2026-12-25). EEex 1.3.1 : parcours automatique seulement.
- [ ] Copie `backups/compat-tests/2026-12-25-eeex-131/` (50 Go, hors Git, r9 + DLL de la r10, EEex 1.3.1, profil `Documents/BG2EE - BG2HD r3 QA EEex131`) : QA finie, à supprimer sur accord de l'utilisateur. `steam_appid.txt` sorti du dossier (Steam Cloud) : le remettre avant tout retrait ou réinstallation.
- [ ] Décision ultérieure : poser la 1.3.1 par défaut au lieu de la 1.2.0.

- [x] Contours de sélection des personnages, terrain, eau et interface (cinq shaders changés) : normaux sur les captures du parcours `suite-all-r7-01`, RTX.
- [x] Carte du monde de BP-BGT Worldmap, BG2 HD installé après le mod : correcte, [détail](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).
- [ ] Portable à deux puces graphiques : essai par le joueur du rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, s'il accepte. **Retirer d'abord son réglage manuel**, puis installer.

### Avant publication

- [x] Nom public du ZIP court : `BG2HD-1.0.0.zip`. Avec le nom local (54 caractères sans extension), « Extraire tout » dans le dossier Steam dépasse 260 caractères ; chemin interne le plus long : 136. Consigne : extraire à côté de `Baldur.exe`.
- [ ] **1. Antivirus** · analyser la nouvelle DLL commune `AA581D83…` avant publication. Le [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87) concerne la DLL `2A3AA91C…` des r10 et r11. Tout nouveau binaire est à réanalyser.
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
