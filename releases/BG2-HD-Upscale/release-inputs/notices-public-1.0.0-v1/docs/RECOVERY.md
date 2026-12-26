# Troubleshooting — BG2 HD 1.0.0

[Français](#français)

Before anything else, close the game and InfinityLoader. Do not copy or rename `Baldur.exe` or `BaldurReal.exe` by hand.

| Problem | What to do |
|---|---|
| Installation stopped | Run `Install-BG2HD-GUI.exe` again: it picks up where it left off. |
| Installer says the game is incompatible | In Steam: right-click the game, Properties, Installed Files, verify the files. Then run the installer again. Only version 2.7.3.0 is accepted. |
| BG2 HD is gone after Steam verified the files | Steam restored its own `Baldur.exe`. Run the installer again to repair BG2 HD. |
| EEex "not compatible" | Uninstall EEex with `setup-EEex.exe`, then run the BG2 HD installer: it will install the right version. If other mods came after EEex, back up the game folder first. |
| EEex cannot be downloaded or installed | Check your connection and your antivirus. You can also download EEex 1.2.0 from <https://github.com/Bubb13/EEex/releases> and select that file in the installer. |
| "Visual C++ x64 required" | Install Microsoft Visual C++ x64 from <https://aka.ms/vs/17/release/vc_redist.x64.exe>, then run the installer again. |
| Terrain cut into rectangles | See Intel graphics chip in the [known issues](../KNOWN_ISSUES.md). |
| Removal stopped | Run `Uninstall-BG2HD-GUI.exe` again, or reinstall BG2 HD over it. |

## Report a problem

Write to <https://github.com/Gaurox/BG2-HD-Visual-Project/issues> with:

- what you were doing, and in which area;
- your other mods and your graphics card;
- these files from the game folder, if they exist: `WeiDU.log`, `SETUP-BG2HD.DEBUG`, `InfinityEngine-Enhancer.log`,
  `InfinityLoader-startup.log`.

That page is public. `InfinityLoader-startup.log` contains your Windows user name: replace it before attaching the file,
and check the others.

## Français

Avant tout, fermez le jeu et InfinityLoader. Ne copiez pas et ne renommez pas `Baldur.exe` ni `BaldurReal.exe` à la main.

| Problème | Que faire |
|---|---|
| L'installation s'est arrêtée | Relancez `Install-BG2HD-GUI.exe` : il reprend où il en était. |
| L'installeur dit que le jeu est incompatible | Dans Steam : clic droit sur le jeu, Propriétés, Fichiers installés, vérifier les fichiers. Relancez ensuite l'installeur. Seule la version 2.7.3.0 est acceptée. |
| BG2 HD a disparu après une vérification par Steam | Steam a remis son propre `Baldur.exe`. Relancez l'installeur pour réparer BG2 HD. |
| EEex « pas compatible » | Désinstallez EEex avec `setup-EEex.exe`, puis lancez l'installeur de BG2 HD : il posera la bonne version. Si d'autres mods ont été installés après EEex, sauvegardez d'abord le dossier du jeu. |
| EEex ne se télécharge pas ou ne s'installe pas | Vérifiez votre connexion et votre antivirus. Vous pouvez aussi télécharger EEex 1.2.0 sur <https://github.com/Bubb13/EEex/releases> et choisir ce fichier dans l'installeur. |
| « Visual C++ x64 requis » | Installez Microsoft Visual C++ x64 depuis <https://aka.ms/vs/17/release/vc_redist.x64.exe>, puis relancez l'installeur. |
| Terrain découpé en rectangles | Voir Puce graphique Intel dans les [problèmes connus](../KNOWN_ISSUES.md#français). |
| Le retrait s'est arrêté | Relancez `Uninstall-BG2HD-GUI.exe`, ou réinstallez BG2 HD par-dessus. |

### Signaler un problème

Écrivez sur <https://github.com/Gaurox/BG2-HD-Visual-Project/issues> en indiquant :

- ce que vous faisiez, et dans quelle zone ;
- vos autres mods et votre carte graphique ;
- ces fichiers du dossier du jeu, s'ils existent : `WeiDU.log`, `SETUP-BG2HD.DEBUG`, `InfinityEngine-Enhancer.log`,
  `InfinityLoader-startup.log`.

Cette page est publique. `InfinityLoader-startup.log` contient votre nom d'utilisateur Windows : remplacez-le avant de
joindre le fichier, et vérifiez les autres.
