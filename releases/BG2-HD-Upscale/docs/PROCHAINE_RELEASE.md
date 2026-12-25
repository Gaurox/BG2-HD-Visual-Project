# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r9 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r9-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r9--eeex-131-et-fond-des-menus--2026-12-25) · Phase 6B et relecture complète réussies ; **ZIP pas encore installé ni lancé** |
| Dernier ZIP installé sur Steam | 1.0.0 r7 · « fonctionnelle » (utilisateur, 2026-12-24) ; [parcours automatique](historique/RELEASES_1.0.0.md#r7--cascades-dar2300-et-puce-graphique--2026-12-24) complet OK. Le nouveau fond `GUIBG` y a été posé à la main ; moteur sans EEex 1.3.1 |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Publication de la r9 si sa QA passe ; sinon révision suivante, parent r9 |

## Delta à intégrer

Vide depuis la r9.

## Points ouverts hérités

### À voir en jeu · r9

- [ ] Installer la r9 sur Steam propre ; menus sur le nouveau fond ; infobulles (interface et TAB), options EEex, fluidité en marchant et en défilant.
- [ ] Copie `backups/compat-tests/2026-12-25-eeex-131/` (50 Go, hors Git, r8 + lot, EEex 1.2.0, profil `Documents/BG2EE - BG2HD r3 QA EEex131`) : à supprimer après la QA de la r9. `steam_appid.txt` sorti du dossier (Steam Cloud) : le remettre avant tout retrait ou réinstallation.
- [ ] Décision ultérieure : poser la 1.3.1 par défaut au lieu de la 1.2.0.

- [ ] AR2300 : les deux cascades (le ZIP livre un `.grouped`, Steam dev lit des images séparées).
- [x] Contours de sélection des personnages, terrain, eau et interface (cinq shaders changés) : normaux sur les captures du parcours `suite-all-r7-01`, RTX.
- [x] Carte du monde de BP-BGT Worldmap, BG2 HD installé après le mod : correcte, [détail](PILOTE_MODS_R3.md#zip-r7--essais-avant-publication).
- [ ] Portable à deux puces graphiques : essai par le joueur du rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, s'il accepte. **Retirer d'abord son réglage manuel**, puis installer.

### Avant publication

- [x] Nom public du ZIP court : `BG2HD-1.0.0.zip`. Avec le nom local (54 caractères sans extension), « Extraire tout » dans le dossier Steam dépasse 260 caractères ; chemin interne le plus long : 136. Consigne : extraire à côté de `Baldur.exe`.
- [ ] r9 : VirusTotal sur la nouvelle GUI, la DLL `F069E829…` et les scripts changés depuis la r5 : `Install-BG2HD.ps1`, `bg2hd-renderer.ps1`, `bg2hd-steam.ps1` (il écrit dans le registre) et ceux de la r6 ; bloc `defender` des reçus hérité de la r1.
- [ ] Accord de Nexus pour le téléchargement d'EEex ([règle](https://help.nexusmods.com/article/28-file-submission-guidelines)) ; consigne sur les modules EEex dans la notice et la page du mod ; relecture native des nouveaux textes, dont les trois `eeexMismatch*`. Page du mod : « EEex 1.2.0 ou 1.3.1 ; inutile de l'installer soi-même ». [Détail r5](historique/RELEASES_1.0.0.md#installation-automatique-deeex).
- [ ] Droits des images HD (`GUIBG` : plus rien de LeUI depuis la r9, dessin du BG2 classique) : `KNOWN_ISSUES.md`, `licenses-and-exclusions.json`.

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
