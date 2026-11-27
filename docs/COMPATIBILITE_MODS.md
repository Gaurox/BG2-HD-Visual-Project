# Compatibilité de BG2 HD avec les autres mods

Notes internes pour préparer la publication. Chaque résultat s’applique aux versions, aux composants et au parcours indiqués.

## Menu BG2 HD Options · 2026-11-27

Base testée sous Windows avec BG2EE Steam 2.7.3.0, BG2 HD alpha.19, le script d’options mis à jour et EEex 1.2.0. Le jeu était en français. Le composant principal de chaque refonte a été installé séparément, après BG2 HD et EEex, sur une copie de cette base.

Parcours vérifié en jeu avant de charger une partie et depuis le menu Échap. Ouverture du panneau, fermeture et retour au menu précédent ou à la partie. Le panneau BG2 HD et son entrée dans EEex s’affichent en anglais.

| Interface testée | Résolution | Résultat dans les deux menus |
|---|---|---|
| Interface standard BG2EE | 1600 × 900 | Bouton direct sous EEex fonctionnel. Le menu Échap garde la même disposition après réouverture. |
| Lefreut’s Enhanced UI (LeUI), skin BG2EE 4.9.1 | 1600 × 900 | Bouton direct sous EEex et accès via EEex fonctionnels. |
| Infinity UI++ v1.41 (affiché v1.4 dans WeiDU) | 1600 × 900 et 1024 × 768 | Accès fonctionnel via **EEex Options → BG2 HD → Open BG2 HD Options**. |

[LeUI 4.9.1](https://github.com/r-e-d/LeUI/releases/tag/v4.9.1) · [Infinity UI++ v1.41](https://github.com/Renegade0/InfinityUI/releases/tag/v1.41)

Le [script Lua](../interface/menus-options-bg2ee/bg2hd-options/M_BG2HDO.lua) ajoute le panneau au chargement du jeu. Il propose le bouton direct quand il trouve le bouton EEex dans le menu cible et que l’espace est libre. L’onglet **BG2 HD** dans EEex fournit un second accès au même panneau.

### Observation sous Infinity UI++ en 1024 × 768

La barre d’options est rognée à gauche. Sur la même copie, la comparaison pixel à pixel de la barre donne le même résultat avec et sans le script d’options BG2 HD. Le bouton **EEex Options** reste visible et cliquable. Le correctif expérimental de la barre a été retiré. Les correctifs BG2 HD se limitent aux régressions causées par BG2 HD.

Les captures locales sont dans `work/bg2hd-ui-compat/`.

- Barre avec et sans le script (`infinity-1024-options-before.png`, `infinity-1024-no-bg2hd-main.png`).
- Panneau ouvert avant la partie et en jeu (`infinity-1024-bg2hd-start.png`, `infinity-1024-bg2hd-esc.png`).

## HUD et menus HD · 2026-11-27

Même base et mêmes versions, à **1600 × 900**, avec les composants BG2 HD **100** (menu principal), **110** (sélecteur de campagne), **120** (interface et HUD) et **125** (atlas supplémentaires). Pour chaque refonte, comparaison sur la même copie avec les visuels actifs, puis les quatre drapeaux du moteur désactivés et les fichiers `override/` du composant 120 retirés lorsque BG2 HD les fournissait encore. Le composant principal de la refonte et les autres visuels BG2 HD étaient actifs dans les deux essais.

| Refonte | Fichiers communs dans `override/` | Résultat en jeu |
|---|---|---|
| LeUI 4.9.1, skin BG2EE | 43 avec le composant 120. Les empreintes des fichiers installés correspondent à LeUI, installé après BG2 HD. | Sélecteur, options au démarrage, chargement, HUD, inventaire, journal et menu Échap utilisables. Le sélecteur, les options, l’inventaire et le journal ont conservé l’apparence de LeUI dans le comparatif. |
| Infinity UI++ v1.41, Core | Aucun avec les composants 100, 110, 120 et 125. | Boutons de campagne visibles. Parcours utilisable du menu principal au chargement, puis HUD à barre basse, inventaire, journal et menu Échap. Les zones comparées des menus, de l’inventaire et du journal ont donné le même rendu avec et sans les visuels BG2 HD. |

Le journal d’Infinity Engine Enhancer confirme le remplacement x4 de l’atlas partagé `MOS0179.PVRZ` dans les deux parcours avec les visuels actifs. Les éléments propres aux refontes gardent leur apparence dans les écrans vérifiés. Le [moteur des atlas](../engine/InfinityEngine-Enhancer/source-patchee/src/iee/biglogo_ui_upscale.cpp) exige une correspondance des dimensions, du format DXT5 et de l’empreinte des données de la page.

### Priorité des fichiers sous LeUI

Parmi les 43 ressources communes figurent `BIGLOGO.BAM`, `GUIDIFF.BAM` et `GUIJRNL.MOS`. En donnant temporairement la priorité aux fichiers BG2 HD dans la copie LeUI, le menu **Throne of Bhaal** a affiché le médaillon de **Shadows of Amn**. LeUI demande l’image d’index 3 dans `BIGLOGO.BAM` pour Throne of Bhaal. Le fichier du composant 120 contient trois images et celui de LeUI en contient dix. Le crâne de Throne of Bhaal a été rétabli en restaurant les fichiers LeUI.

L’ordre vérifié pour conserver les visuels LeUI est **BG2 HD, puis LeUI**. L’essai de priorité inverse a consisté à remplacer les 43 fichiers communs dans la copie. Le parcours WeiDU complet dans l’ordre inverse reste à tester.

Les captures comparatives sont dans `work/bg2hd-ui-compat/visual-compat/`. Le médaillon de Throne of Bhaal est visible dans `leui-bg2hd-priority-boot.png` (priorité BG2 HD) et `leui-priority-tob.png` (priorité LeUI).

### Périmètre restant à vérifier

Les essais de compatibilité reprendront à la finalisation de BG2 HD.

Autres compositions du HUD, autres écrans et résolutions, compatibilité des autres composants visuels, autres ordres d’installation, combinaison de plusieurs refontes et autres versions de BG2EE ou d’EEex.
