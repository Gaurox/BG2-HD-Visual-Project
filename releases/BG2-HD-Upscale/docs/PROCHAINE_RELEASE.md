# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r7 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r7-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r7--cascades-dar2300-et-puce-graphique--2026-12-24) · Phase 6B et relecture complète du ZIP réussies ; installé sur Steam, « fonctionnelle » (utilisateur, 2026-12-24) ; [parcours automatique](historique/RELEASES_1.0.0.md#r7--cascades-dar2300-et-puce-graphique--2026-12-24) complet OK |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | Non définie ; parent r7 |

## Delta à intégrer

Aucun lot en attente après la r7.

## Points ouverts hérités

### À voir en jeu sur le ZIP r7

- [ ] AR2300 : les deux cascades (le ZIP livre un `.grouped`, Steam dev lit des images séparées).
- [x] Contours de sélection des personnages, terrain, eau et interface (cinq shaders changés) : normaux sur les captures du parcours `suite-all-r7-01`, RTX.
- [ ] Carte du monde de BP-BGT Worldmap, BG2 HD installé après le mod.
- [ ] Portable à deux puces graphiques : essai par le joueur du rapport `47a914dfb0aa4ed5aab5df1c1dd95b6c`, s'il accepte. **Retirer d'abord son réglage manuel**, puis installer.

### Avant publication

- [x] Nom public du ZIP court : `BG2HD-1.0.0.zip`. Avec le nom local (54 caractères sans extension), « Extraire tout » dans le dossier Steam dépasse 260 caractères ; chemin interne le plus long : 136. Consigne : extraire à côté de `Baldur.exe`.
- [ ] r7 : VirusTotal sur la nouvelle GUI et `bg2hd-steam.ps1` (il écrit maintenant dans le registre).
- [ ] r6 : VirusTotal sur les trois scripts changés, repris par la r7 ; sa GUI est remplacée ; bloc `defender` des reçus hérité de la r1.
- [ ] Accord de Nexus pour le téléchargement d'EEex ([règle](https://help.nexusmods.com/article/28-file-submission-guidelines)) ; consigne sur les modules EEex dans la notice et la page du mod ; relecture native des nouveaux textes. [Détail r5](historique/RELEASES_1.0.0.md#installation-automatique-deeex).
- [ ] Droits GUIBG et autres images HD : `KNOWN_ISSUES.md`, `licenses-and-exclusions.json`.

### Essais non faits

- [ ] EET : rejouer `lakebridge` et `dungeon` ; `tob`, `warrior`, `wards` non joués ; fenêtres graphiques, EEex posé par BG2 HD, autres mods et changements de campagne non testés. [Détail r6](historique/RELEASES_1.0.0.md#eet--enhanced-edition-trilogy).
- [ ] Sur un ZIP complet : EE Fixpack puis BG2 HD, LeUI puis BG2 HD, BG2 HD puis Ascension. [Détail r4](historique/RELEASES_1.0.0.md#r4--trois-lots-de-compatibilité--2026-12-23).
- [ ] Retrait `keep-eeex` et cinématiques depuis le menu en jeu. Mises à jour entre révisions non testées : installation propre uniquement (décision utilisateur).
- [ ] Effets sur le paquet : toile et pièges d'AR0202, Piège à crâne, Piège temporel, Colonne de feu. [Origine](historique/REVISIONS_ALPHA20_BETA2.md#vérifications-du-candidat-et-décisions-de-publication).

### Technique

- `Copy-BG2HD-LicenseFiles.ps1` vise encore WeiDU 249 : à adapter avant un assemblage complet depuis les sources.
- Édition décor ×4 : dernière archive beta.2 r10. Tout ce qui suit la r10 reste à y reporter si elle doit être publiée.

## Tenir ce document à jour

- Lot accepté : l'ajouter au delta le jour même, avec son candidat épinglé et son test.
- ZIP fabriqué : déplacer les lots intégrés vers [`historique/RELEASES_1.0.0.md`](historique/RELEASES_1.0.0.md), mettre à jour la base, garder ici les points encore ouverts.
- `historique/` ne sert jamais de base de travail.
