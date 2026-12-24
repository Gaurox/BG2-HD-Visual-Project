# Sauvegarde et restauration des installations BG2EE

## Référence avant désinstallation Steam et test r14 · 2026-12-19

- Snapshot complet indépendant **[2026-12-19-steam-dev-v19-before-r14-clean-test](../backups/bg2ee-installations/2026-12-19-steam-dev-v19-before-r14-clean-test/completed.json)** · `dev.tar`, 77 817 456 640 o, 62 667 fichiers / 1 737 dossiers ; SHA-256 relu `A69E87F26BECDF38657CB651BE241ECD1F025D6B27C504632569523A75324E84`. Présence et SHA de DLL v19, INI, catalogue sprites, manifeste effets et WED généré AR0516 vérifiés dans le TAR. Script de restitution inclus.
- Profil actif Documents BG2EE et Steam Cloud 257350 copiés et vérifiés séparément dans `backups/bg2ee-installations/2026-12-19-steam-dev-v19-before-r14-clean-test-profile/` · 894 + 96 fichiers, 323 837 648 o, [reçu par fichier](../backups/bg2ee-installations/2026-12-19-steam-dev-v19-before-r14-clean-test-profile/completed.json).
- Comparaison paquet r14 / dev : 24 359/24 360 destinations payload SHA compatibles ; 1 différence attendue `override/AR0516.WED` généré par 6000, SHA `182506C3…`, exact dans le plan r14. Trois atlas UI à propriétaires multiples correspondent au dernier ordre d'installation. 14/14 fichiers renderer installables, 5/5 fichiers Core Options, splash et 55/55 clés INI possédées concordent ; sample INI fourni pour l'installation. Aucun delta fonctionnel non intégré identifié. Détails `.work/r14-pre-uninstall-audit-20261219/`.
- Entrées sprites r14 détachées des liens physiques Steam : 13 379 fichiers / 6 864 886 689 o copiés indépendamment, SHA-256 de chaque fichier revérifié, aucun inode commun. Entrées effets et DLL v19 déjà indépendantes. [Référence fonctionnelle](measurements/sprite-final-v19-20261219-v1/README.md).
- Archive r14 et copie H: contrôlées par reçus, sidecar et tailles : 19 301 563 865 o `9F6027C6C35B90D23221C9A50FDC84DDDF45986C06698542D57C65E3C3F69B86`. [Procédure de qualification r14](../releases/BG2-HD-Upscale/docs/historique/QUALIFICATION_BETA2_R14.md). Désinstallation Steam autorisée après ces vérifications ; l'état dev complet est restaurable avec le snapshot ci-dessus.

## Base dev active

Décision du 2026-11-27. Utiliser l’installation Steam issue du test sur jeu neuf via `config://bg2ee_game_root`. Base de départ = BG2 HD alpha.19, Core actif, 624 composants dans `WeiDU.log`. Lancement via le bouton **Jouer** confirmé par l’utilisateur. Déployer les essais ciblés depuis le dépôt, jeu et InfinityLoader fermés.

