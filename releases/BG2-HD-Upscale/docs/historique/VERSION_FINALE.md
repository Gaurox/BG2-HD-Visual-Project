# Version finale — Travaux à prévoir

> **Archive, ne pas utiliser pour préparer une release.** État courant : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md).

Base et nouveaux lots : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md#état-courant). **ZIP courant : 1.0.0 r3** ([reçu](../../manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json), 2026-12-23 ; r2 bloquée sur EEex). ZIP 1.0.0 r1 fabriqué le 2026-12-22 depuis r15 + delta r16 v4. [Reçu](../../manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json) · Phase 6B réussie · Steam Clean à qualifier par l'utilisateur.

## Passage à la version définitive

- [x] Numérotation 1.0.0 r1, textes et métadonnées du paquet.
- [x] Retirer le bandeau bêta et le bouton de signalement ([décision du 2026-12-05](../../../../docs/COMPATIBILITE_MODS.md#leui-v491--interface-bg2ee)), suppression de l'EXE et du COPY Core ; contrôles Core renommés et conservés dans les deux GUI recompilées.
- [x] Nexus : sources WeiDU extraites (264 fichiers), 229 zones converties en `.grouped` dédupliqués, quatre groupes hérités, AR0516 brut conservé ; zéro archive imbriquée. [Notice et résultats](../NEXUS_VIRUS_SCAN.md#r1--packaging-adapté-2026-12-22).
- Détections antivirus des binaires r1 : [suivi dédié des tests et corrections](../NEXUS_ANTIVIRUS_REMEDIATION.md). Résultats VirusTotal initiaux acquis ; travaux de résolution ouverts.
- [ ] Steam Clean, cycle d'installation/retrait et démarrage sur r1 ; compatibilité par mod à qualifier ensuite.

## Interface

- [x] Boutons du mode de création de personnage. [Lot 7B ×4 validé le 2026-12-22](../../../../interface/gameplay-hud-bg2ee/BOUTONS_CHARGEN_20261222.md) · [candidat UI 120](../../manifests/ui-chargen-buttons-20261222-release-candidate.json) · intégré dans le ZIP r1.
