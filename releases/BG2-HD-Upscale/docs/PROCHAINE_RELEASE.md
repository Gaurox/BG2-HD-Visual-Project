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
  - Panneau Steam dev préparé : changement au redémarrage, dépendance appliquée dans les options.
- [ ] **Refondre visuellement les options personnalisées** (demande du 2026-12-16).
  - Panneau Steam dev préparé : réglages à gauche, description et état à droite, boutons **Fermer** et **Appliquer** calés dans le cadre. Conserver le rendu actuel du pied de panneau.
  - Sélecteur de jeu : **Crédits**, **Quitter la partie** et **Options** alignés. Réglage appliqué par le Core à la géométrie native de `START`.
- [ ] **Intégrer les polices des options BG2 HD**. Flèches testées avec le jeu en français : chinois simplifié (Noto Sans), coréen (Nanum), russe et ukrainien (PT Serif), puis retour au français via **Automatique**.
- [ ] **Projeter le lot Core du 2026-12-16**. [Candidat épinglé](../manifests/bg2hd-options-20261216-release-candidate.json) · [projection](../tools/project_bg2hd_options.py). Reprendre le Lua et le menu générés, le catalogue, les deux GUI, les SHA des options dans les manifestes interface/runtime et les sommes du ZIP. Vérifier installation neuve, mise à niveau depuis r12 et retrait.

## Retours du test r12 (2026-12-16)

- [ ] À compléter après le test de la r12 sur une installation Steam neuve.