Décision utilisateur du 2026-12-23 : le `dev.tar` du 2026-11-27 (204 001 566 720 octets) a été supprimé ; `vanilla.tar` et son `completed.json` restent. Snapshot dev de référence : [2026-12-19](#référence-avant-désinstallation-steam-et-test-r14--2026-12-19). Les commandes ci-dessous pour `2026-11-27_162618 --copy dev` ne s'appliquent plus ; pour le dev, pointer `$snapshot` vers `2026-12-19-steam-dev-v19-before-r14-clean-test`. `verify` sur `2026-11-27_162618` échouera, `dev.tar` étant absent. Le dev antérieur à la réinstallation Steam n'est donc plus restaurable ; [retour arrière](#redéployer-une-copie) depuis le snapshot du 2026-12-19. Chaque nouvelle sauvegarde utilise un dossier distinct.

Dev actif avant le test alpha.20 r17 · snapshot du 2026-12-05 **supprimé le 2026-12-23** · ancien `dev.tar` non compressé, 53 690 327 040 octets.

## Périmètre

| Copie | Dossier d’origine | Taille au 27 novembre 2026 |
|---|---|---:|
| Dev avant réinstallation Steam | `G:\SteamLibrary\steamapps\common\Baldur's Gate II Enhanced Edition` | 203 721 728 627 octets, soit 203,72 Go |
| Vanilla | `G:\AI\BG2_Vanilla_23534562` | 3 888 111 062 octets, soit 3,89 Go |

Les tailles additionnent tous les noms de fichiers, y compris les liens physiques. Les archives conservent les fichiers, leur arborescence, les dates de modification et les liens physiques internes à chaque copie. Un fichier lié à un dossier externe est archivé avec ses données. Les profils de jeu dans Documents, Steam Cloud, les raccourcis du Bureau et l’état du client Steam se gèrent séparément.

## Emplacement et commandes

PowerShell et Python 3.11 ou ultérieur.

```powershell
$outil = 'G:\AI\BG2_Upscale\pipeline\scripts\bg2ee_installation_snapshot.py'
$copies = 'G:\AI\BG2_Upscale\backups\bg2ee-installations'
$snapshot = Join-Path $copies '2026-11-27_162618'
```

Le dossier de sauvegarde est indépendant de la bibliothèque Steam, sur le volume `G:`. Chaque sauvegarde a son propre dossier. `completed.json` consigne le chemin d’origine, la taille et le SHA-256 de chaque TAR non compressé. Le script le publie après comparaison des inventaires source et relecture intégrale des archives. Un fichier `.partial` indique une opération inachevée.

Une copie du script est conservée à côté des archives. Pour restaurer depuis le dossier de sauvegarde seul, utiliser `$outil = Join-Path $snapshot 'bg2ee_installation_snapshot.py'`.

### Créer une nouvelle sauvegarde

Fermer BG2EE, InfinityLoader et Steam. Laisser les dossiers sélectionnés au repos pendant la copie.
Passer uniquement `--dev` pour sauvegarder Steam dev seul.

```powershell
$nouveauSnapshot = Join-Path $copies (Get-Date -Format 'yyyy-MM-dd_HHmmss')
python -B $outil backup `
  --dev "G:\SteamLibrary\steamapps\common\Baldur's Gate II Enhanced Edition" `
  --vanilla 'G:\AI\BG2_Vanilla_23534562' `
  --output $nouveauSnapshot
```

### Vérifier une sauvegarde

```powershell
python -B $outil verify --snapshot $snapshot
```

### Tester l’installateur sur un BG2EE neuf

1. Attendre la publication de `completed.json`. Désinstaller BG2EE depuis Steam.
2. Vérifier le dossier dev indiqué dans le tableau. Si Steam a laissé un dossier, le renommer à côté avant de réinstaller. La réinstallation part ainsi d’un chemin de jeu vide.
3. Lancer une fois la nouvelle installation depuis Steam et la fermer. Fermer Steam et InfinityLoader. Extraire le ZIP ci-dessous à côté de `Baldur.exe` et lancer `Install-BG2HD-GUI.exe`.
4. Si le lanceur propose EEex 1.2.0, sélectionner le dossier du jeu dans son installateur, puis saisir `1` pour `Minimal` dans le menu des composants. Fermer l’installateur BG2 HD une fois l’installation vérifiée.
5. L’alpha.19 cible BG2EE Steam 2.7.3.0 sous Windows x64. Relever le diagnostic du lanceur si le jeu ou EEex diffère des versions attendues.

```text
G:\AI\BG2_Upscale\releases\BG2-HD-Upscale\dist-local\0.1.0-alpha.19\BG2HD-0.1.0-alpha.19-windows-local-gui-r3.zip
```

### Redéployer une copie

Fermer Steam, BG2EE et InfinityLoader. Chaque commande vérifie l’archive, l’extrait dans un dossier temporaire sur le volume de destination, contrôle l’inventaire puis publie le dossier au chemin d’origine. Prévoir de la place pour la copie extraite en plus du dossier existant.

```powershell
python -B $outil restore --snapshot $snapshot --copy dev --replace
python -B $outil restore --snapshot $snapshot --copy vanilla --replace
```

`--replace` conserve le dossier déjà présent à côté, avec un suffixe `.avant-restauration-…`. Sans cette option, la destination doit être libre. Relancer le dev via son entrée Steam après restauration dans la bibliothèque. La copie vanilla de comparaison se lance via `LANCER_BG2EE_VANILLA.cmd` dans son propre dossier.

Pour redéployer une copie dans un autre dossier, donner un chemin libre avec `--destination`. Le dossier parent doit exister. Pour remettre en place le dev et ses chemins absolus, utiliser le chemin d’origine enregistré dans `completed.json`.

```powershell
python -B $outil restore --snapshot $snapshot --copy vanilla --destination 'G:\AI\BG2_Vanilla_Restauree'
```
