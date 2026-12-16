# Prochaine release après r12 · correctifs à intégrer

Dernière archive produite : r12 x2 splash, le 2026-12-16 ([reçu](../manifests/local-archive-beta.2-r12-area-animations-x2-splash.json)).
La prochaine révision est donc r13, sauf si une autre révision est produite entre-temps.
Ce document liste les demandes utilisateur pour cette révision. Le suivi historique reste dans [`MANIFESTS.md` · Prochaine release après r5](MANIFESTS.md#prochaine-release-après-r5).
Cocher une ligne seulement une fois l'élément intégré et vérifié dans le paquet.

## Installeur

- [ ] **Sprites : rendre l'agrandissement et l'interpolation à 30 i/s sélectionnables séparément** (demande du 2026-12-16).
  - Deux choix : agrandissement, puis interpolation.
  - L'interpolation n'est disponible que si l'agrandissement est coché.
  - Décocher l'agrandissement décoche aussi l'interpolation.
  - À vérifier : installation, mise à niveau et retrait pour chaque combinaison valide.

## Options personnalisées en jeu

- [ ] **Proposer les mêmes choix sprites dans les options personnalisées en jeu** (demande du 2026-12-16).
  - Agrandissement et interpolation, avec la même dépendance que dans l'installeur.
  - Préciser si le changement s'applique à chaud ou au redémarrage.
- [ ] **Refondre visuellement les options personnalisées** (demande du 2026-12-16).
  - Objectif : beaucoup plus esthétiques, lisibles et claires.
  - Proposer une maquette avant l'implémentation.

## Retours du test r12 (2026-12-16)

- [ ] À compléter après le test de la r12 sur une installation Steam neuve.
