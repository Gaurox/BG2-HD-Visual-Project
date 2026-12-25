# Menu BG2 HD Options et installateur visuel · référence technique

Pas un document de préparation : [PROCHAINE_RELEASE.md](PROCHAINE_RELEASE.md).

[Manifeste candidat](../manifests/interface-installation-release-candidate.json). Base locale alpha.19. Cible Steam BG2EE 2.7.3.0, Windows x64, EEex officiel 1.2.0. Les essais de compatibilité reprendront à la finalisation. [Résultats acquis en développement](../../../docs/COMPATIBILITE_MODS.md)

## Menu BG2 HD Options

| Entrée de l’archive | Destination dans le jeu |
|---|---|
| `bg2hd/options/M_BG2HDO.lua` | `override/M_BG2HDO.lua` |
| `bg2hd/options/BG2HDOPT.menu` | `override/BG2HDOPT.menu` |
| `bg2hd/options/BG2HDOptions.dll` | `BG2HDOptions.dll` |
| `bg2hd/options/BG2HD-ContentWorker.ps1` | `BG2HD-ContentWorker.ps1` |

Compiler la DLL avec MSVC x64 depuis un terminal développeur x64. Exemple depuis la racine du dépôt. Le lien dynamique utilise les exports de `LuaProvider.dll` et `InfinityLoaderDLL.dll` épinglés dans le [contrat EEex](../manifests/dependency-bootstrap.json).

```powershell
$source = (Resolve-Path 'interface/menus-options-bg2ee/bg2hd-options/BG2HDOptions.cpp').Path
$sortie = New-Item -ItemType Directory -Force 'work/release-interface-prep/native'
Push-Location $sortie
try {
    cl.exe /nologo /std:c++17 /utf-8 /EHsc /O2 /MT /LD $source /link /Brepro /OUT:BG2HDOptions.dll
    if ($LASTEXITCODE) { throw 'Échec de compilation de BG2HDOptions.dll' }
    dumpbin.exe /exports BG2HDOptions.dll
} finally {
    Pop-Location
}
```

Le build ciblé a confirmé les exports `InitBindings` et `OpenBindings`. À la finalisation, reporter le SHA-256 et la taille de la DLL produite dans les métadonnées du paquet.

La projection à intégrer dans [le générateur TP2](../tools/Generate-BG2HD-Tp2.ps1) place ces quatre fichiers sous la responsabilité du **Core WeiDU #0**. Générer les copies après `bg2hd-steam.ps1 -Action Test` et avant `-Action Install` pour bénéficier de la sauvegarde et de la restauration WeiDU. `bg2hd/options/` contient les fichiers de lancement du menu. Les assets visuels continuent de suivre `content.json`. Tester la mise à jour et la désinstallation avec le jeu, InfinityLoader et le traitement différé des cinématiques arrêtés.

Le panneau est en anglais et s’ouvre au démarrage ou depuis Échap. L’accès via EEex prend le relais quand le bouton direct manque de place. Les réglages visuels prennent effet au redémarrage. Le composant cinématiques **#4300** est confié à WeiDU après fermeture du jeu. Les cartes HD apparaissent en lecture seule. L’ouverture rapide **#6000** est un choix de l’installateur. Les scripts `benchmark_maps.py` et `offline_pilot.py` appartiennent aux essais de développement.

r20 · **Installation → Custom Animations** affiche l’état WeiDU des 16 groupes sur trois pages.
La projection r20 injecte les descriptions anglaises et les identifiants depuis
`manifests/install-options.json` dans le Lua livré. **Fast Local Map Opening** affiche l’état de 6000.
Ces états sont en lecture seule en jeu.

## Bannière de lancement

Lancement du jeu · [Athkatla architecture-v3, PNG 1080p avec titre et logo](../../../visuels/bannieres/avec-titre-et-logo/athkatla-reconstitution-carte-hd-temple-gouvernement-architecture-v3-1080p-REF.png) · sélection `game_startup.reference_banner` dans le [candidat interface](../manifests/interface-installation-release-candidate.json). Le manifeste de démarrage alpha.17 conserve son image historique.

| Usage | Destination du PNG |
|---|---|
| Lancement du jeu via Steam et le raccourci HD | `bg2hd/startup/BG2HD-Startup.png` dans l’archive, `BG2HD-Startup.png` à la racine du jeu |
| Installateur visuel | Ressource `startup.png` dans `Install-BG2HD-GUI.exe` |

`build_alpha20_candidate.py` projette la référence du jeu. Pour un paquet local déjà assemblé, `python -B tools/project_game_startup.py <parent.zip>` contrôle la projection et `--stage <nouveau-dossier>` prépare les membres et checksums à remplacer. Comparer `BG2HD-Startup.png` au pin `startup_splash.image` et au total lanceur + PNG du manifeste de build. L’installateur visuel suit sa référence de panorama.

## Fond des menus en écran large

