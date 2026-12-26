# BG2 HD Visual Project 1.0.0

Mod graphique HD non officiel et gratuit pour *Baldur's Gate II: Enhanced Edition*. Il refait les cartes,
l'eau, les décors animés, les créatures, les effets de sorts, l'interface et les cinématiques, en gardant le
style d'origine. Les règles, les quêtes et les dialogues ne changent pas.

## Ce qu'il vous faut

- **Baldur's Gate II: Enhanced Edition sur Steam, version 2.7.3.0**, sous Windows 64 bits. Les versions GOG,
  Beamdog, Mac, Linux et Steam Deck ne sont pas prises en charge.
- **Environ 70 Go libres** sur le disque du jeu pendant l'installation : 19 Go pour le ZIP, 24 Go une fois
  extrait et 25 Go de fichiers installés. Il en reste environ 50 Go après suppression du ZIP.
- Une carte graphique NVIDIA ou AMD est conseillée. Avec une puce Intel, le décor peut s'afficher mal
  ([détails](KNOWN_ISSUES.md#français)).
- **EEex 1.2.0 ou 1.3.1.** Inutile de l'installer vous-même : s'il manque, l'installeur propose de télécharger
  la version 1.2.0 officielle.

## Installer

1. Fermez le jeu. Faites une copie de vos sauvegardes : `Documents\Baldur's Gate II - Enhanced Edition\save`.
2. Dans Steam, clic droit sur le jeu, **Gérer**, puis **Parcourir les fichiers locaux**. Le dossier qui s'ouvre
   contient `Baldur.exe`.
3. Extrayez **tout** le ZIP dans ce dossier, à côté de `Baldur.exe`. Ne l'extrayez pas dans `override`.
4. Lancez `Install-BG2HD-GUI.exe`.
5. Gardez **Complète**, ou prenez **Personnalisée** pour choisir les éléments à installer.
6. Cliquez sur **Installer BG2 HD**. Si EEex manque, acceptez son téléchargement : il s'installe tout seul.
7. À la fin, lancez le jeu depuis Steam, comme d'habitude.

L'installation prend quelques minutes, plus sur un disque dur. Les programmes ne sont pas signés : Windows peut
afficher un avertissement au premier lancement. `Install-BG2HD.cmd` fait la même installation en mode texte.

**Gardez le dossier `bg2hd`** tant que le mod est installé : il sert aux réglages, à la réparation et au retrait.
Le ZIP peut être supprimé.

## Avec d'autres mods

L'ordre d'installation compte, et il dépend du mod. Trente et un mods ont été essayés : voir
[Autres mods](docs/COMPATIBILITY.md#français) pour l'ordre à suivre, et [le site](https://bg2hd.gaurox.dev/fr/mods) pour le détail.

Vous voulez des modules facultatifs d'EEex ? Installez EEex avec ces modules **avant** BG2 HD.

## Régler dans le jeu

Ouvrez **Options BG2 HD** depuis les options du menu principal ou depuis le menu Échap. Vous pouvez activer ou
couper les créatures HD, leur animation à 30 images par seconde, les effets, les décors animés et les scènes
personnalisées. Redémarrez le jeu pour appliquer. Le changement des cinématiques se fait à la fermeture du jeu.
Les cartes HD se choisissent dans l'installeur.

## Mettre à jour

Depuis la bêta ou une autre version :

1. Retirez l'ancienne version avec **son propre** désinstalleur, en choisissant **Conserver EEex**.
2. Supprimez l'ancien dossier `bg2hd`.
3. Installez la nouvelle version comme ci-dessus.

Si d'autres mods avaient été installés après la bêta, réinstallez-les : le retrait des anciennes versions
pouvait abîmer leurs dialogues.

## Retirer

1. Fermez le jeu et lancez `Uninstall-BG2HD-GUI.exe`.
2. Choisissez :
   - **Conserver EEex** : retire BG2 HD seulement. À prendre si d'autres mods utilisent EEex, ou avec EET.
   - **Rétablir le jeu d'origine** : retire aussi EEex. Les mods qui en dépendent ne marcheront plus.
3. Une fois le retrait terminé, vous pouvez supprimer le dossier `bg2hd` et les fichiers extraits du ZIP.

N'effacez pas `bg2hd` avant le retrait. Ne renommez pas `Baldur.exe` ni `BaldurReal.exe`.

## Un problème ?

Regardez d'abord les [problèmes connus](KNOWN_ISSUES.md#français) et le [dépannage](docs/RECOVERY.md#français).
Sinon, écrivez sur <https://github.com/Gaurox/BG2-HD-Visual-Project/issues>, en français ou en anglais. C'est
aussi l'adresse pour toute demande de crédit, de correction ou de retrait.

## Crédits

- BG2 HD Visual Project : Gaurox.
- Moteur de rendu : adapté d'[InfinityEngine-Enhancer](https://github.com/TheForgotten69/InfinityEngine-Enhancer),
  de TheForgotten69, avec des shaders de [Dshaders](https://github.com/dtiefling/dshaders).
- [EEex](https://github.com/Bubb13/EEex), de Bubb13, et [WeiDU](https://github.com/WeiDUorg/weidu).

Mod de fans, sans affiliation avec Beamdog, Wizards of the Coast ni Steam. Il demande une copie légale du jeu et
ne contient pas ses programmes. [Licences](docs/LICENCES.md).
