# Prochaine release

Seul document de préparation à jour. Tout ce qui est livré ou clos est dans [`historique/`](historique/).

## État courant

| État | Autorité |
|---|---|
| Base · dernier ZIP fabriqué | **1.0.0 r6 · décor ×2 · splash** · [reçu](../manifests/local-archive-1.0.0-r6-area-animations-x2-splash.json) · [détail](historique/RELEASES_1.0.0.md#r6--compatibilité-eet--2026-12-24) · Phase 6B et vérification du ZIP réussies ; ZIP à installer sur Steam propre |
| Dernier ZIP validé sur Steam propre | 1.0.0 r5 · [reçu](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · « tout fonctionne » (utilisateur, 2026-12-24) |
| Prochaine cible | **1.0.0 r7**, parent r6 : intégrer le [delta](#delta-à-intégrer) |

## Delta à intégrer

- [ ] **AR2300 · deux cascades personnalisées** (composant 3039) · validées sur Steam dev le 2026-12-24 : [gauche](../../../maps/AR2300/qa/ar2300-fall1-video-20261224-v2.json), [droite](../../../maps/AR2300/qa/ar2300-fall2-video-20261224-v2.json).
  - Contenu : `FALL1A`, `FALL1B`, `FALL2` refaits ; `FALLA1`, `FALLA2` masqués. 8 fichiers, dont 4 BAM nouveaux et `FALL2.BAM` remplacé. Aucun changement de DLL.
  - [Candidat épinglé](../manifests/ar2300-cascades-release-candidate.json) · fichiers figés dans `release-inputs/ar2300-cascades-20261224-v1/` (hors Git, G: seulement). Ne pas recopier le pack Steam dev.
  - Intégrer : `files = project_ar2300_cascades.project(parent, metadata)`, puis passer `files` à `write_archive` et ajouter leurs SHA-256 à `expected`. Le générateur r6 passait `{}` et refusait tout nouveau membre.
  - Vérifié : `python -B releases/BG2-HD-Upscale/tests/test_ar2300_cascades.py` (projection sur le ZIP r6). 386 images relues par le lecteur C++ du moteur, pixels visibles identiques à Steam dev.
  - **Piège** : le moteur ignore un `.grouped` de plus de 128 Mio ; toutes les animations HD de la zone disparaissent. Pack brut 214 Mio, ramené à 127,1. Toute autre cascade ajoutée à AR2300 dépassera : relever `kMaxGroupedBytes` dans la DLL ou réduire le pack.
  - À voir en jeu sur le ZIP : les deux cascades (Steam dev lit des images séparées, pas le `.grouped`). Une sauvegarde où `FALL2` a été éteinte la garde éteinte : `C:Eval('AmbientActivate("FALL2",1)')`.

## Points ouverts hérités

### Avant publication

- [ ] r6 : VirusTotal sur la nouvelle GUI et les trois scripts ; bloc `defender` des reçus hérité de la r1.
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
