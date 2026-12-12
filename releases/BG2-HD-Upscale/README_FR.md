# BG2 HD Visual Project — guide utilisateur

## Statut et prérequis

La version et le statut exacts sont dans [`manifests/release.json`](manifests/release.json). La
version actuelle est une alpha locale non publiable.

- BG2EE Steam 2.7.3.0, Windows x64 ;
- jeu, Steam et InfinityLoader fermés pendant installation/restauration ;
- EEex/InfinityLoader compatibles, installés séparément ou via le bootstrap officiel guidé ;
- espace suffisant pour le payload et les sauvegardes WeiDU.

Linux, Steam Deck, Proton, macOS, les autres boutiques et les builds inconnus ne sont pas pris en
charge. Le paquet ne redistribue ni le jeu, ni EEex, ni InfinityLoader.

## Installer

1. Vérifier le SHA-256 publié de l'archive.
2. Extraire son contenu à la racine contenant `Baldur.exe`, `chitin.key` et `WeiDU.log`, jamais
   dans `override`.
3. Lancer `Install-BG2HD-GUI.exe` pour l’installation visuelle si l’archive le contient. `Install-BG2HD.exe` ouvre l’installation en mode texte.
4. Choisir l’installation complète, personnalisée ou le menu WeiDU détaillé, puis suivre le bootstrap EEex si proposé.

Le parcours personnalisé inclut le Core et permet de choisir les familles, les zones et
les modules d’interface. L’ouverture rapide est proposée avec les cartes HD. Les icônes
au sol sont incluses avec les effets. Le menu WeiDU détaillé permet de retirer une option.

Le contenu exact vient de `manifests/content.json` et `components.json` : cartes x4 validées,
composants UI approuvés, overlays explicitement sélectionnés et packs animation approuvés. Les
cartes `installed-pending-qa`, builds de développement, backups et captures sont exclus.

Le composant 120 couvre 133 ressources x4 des menus et du HUD, dont les 39
ressources V1 converties en V2. Le composant 125 ajoute 71 atlas x4 à qualifier en jeu.

Le composant 4100 conserve les effets x4, le stockage mutualisé sans perte et les
raccords projectiles natifs de l’alpha.13. Les composants 4310 et 4320 portent
976 icônes de description x4 et 67 icônes au sol x2. Le composant 4300 porte
37 variantes vidéo dont les encodages livrés restent à vérifier en jeu.

Le composant sprites propose 331 animations de créatures en Q3m x2 / Nearest.
Le composant paperdolls améliore l'apparence en inventaire de l'humaine guerrière
(corps 0x6110, quatre variantes d'armure) et 77 ressources d'équipement partagées.
Les autres corps en inventaire restent natifs. Ces deux composants sont
optionnels et restaurent leurs réglages précédents lors de la désinstallation.

### Options en jeu

Quand le paquet inclut **BG2 HD Options**, le panneau est accessible avant de lancer une partie et depuis Échap. Il s’affiche en anglais. Le bouton se trouve sous **EEex Options** quand il y a de la place. L’onglet **BG2 HD** dans EEex ouvre aussi le panneau.

Les réglages visuels s’appliquent au redémarrage. Les changements de cinématiques passent par WeiDU après fermeture du jeu. L’état des cartes HD apparaît en lecture seule. La sélection des cartes et de l’ouverture rapide se fait dans l’installateur.

### Lancement Steam

Le Core installe le shim vérifié `Baldur.exe → InfinityLoader → BaldurReal.exe`, le renderer et le
garde save-neutral `M_IEEE.lua`. Ce garde empêche les nouvelles chaînes compatibles vanilla de
recevoir les blocs EEex `X-BIV1.0`; il ne répare pas les anciennes sauvegardes qui en contiennent.

## Lancer, mettre à jour, retirer

- Lancer normalement avec le bouton Steam **Jouer** ou le raccourci HD.
- Pour mettre à jour : fermer le jeu, remplacer les fichiers source de l'archive, relancer
  `Install-BG2HD.exe` et laisser WeiDU réinstaller les composants.
- Pour retirer BG2 HD, fermer le jeu et InfinityLoader. Depuis la racine du jeu, lancer
  `Uninstall-BG2HD-GUI.exe` ou `Uninstall-BG2HD.exe` pour le menu en console.

Le désinstalleur propose soit de retirer BG2 HD Visual Project en conservant EEex, soit un retour vanilla complet
avec double confirmation. La désinstallation directe du Core via `setup-bg2hd.exe` conserve
toujours EEex. Ne jamais copier ou renommer manuellement les exécutables ; après Steam Verify,
utiliser le flux Repair documenté dans [`docs/STEAM_INTEGRATION.md`](docs/STEAM_INTEGRATION.md).

## Licences et credits

Le code et la documentation originaux sont sous MIT (Gaurox), avec conservation des notices.
Le moteur d'origine conserve MIT (Gabriel / TheForgotten69). WeiDU est un executable GPL-2.0
distinct, accompagne de sa source dans les nouveaux packages. Les assets HD et les ressources
tiers ne sont pas couverts par MIT : voir [licences](docs/LICENCES.md) et
[politique des assets](docs/DISTRIBUTION_POLICY.md). Un credit visible au projet est facultatif.
La preparation de ces notices ne rend pas l'alpha publiable.

## Aide et rapports

Lire [`docs/RECOVERY.md`](docs/RECOVERY.md) et [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md). Un rapport de
bug contient `WeiDU.log` et les extraits utiles du log renderer, après suppression des chemins et
données personnels. Le protocole de sauvegarde est dans
[`docs/TEST_SAVE_COMPATIBILITY_FR.md`](docs/TEST_SAVE_COMPATIBILITY_FR.md).
