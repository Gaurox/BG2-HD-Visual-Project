# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r11 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r11-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r11--créatures-à-30-is-corrigées--2026-12-26) · Phase 6B réussie ; installée sur un jeu vierge et sur Steam, parcours automatique complet sans régression ; copie relue sur H:. |
| Dernier ZIP installé sur Steam | **1.0.0 r11** (2026-12-26, EEex 1.2.0 conservé) · 627/627 composants, [contrôle](historique/RELEASES_1.0.0.md#r11--créatures-à-30-is-corrigées--2026-12-26). Delta créatures v2 validé le 27. Depuis le 28, DLL V11 finale `7988DA3C…` + `BG2HD-Fog.ini` validés en jeu, SHA-256 relus sur Steam. |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Intégrer le delta au prochain ZIP à partir de la r11, puis traiter les [points avant publication](#avant-publication). |

## Delta à intégrer

- **Brouillard de guerre · dévoilage progressif de la carte** — [V11 finale](../../../docs/DECISIONS.md#brouillard-de-guerre-v11) validée par l’utilisateur sur Steam le 2026-12-28. Adoucit les ouvertures successives et le retour du brouillard sans modifier la détection des créatures, l’IA ni les sauvegardes. Activée par défaut, diagnostic retiré.
- **Ralentissement (statut Lent) · sprites HD ×2** — `9ad54a172`. Interpolation entre positions confirmées avant découpage natif, corps et équipement synchronisés. Pose HD native commune si un intermédiaire manque. Sprites existants. Validé par l’utilisateur sur Steam r11 le 2026-12-27, DLL de test `774E58DCF7B773EA3C90C213E77DFF01CF527D760F5205C44A9FEE2ECE417B68`.
- **Déplacement des sprites et cercles de sélection · amélioration du lissage de la r11** — `44ed21725`. Trajectoire commune par rafraîchissement, marche et Lent. Premier pas sous Lent ≈ 133 ms puis cadence adaptative. Projection XY du cercle selon le zoom pendant le dessin, arrondi après projection pour les sommets entiers. Poses à 30 i/s, position de jeu intacte. Validé par l’utilisateur sur Steam le 2026-12-27 avec la v5 `AF2CF96B…`. Session de 22 h 18, 128 déplacements tracés et appliqués dont 96 sous Lent.
- **Otyugh · suppression des vibrations à 30 i/s** — `22715e76d`, `0x7F08`. Intermédiaires RIFE du 15 décembre restaurés. Conserver le lissage par positions confirmées et le minutage du début d’attaque (`MOTYG2`, slot 0). Même combat validé sur Steam le 2026-12-27. Neuf registres concernés.
- **Raver · bras et membres complets à 30 i/s** — `0x7F2E`, 13 registres `MRAVG*`. Poser la silhouette native intacte aux créneaux endommagés, y compris les poses générées dans la séquence native. `MRAVG1` séq. 10 comprise. Validé par l’utilisateur sur Steam le 2026-12-27 avec `DEMPIT01`.
- **Umber Hulk · bras et silhouette à 30 i/s** — `0x7F11`, 10 registres `MUMBG*`. 483 substitutions G2, puis 51 créneaux RIFE restaurés après recalage et 52 remplacements par une pose native. 63 pixels blancs isolés neutralisés sur les RIFE restaurés, masque conservé. Validé par l’utilisateur sur Steam le 2026-12-27 avec `KPUMB01`.

### Entrées communes du prochain ZIP

- **[Delta créatures v2](../release-inputs/creature-fixes-20261227-v2/delta.json)** · base ZIP **1.0.0 r11**, SHA-256 relu `7D321F0E779574EC3D3BE6AB9FA9D5EB201B1F608E315053D3374085CC9E80CA`. Sources gelées sous `release-inputs/creature-fixes-20261227-v2/binaries/` sur G:. Appliquer le remplacement du catalogue et les listes `add` (32) et `remove` (32). **Ignorer le remplacement de DLL de la v2** et ses empreintes moteur pour la cible. La v2 reste la référence des créatures et remplace la v1.
- **Composant 4200** · catalogue `CD1EE874…` → `A018E88860A89BF32ABC873AFECD0094429A12AC66B3CFD15B42D2AE862B6C94`. Remplacer 32 registres obsolètes par les 32 nouveaux, Otyugh 9, Raver 13, Umber Hulk 10. Les entrées inchangées de la r11 sont à reprendre telles quelles, y compris les BAM et Yochlol. La restauration RIFE expérimentale groupée des neuf monstres est exclue. Rafraîchir les inventaires et sommes du composant lors de la fabrication.
- **Moteur commun · V11 finale** · entrées gelées sur G: dans `backups/fog-fade/20261228-v11-final/`. Remplacer directement `bg2hd/renderer/InfinityEngine-Enhancer.dll` de la r11 (`2A3AA91C…`) par `7988DA3C4EBF8A42D9313668EB6CC103C7528998F263A15811F60CA120677D22`. Conserve les changements moteur de `49c395b1d` (Lent, cercles, Otyugh) et le registre d’eau. Remplace la DLL `9CF6729E…` de `release_renderer`. Conserver les preuves v2 inchangées.
- [ ] **Installation du brouillard** · ajouter `bg2hd/renderer/BG2HD-Fog.ini` du même gel (SHA-256 `9FA15B884C2AD202E1944AFB1C4E91487D71DCCFC2AADD2D653454AD789D1E5C`) à l’inventaire moteur, à `$expectedPaths` de `bg2hd/tools/bg2hd-renderer.ps1` et à `content.json`. Installer à côté de `Baldur.exe`. Sans cet INI, la DLL laisse le brouillard natif. Vérifier installation, retrait et activation sur jeu propre (`Fog fade V11 final: world renderer enabled`).
- **Contrôle des sprites** · 13 378 références du catalogue vérifiées contre la r11 après substitution. Catalogue et 32 registres identiques à Steam par SHA-256. Sonde précédente sur Steam · 99 899 créneaux natifs et 23 521 intermédiaires, témoins inclus. Sur les fichiers gelés · 32 094 créneaux natifs, 7 380 intermédiaires. [Reproduction Otyugh](../../../pipeline/recipes/creature-rife-monster-pack-20261215-v1/restore_otyugh.py) avec `.work/creature-rife-monster-pack-20261215-v1/{CreatureSprites-XN.catalog,shards/}`.
- [ ] **Fabrication** · contrôler les 11 fichiers du ZIP r11 recensés dans `parent_members_with_prior_pins`. Composant 4200 · actualiser les 32 lignes `COPY_LARGE` de `bg2hd/bg2hd.tp2` (64 chemins source et destination) et les 32 entrées de `content.json`. Actualiser les références actives, tailles, inventaires et sommes du composant et du moteur, préserver les références historiques. Vérifier le ZIP produit séparément.
- [x] **QA historique du delta créatures v2** · `9CF6729E…` validée par l’utilisateur sur Steam r11 le 2026-12-27 · marche, cercles verts, Lent, Otyugh et fermeture. Session de 22 h 29 · projection active, Otyugh à 22:30:04, Lent à 22:30:34, aucune trace détaillée de déplacement.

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
- [ ] **1. Antivirus** · analyser la DLL de diffusion V11 finale `7988DA3C…` avant publication. Le [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87) concerne la DLL `2A3AA91C…` des r10 et r11. Tout nouveau binaire est à réanalyser.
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
