# Prochaine release après r12 · correctifs à intégrer

Dernière archive produite : r12 x2 splash, le 2026-12-16 ([reçu](../manifests/local-archive-beta.2-r12-area-animations-x2-splash.json)).
La prochaine révision est donc r13, sauf si une autre révision est produite entre-temps.
Ce document liste les demandes utilisateur pour cette révision. Le suivi historique reste dans [`MANIFESTS.md` · Prochaine release après r5](MANIFESTS.md#prochaine-release-après-r5).
Cocher une ligne seulement une fois l'élément intégré et vérifié dans le paquet.

## Installeur

- [ ] **Sprites : rendre l'agrandissement et l'interpolation à 30 i/s sélectionnables séparément** (demande du 2026-12-16).
  - GUI et console préparées : agrandissement (4200), puis choix 30 i/s. Décocher les sprites décoche aussi le 30 i/s. Le catalogue reste commun.
  - Choix complet : les deux activés. Installation personnalisée sans 4200 sélectionné : conserver le réglage déjà installé. Le retrait de 4200 restaure la valeur d'origine pour les clés qu'il a modifiées.
  - Vérifications ciblées : dépendance GUI, requêtes GUI/console, reprise et restauration INI. Cycle du paquet à vérifier sur Steam.

## Premier lancement

- [ ] **Le jeu s'ouvre au premier lancement dans une toute petite fenêtre** (constaté le 2026-12-16).
  - Correctif préparé : après installation réussie, créer `Baldur.lua` avec `Window/Full Screen=1` si le profil est absent. Le jeu choisit la résolution. Un profil existant est conservé octet pour octet.
  - Création et préservation vérifiées sur profils isolés. Contrôler le premier lancement Steam avec le futur paquet et un nouveau profil.

## Options personnalisées en jeu

- [ ] **Proposer les mêmes choix sprites dans les options personnalisées en jeu** (demande du 2026-12-16).
  - Agrandissement et interpolation, avec la même dépendance que dans l'installeur.
  - Panneau Steam dev préparé : changement au redémarrage, dépendance appliquée dans les options.
- [ ] **Refondre visuellement les options personnalisées** (demande du 2026-12-16).
  - Panneau Steam dev préparé : réglages à gauche, description et état à droite, boutons **Fermer** et **Appliquer** calés dans le cadre. Conserver le rendu actuel du pied de panneau.
  - Sélecteur de jeu : **Crédits**, **Quitter la partie** et **Options** alignés. Réglage appliqué par le Core à la géométrie native de `START`.
- [ ] **Intégrer les polices des options BG2 HD**. Flèches testées avec le jeu en français : chinois simplifié (Noto Sans), coréen (Nanum), russe et ukrainien (PT Serif), puis retour au français via **Automatique**.
- [ ] **Projeter le lot Core et installeur du 2026-12-16**. [Candidat épinglé](../manifests/bg2hd-options-20261216-release-candidate.json) · [projection](../tools/project_bg2hd_options.py). Reprendre le Lua et le menu générés, les scripts, les catalogues, les deux GUI et les métadonnées projetées. Recalculer les sommes du ZIP. Vérifier installation neuve, mise à niveau depuis r12 et retrait.

## Retours du test r12 (2026-12-16)

- [ ] À compléter après le test de la r12 sur une installation Steam neuve.