**Depuis la 1.0.0 r9 : fond refait depuis le BG2 classique**, [manifeste](../../../interface/menus-options-bg2ee/background-classic-20261224-v1/manifest.json), [lot livré](historique/RELEASES_1.0.0.md#r9--eeex-131-et-fond-des-menus--2026-12-25). Ce qui suit, script compris, décrit l’ancien fond, livré jusqu’à la r8 : ne plus le projeter.

Référence validée par l’utilisateur le 2026-11-27. ImageGen 3 400 × 2 400, dérivé de `BCKGRND.MOS` de LeUI 4.9.1 (skin BG2EE). Le [manifeste `GUIBG`](../../../interface/menus-options-bg2ee/background-imagegen-20261127-v1/manifest.json) épingle le PNG, la mosaïque 2 550 × 1 800, les pages 9080–9085 et leurs six atlas DXT5 ×4. Binaires conservés localement au chemin du candidat. Droits de redistribution à confirmer avant publication selon [`licenses-and-exclusions.json`](../manifests/licenses-and-exclusions.json).

```powershell
python -B releases/BG2-HD-Upscale/tools/prepare_menu_background_candidate.py --output work/release-menu-background
```

Le delta fournit 13 fichiers et le registre `iee-assets/ui-review-atlases.txt` fusionné. À la finalisation, projeter `content-delta.json` dans `content.json` du composant 120. Remplacer l’entrée du registre existant par celle du delta. Inclure `bg2hd/tools/MenuBackground-Component.tpa` dans le composant 120 après la copie des assets. Le patch ajuste uniquement le bloc standard `BACKGROUND` de `UI.MENU`. WeiDU 249 a vérifié la modification exacte du menu stock, sa restauration et la conservation du menu LeUI personnalisé.

## Installateur visuel

r20 · une coche par carte dans **Animations personnalisées**. Les 12 entrées qui partagent
leur composant WeiDU avec **Cartes HD** se synchronisent entre les deux rubriques.

r19 · **BG2 HD installé** et **Fermer** après réussite. À la réouverture, le contrôle du Core,
d’EEex, de WeiDU et du garde-fou de sauvegarde détermine l’état complet.
À la réouverture d’une installation partielle, l’interface affiche le nombre de composants présents
et **Compléter l’installation**.
Le libellé de fermeture suit l’interface française, indépendamment de la langue du jeu.

Compiler l’exécutable WinForms x64 avec le [script existant](../tools/Build-BG2HDGuiInstaller.ps1). Il embarque la bannière Athkatla `*-1080p-REF.png`, le script d’installation, la sélection des composants et `install-options.json`. Le catalogue inclus dans l’archive et celui embarqué dans l’exécutable proviennent de la même source.

```powershell
& releases/BG2-HD-Upscale/tools/Build-BG2HDGuiInstaller.ps1 -OutputDirectory work/release-interface-prep/gui
& releases/BG2-HD-Upscale/tools/Build-BG2HDGuiInstaller.ps1 -Uninstaller -OutputDirectory work/release-interface-prep/gui
```

Le second appel produit `Uninstall-BG2HD-GUI.exe`. Depuis la racine du jeu, il propose de retirer BG2 HD en gardant EEex et InfinityLoader ou de rétablir le jeu d’origine avec deux confirmations. L’exécutable embarque le lanceur PowerShell et le catalogue des 12 langues. Il utilise le moteur de retrait de l’installation présente.

Ajouter `Install-BG2HD-GUI.exe` et `Uninstall-BG2HD-GUI.exe` à la racine du futur paquet avec `Install-BG2HD.exe`, `Uninstall-BG2HD.exe` et `setup-bg2hd.exe`. Inclure les deux GUI et les quatre fichiers `bg2hd/options/` dans `BUILD-MANIFEST.json` et `checksums.sha256`. Le catalogue reste `bg2hd/manifests/install-options.json` dans le paquet.

À la finalisation, intégrer ces fichiers au staging de [Build-BG2HD-LocalReproducible.ps1](../tools/Build-BG2HD-LocalReproducible.ps1) ou à la projection d’un [reconditionnement local](../tools/repack_local_candidate.py). Générer le TP2 et le miroir de métadonnées pour la version choisie. Étendre [le contrôle Phase 6B](../tools/Test-BG2HD-Phase6BPackage.ps1) aux cinq nouvelles entrées et à la correspondance des catalogues.

## Essais à la finalisation

- Paquet compilé sur un jeu propre avec le GUI et avec le lanceur texte. Vérifier la détection Steam, le bootstrap EEex et les parcours Core seul, complet et personnalisé.
- Menu BG2 HD au démarrage et depuis Échap. Vérifier le bouton direct, l’accès EEex, l’anglais en jeu français et la persistance des réglages.
- Vérifier l’application de l’option cinématiques dans les deux sens après fermeture, puis les cycles mise à jour, réparation et désinstallation.
- Reprendre la matrice des refontes d’interface consignée dans [la documentation de compatibilité](../../../docs/COMPATIBILITE_MODS.md).
- Vérifier `GUIBG` dans le sélecteur et les options à 16:9, puis le retour aux marges stock après désinstallation du composant 120.
