# Nexus Mods — compatibilité antivirus des archives BG2 HD Visual Project

Mémoire technique du 2026-12-22. Objet : auditer ultérieurement un ZIP final du projet sur demande,
réduire les quarantaines Nexus évitables et isoler les détections avant diffusion.

## r9 · une détection Microsoft sur la DLL (2026-12-25)

- [Reçu r9](../manifests/local-archive-1.0.0-r9-area-animations-x2-splash.json) · SHA-256 `D027A83D…13F3`. Six fichiers distincts changés depuis la r5, envoyés avec l'accord de l'utilisateur ; les autres programmes et scripts sont identiques à la r5. ZIP non soumis.
- **`InfinityEngine-Enhancer.dll` `F069E829…` : [1/70](https://www.virustotal.com/gui/file/f069e829d01b135e614011ee57ba842d2ee0f2cb5f32267ac8a3f42d9afe1ac1), Microsoft `Trojan:Win32/Wacatac.B!ml`** (modèle statistique). DLL r1 à r8 `CF386A23…` : 0/70. Seul changement de code : recherche par signature de l'attente 60 FPS d'EEex. Faux positif probable, non confirmé par Microsoft. DLL candidate sans restes de la bêta `00A9D257…` : [1/70](https://www.virustotal.com/gui/file/00a9d2573d38feb004c2c0ce0e012998eb9ffef3afaaaeee31a4600827c5f83f), même alerte. DLL v2 `2A3AA91C…` : [0/68](https://www.virustotal.com/gui/file/2a3aa91ca7cfd34a730cf434ff7cac7d309441436dad813c0d40638a39b55b87), Microsoft compris (2026-12-26) : **livrée dans la r10**, seul programme changé depuis la r9.
- GUI `52C28021…` [0/70](https://www.virustotal.com/gui/file/52c2802108f5ce08ca54fe536184a677586714f6e0854f0091320760337f1a8b) ; `Install-BG2HD.ps1` [0/61](https://www.virustotal.com/gui/file/324cb6a9a002c562114562c8d2db06bd637924cde26e13c4dea25ac7083a6910) ; `bg2hd-steam.ps1` [0/63](https://www.virustotal.com/gui/file/33d5747e71fc38d769da461fc4994345469ebc7cc54f5654225e7cee58cd3a5e) ; `bg2hd-renderer.ps1` [0/62](https://www.virustotal.com/gui/file/4a7e0f469213420e7fcf12051be1ba83f9823caa20f4a5193fe7490e2662c799) ; `bg2hd-install-selection.ps1` [0/62](https://www.virustotal.com/gui/file/b83e0ae6fb421a9ea27a0cc9e68874521c996942611d3a066e063abc3847d071).
- Defender local (signatures du 2026-12-24) sur les six : aucune menace.
- Envoi par navigateur : un captcha peut apparaître, à valider par l'utilisateur.

## r5 · fichiers modifiés sans détection (2026-12-23)

- [Reçu r5](../manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json) · SHA-256 `FDE0228B848EAB45C15A86DC4A272E4FF2170E4D903DA4581E6E80BFCAC0201B`. VT : GUI installation/désinstallation `48EFFC5F…0244D2` [0/70](https://www.virustotal.com/gui/file/48effc5f8e7b0d009af123a155f57a3209765ed1560c2d3a8b98213c510244d2), `Install-BG2HD.ps1` `14500535…59A6CF` [0/61](https://www.virustotal.com/gui/file/1450053536a0ccf27a92521b654a5f9af8eef78311491c26c7f64304c659a6cf). Autres exécutables et scripts identiques à r3 (0 verdict).
- Defender (signatures 1.467.135.0) sur les programmes, scripts et textes extraits du ZIP : aucune menace. AMSI sur les 14 scripts : rien détecté.
- Point sensible nouveau : lancement silencieux (`-s`) de l’installeur EEex officiel, après accord, SHA-256 vérifié, fenêtre WeiDU visible. ZIP complet non soumis à VT/Nexus.

## r3 · fichiers modifiés sans détection (2026-12-23)

- [Reçu r3](../manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json) · SHA-256 `8A32FABF3C086414F0B7C0373039FDA181313BBAE9B7837BE177D3F39BA664EB`. VT : GUI `825422E9…E0BBFB` 0/69, `Install-BG2HD.ps1` `48F319FC…B99EE4` 0/62, `bg2hd-steam.ps1` `23C65C7F…51AFAF9` 0/63, `BG2HD-ContentWorker.ps1` `9C20F994…E4F104` **0/61** (r2 : 1/62 Microsoft). Autres exécutables identiques à r2. **Les 21 fichiers exécutables de r3 (EXE, DLL, `.cmd`, `.ps1`) sont tous à 0 verdict antivirus.** Derniers scripts soumis : `Invoke-BG2HDGui` 0/61, `bg2hd-map-events` 0, `bg2hd-effect-storage` 0/61, `bg2hd-map-opening` 0/61, `Test-BG2HD-AR0413Contract` 0, `Test-BG2HD-FutureSaveCompatibility` 0. Avis IA « suspicious » de NICS Lab (hors compteur antivirus) sur `bg2hd-map-opening`, et en r2 sur `bg2hd-steam` et `bg2hd-renderer`. ZIP complet non soumis à VT/Nexus.

## r2 · binaires sans détection (2026-12-23)

- [Reçu r2](../manifests/local-archive-1.0.0-r2-area-animations-x2-splash.json) · SHA-256 `924AD1FEFA6289FFD24A1B0B345673E232E4AAEF448426E9F1D922AEA1E65FDA`. Zéro archive imbriquée ; WeiDU 251 sans UPX et sources (291 fichiers) ; tous les EXE/DLL remplacés à 0 sur VirusTotal (un script signalé, ci-dessous), renderer et expandeur r1 (0/70) conservés. ZIP complet non soumis à VirusTotal/Nexus. [Suivi](NEXUS_ANTIVIRUS_REMEDIATION.md).

- Contrôle des membres exécutables du ZIP r2 : 21 fichiers (7 EXE/DLL, 2 `.cmd`, 12 `.ps1`), SHA conformes à `checksums.sha256`, aucun PE sous une autre extension, Defender 0. Rapports VT de moins de 3 h sur ces SHA : 6 PE distincts 0/70, 2 `.cmd` 0. Relance d’analyse des PE non faite (captcha).
- Scripts `.ps1` r2 sur VT (2026-12-23) : `Install-BG2HD` 0/61, `bg2hd-steam` 0/54, `bg2hd-renderer` 0/62, `bg2hd-config` 0/62, `bg2hd-install-selection` 0/61. **`BG2HD-ContentWorker.ps1` `1592CEA1…69B143` : 1/62, Microsoft `Trojan:Script/Wacatac.C!ml`** ([rapport](https://www.virustotal.com/gui/file/1592cea1003253ee0498c94fd93399b45145614f3ee720a24b3a0d4d2a69b143)) ; fichier identique en r1, jamais analysé avant ; Defender local 0. Non soumis : `bg2hd-map-events`, `Invoke-BG2HDGui`, `bg2hd-effect-storage`, `bg2hd-map-opening`, 2 `tools/Test-*.ps1`.

## r1 · packaging adapté (2026-12-22)

- [ZIP 1.0.0 r1 x2 splash et reçu](../manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json) · 19 305 427 567 o (+3 858 802 o sur r15), 24 581 membres ; SHA-256 `B1E760923A8AD291FE06280BC21BA0AC26C246AECFC8B845633E824092250D84`.
- Zéro archive imbriquée (extensions et signatures des 24 581 membres), zéro membre chiffré et zéro doublon, sources WeiDU officielles extraites (264 fichiers), EXE WeiDU officiel inchangé. [Inventaire et SHA](../manifests/weidu-source-inventory.json).
- ZIP runtime retiré, dépendance et composant WeiDU 2999 retirés ; 229 `.grouped` dédupliqués par zone (1 327 855 995 o, 82 298 853 o dédupliqués), quatre groupes existants conservés, AR0516 brut. Index historiques conservés car le DLL r16 les utilise comme marqueurs ; `EnableProgressiveAreaAnimation=false` (voie expérimentale ZIP). [Inventaire](../manifests/area-animation-grouped-1.0.0-r1.json), `release-inputs/area-animation-grouped-1.0.0-r1/` sur G:.
- Lecteur natif C++ `AreaAnimationArchive` : 229 zones / 18 131 frames, décodage RGBA octet pour octet identique au ZIP parent, CRC vérifiés. Phase 6B réussie ; installation Steam Clean reste à qualifier.
- Rapporteur bêta retiré ; 9 EXE/DLL. Defender `MpCmdRun -Scan -ScanType 3 -File <dossier> -DisableRemediation` : 28 fichiers de code, aucune menace, code 0, plateforme 4.18.26110.10-0. VirusTotal/Nexus : aucune soumission de la nouvelle archive. Le risque WeiDU officiel signalé persiste.
- Générateur `tools/prepare_final_r1_area_x2.py` + `tools/project_nexus_final_r1.py` ; préserver le SHA du tarball amont lors de l'extraction. Les générateurs bêta restent historiques.
- Bootstrap EEex : téléchargement officiel optionnel, après accord utilisateur et vérification SHA-256. Documenter le besoin auprès de Nexus et fournir le code source si demandé conformément aux [File Submission Guidelines](https://help.nexusmods.com/article/28-file-submission-guidelines).

## Audit multi-moteurs et résolution des détections

- [NEXUS_ANTIVIRUS_REMEDIATION.md](NEXUS_ANTIVIRUS_REMEDIATION.md) : résultats r1 par SHA, causes possibles, chantiers de correction, démarches éditeurs et journal des essais. Cette page fait autorité pour le suivi des détections après fabrication de r1.

## Règles observées chez Nexus

Sources officielles : [Virus Scanning](https://help.nexusmods.com/article/128-anti-virus-false-positives),
[Why has my mod been quarantined?](https://help.nexusmods.com/article/117-file-scan-statuses),
[File Submission Guidelines](https://help.nexusmods.com/article/28-file-submission-guidelines).

| Risque | Comportement / réponse |
|---|---|
| ZIP ou 7z standard | Formats recommandés ; privilégier un ZIP lisible, non chiffré, avec membres extractibles et CRC corrects. |
| Archive imbriquée (ZIP, 7z, TAR.GZ…) | Nexus indique que ces uploads sont refusés ; distribuer le contenu décompressé ou des téléchargements séparés. |
| En-têtes illisibles / archive protégée | Bloque l'inspection ; reconstruire avec un format standard si nécessaire. |
| EXE, DLL, scripts d'installation, archive auto-extractible | Peuvent déclencher la revue de sécurité ; inventorier et justifier chaque binaire. Les EXE légitimes sont acceptables mais analysés. |
| Détections VirusTotal | Plusieurs moteurs peuvent signaler un outil légitime. Nexus peut mettre en quarantaine ; seuil de déclenchement précis non publié. |
| Taille | Formulaire Nexus observé : 20 GB maximum **par fichier** le 2026-12-22. Vérifier la limite effective lors du futur upload, notamment ZIP64 et variantes x2/x4. |

État du fichier dans l'onglet **Files** : vert = contrôles internes + VirusTotal réussis ; bleu =
contrôles internes réussis, VirusTotal indisponible ; blanc = non analysé ; jaune = en cours,
indisponible au téléchargement ; rouge = quarantaine, revue nécessaire. L'en-tête du mod agrège les états.

## Retour d'expérience — Classic Style Portraits (mod distinct)

Publication Nexus [#184](https://www.nexusmods.com/baldursgate2ee/mods/184?tab=files), v1.0.0.

- ZIP initial 28 532 113 octets, 182 membres ; SHA-256 `5e8578b8f3ffce81c18b9a4bf90daac437ae1f7569ef1bdb14533b6306006474`.
  [Rapport VirusTotal](https://www.virustotal.com/gui/file/5e8578b8f3ffce81c18b9a4bf90daac437ae1f7569ef1bdb14533b6306006474) : 2/68 détections (Google et Ikarus `Trojan.Win64.Krypt`) ; Nexus rouge, téléchargement bloqué.
- Onglet VirusTotal **Relations → Bundled Files** : `setup-classic-style-portraits.exe`, 3/70 détections à la date du rapport.
  [Rapport du binaire](https://www.virustotal.com/gui/file/ad70f5897a6d0ba4b0d226f845a9b14cf345f56cc9697ca8d05cac9fe4932c1a).
- Provenance vérifiée : téléchargement indépendant des trois variantes Windows de la [release officielle WeiDU 249](https://github.com/WeiDUorg/weidu/releases/tag/v249.00). L'EXE local = `WeiDU-Windows-249-amd64.zip/WeiDU-Windows/weidu.exe` octet pour octet (1 364 992 octets). Hypothèse de faux positif étayée ; identité officielle et compteur VirusTotal seuls ne prouvent pas l'innocuité.
- Autre incompatibilité certaine avec les règles publiées : ZIP contenant `weidu-v249.00.tar.gz` (sources GPL). Correction : 264 fichiers source extraits, notices et EXE identiques ; ZIP corrigé 445 membres, aucun conteneur d'archive imbriqué détecté par extension, CRC correct.
- SHA-256 du ZIP corrigé `18947687f7c33d2660e4e39c480674fd4764fb32cb95905515c07a45a8fd34c3`. Nexus : **Update existing file** + **Archive existing file**, version 1.0.0 conservée. Résultat final 2026-12-22 : toujours rouge ; [nouveau rapport VirusTotal](https://www.virustotal.com/gui/file/18947687f7c33d2660e4e39c480674fd4764fb32cb95905515c07a45a8fd34c3) 2/67 (mêmes Google et Ikarus), EXE toujours 3/70 ; TP2 0/54. L'extraction du tarball règle la structure mais ne suffit pas pour l'alerte binaire.
- Autres exécutables officiels WeiDU 249 déjà téléchargés et identifiés par hash : [x86](https://www.virustotal.com/gui/file/410680af33ec47a5d1078b20ef66658ac62250b86fecb0a4fbbbfa684ae40794) 1/70 ; [x86-legacy](https://www.virustotal.com/gui/file/f6670692465ec8c94b4546619c9d68692cb1b51500a7e41a54ea8104e92a7531) 2/70. Rapports consultés le 2026-12-22 ; aucune variante 249 observée avec zéro détection. Revue Nexus du fichier officiel ou traitement du faux positif auprès des éditeurs antivirus à privilégier ; éviter les repackagings répétitifs sans changement pertinent.
- Comparaison Nexus 2026-12-22 : [IWDEE-UI-BGEE v1.9](https://www.nexusmods.com/baldursgate2ee/mods/102?tab=files), 30/06/2026, statut vert ; [rapport](https://www.virustotal.com/gui/file/82caba69e31f301afc3e01003fa47e1c5e984d2893165adf99617443ceb120d4/relations) sans détection de l'archive, scan vieux d'environ cinq mois, installeur SHA-256 **identique** à notre WeiDU AMD64 signalé 3/70. Méthode de validation Nexus de cet ancien upload inconnue. [Party Stash EE v1.2.2](https://www.nexusmods.com/baldursgate/mods/134?tab=files), 25/10/2026, statut vert ; auteur indique explicitement fournir le mod sans EXE sur Nexus en raison du blocage, WeiDU à obtenir séparément. [WL House Rules](https://www.nexusmods.com/baldursgate2ee/mods/110?tab=description) demande également de télécharger WeiDU ou réutiliser un installeur existant. Ce sont des précédents de distribution, pas une preuve d'exemption générale ou d'acceptation automatique d'un futur ZIP.
- Autres contre-exemples vérifiés (badge Nexus vert, exécutable inclus confirmé via VirusTotal Relations) : [A Moment With Imoen](https://www.nexusmods.com/baldursgate2ee/mods/170?tab=files), [rapport](https://www.virustotal.com/gui/file/32cb27174e3b9c13204eda5227fd14434ad6bf8286d9fec815e7878a42ea7dd4) datant de huit jours, 2/50 **mêmes Google/Ikarus et même SHA WeiDU AMD64** ; [ZSTweaks](https://www.nexusmods.com/baldursgate2ee/mods/104?tab=files), [rapport](https://www.virustotal.com/gui/file/3fd4012c753a45bf44bc717a7fcd30d54d79d842eb7e3efb08234bbdd6a76c13) datant d'un mois, 2/64 et même SHA WeiDU ; [Morte the Familiar](https://www.nexusmods.com/baldursgate2ee/mods/183?tab=files), [rapport](https://www.virustotal.com/gui/file/7f8ec42c9d957a649ccfac746fea5e4df8243e3506656be30fe700394e9fe415) du 19/12/2026, 1/56, autre EXE signalé 3/50 ; [Randomizer](https://www.nexusmods.com/baldursgate/mods/107?tab=files), [rapport](https://www.virustotal.com/gui/file/eac170f6521353f25a4ecdd92d994ffaa57bab61ad582049dd6188c73ee6765b) sans détection de l'archive, EXE signalé 4/70. Les badges verts ne révèlent pas si la décision fut automatisée ou manuelle. L'exemple Imoen établit qu'une archive avec les deux mêmes détections et le même binaire peut être autorisée par Nexus.

## Risques concrets du BG2 HD Visual Project

Le contrat actuel de [WeiDU](../../../licenses/WEIDU-SOURCE.md) épingle **exactement le même EXE** que le
mod de portraits (`ad70f5897a6d0ba4b0d226f845a9b14cf345f56cc9697ca8d05cac9fe4932c1a`). Le risque de
détection est donc directement pertinent pour `setup-bg2hd.exe`.

- [`tools/Copy-BG2HD-LicenseFiles.ps1`](../tools/Copy-BG2HD-LicenseFiles.ps1) vérifie actuellement le tarball source SHA-256 `c32725ce34d5b3f9d23094db79a5eede079eaf9e69622306f51b8cd5373b8595` puis le place dans `sources/weidu-v249.00.tar.gz`. Modifier cette chaîne lors d'une demande de correction du packaging Nexus : vérifier le tarball officiel, extraire intégralement dans `sources/weidu-v249.00/`, garder les notices et instructions de build ; mettre à jour le contrat source et les checksums avant création du nouveau ZIP. Ne pas supprimer la source GPL correspondante.
- Audit spécifique sur tous les EXE/DLL/script réellement contenus dans le ZIP, notamment `setup-bg2hd.exe`, `Install-BG2HD*.exe`, `Uninstall-BG2HD*.exe`, `BG2HD-Splash.exe`, renderer natif et dépendances, scripts PowerShell/lanceurs et bootstrap. Les opérations de téléchargement, modification du jeu, hooks, démarrage Steam et restauration peuvent être signalées par heuristique ; vérifier leur comportement et provenance au cas par cas.
- Sources de provenance : [LICENSES](LICENCES.md), [bootstrap](DEPENDENCY_BOOTSTRAP.md), [build](INSTALLER_AND_UPSCALE_WORKFLOW.md), [distribution](DISTRIBUTION_POLICY.md) et manifestes **du ZIP audité** (`BUILD-MANIFEST.json`, `checksums.sha256`, `bg2hd/manifests/runtime-compatibility.json`, `renderer-bundle.json` selon layout). Les recettes locales peuvent différer du ZIP final. EEex et InfinityLoader sont des prérequis externes selon le contrat de diffusion.
- [MANIFESTS — r11/r12](MANIFESTS.md#installeur-x2-ou-x4-animations-de-décor--beta2) : Defender sans détection sur les 9/10 binaires de certaines anciennes révisions ; couverture limitée à ces SHA et à Defender. r15 x2 splash : 19 301 568 765 octets, proche du plafond observé de 20 GB. Mesurer chaque variante finale.
- Les archives de données propres au moteur (textures, animations et caches groupés) ont un contrat runtime. Identifier le format réel par signature et usage ; ne pas assimiler automatiquement un conteneur propriétaire à un ZIP standard. Toute modification d'un format runtime exige vérification de compatibilité correspondante.

Inventaire ciblé du ZIP local r15 x2 splash (2026-12-22, 24 076 fichiers) : deux membres avec extension d'archive.

| Membre | Taille (octets) | Adaptation envisageable |
|---|---:|---|
| `sources/weidu-v249.00.tar.gz` | 755 016 | Extraction des sources lors du packaging, adaptation du contrat GPL et de `Test-BG2HD-Phase6BPackage.ps1`. |
| `bg2hd/payload/animation-shared-archive/AreaAnimations-X4.zip` | 1 316 034 295 | Véritable ZIP runtime ; composant WeiDU 2999, copie vers `iee-assets/area-animation-pack/`. Le moteur utilise des offsets `AAX4RUN1` liés à sa taille et au CRC du registre : pas d'extraction brute. Convertir en caches par zone `AAX4GRP1` (`.grouped`) déjà supportés par `engine/InfinityEngine-Enhancer/source-patchee/src/iee/core/area_animation_archive.h` et utilisés sur certaines zones ; ou reconstruire un pack de données natif, avec index régénérés. Comparer volume, intégrité des frames, temps de chargement, installation/migration/retrait. |

Option de conversion groupée : réutiliser les recettes `tools/prepare_beta2_r6.py` et `pipeline/recipes/ar2804-waterfall-seam-x2-20261210-v1/build.py` (référence format). Ne retirer le ZIP partagé et sa dépendance 2999 qu'une fois toutes les zones concernées converties et vérifiées. Alternative de distribution : ZIP partagé fourni comme fichier Nexus distinct, avec installateur adapté pour gérer ce fichier requis. Aucun build ou changement runtime effectué lors de cet inventaire.

### Impact estimé de la conversion groupée (r15 x2)

Lecture des index `AAX4RUN1` du ZIP, sans recompilation : 229 zones restantes, 18 131 frames,
quatre `.grouped` déjà présents ; 994 303 242 o de données référencées uniques globalement.

| Layout projeté | Octets installés (tables comprises) | Écart |
|---|---:|---:|
| ZIP partagé + index concernés | 1 317 055 127 | Référence |
| `.grouped` sans déduplication | 1 410 154 848 | +93 Mo |
| `.grouped` avec déduplication par zone des couples (offset, taille) | 1 327 855 995 | **+11 Mo** |

- Taille distribuée : le ZIP partagé seul occupe 689 795 117 o comprimés dans le ZIP extérieur. L'écart de taille du ZIP final reste à mesurer.
- Plus gros groupe projeté sans déduplication : 80 473 632 o, sous la limite runtime de 128 Mio.
- En jeu : pixels, masques, dimensions, CRC et séquences identiques à données constantes ; aucun changement visuel attendu. Chargement par zone potentiellement plus rapide, grâce à la lecture groupée ; FPS en régime établi a priori inchangés. Mesurer les temps de chargement, la consommation mémoire et les FPS sur les mêmes zones de référence.
- RAM : table de frames et tampon de lecture de 1 Mio par archive groupée active.
- Une conversion vers un vrai pack de données binaire global sans duplication inter-zone pourrait réduire le volume installé si les offsets sont régénérés ; contrat runtime à qualifier.

## Analyse ciblée d'un ZIP final (lecture seule)

Résoudre l'archive demandée via les chemins `config://` / reçus release, journaliser son chemin, taille,
SHA-256 et variante ; aucune reconstruction ou modification d'une release historique nécessaire pour l'analyse.

```powershell
$zipPath = '<chemin absolu du ZIP candidat>'
Get-Item -LiteralPath $zipPath | Select-Object Name, Length
Get-FileHash -LiteralPath $zipPath -Algorithm SHA256
```

Inventaire rapide de la table ZIP, sans décompresser les ressources volumineuses :

```powershell
@'
import collections, hashlib, pathlib, sys, zipfile
p = pathlib.Path(sys.argv[1])
archive_ext = {'.zip', '.7z', '.rar', '.tar', '.gz', '.tgz', '.bz2', '.xz', '.cab', '.iso'}
executable_ext = {'.exe', '.dll', '.sys', '.scr', '.com', '.msi', '.bat', '.cmd', '.ps1', '.vbs', '.js', '.jse', '.wsf', '.sh', '.py', '.pl', '.lua'}
with zipfile.ZipFile(p) as z:
    entries = [e for e in z.infolist() if not e.is_dir()]
    print('files', len(entries), 'uncompressed_bytes', sum(e.file_size for e in entries))
    print('compression_methods', collections.Counter(e.compress_type for e in entries))
    print('encrypted', [e.filename for e in entries if e.flag_bits & 1])
    for e in entries:
        suffix = pathlib.PurePosixPath(e.filename.lower()).suffix
        if suffix in archive_ext:
            print('NESTED_ARCHIVE_CANDIDATE', e.filename, e.file_size)
        if suffix in executable_ext and not e.flag_bits & 1:
            with z.open(e) as f:
                digest = hashlib.file_digest(f, 'sha256').hexdigest()
            print('CODE', e.filename, e.file_size, digest)
'@ | python - $zipPath
```

- Compléter, si utile, par la lecture des signatures magic des membres (ZIP `PK`, PE `MZ`, 7z,
  gzip, RAR, TAR `ustar`) car une extension seule ne garantit pas le format. Détecter chemins dangereux, doublons et fichiers illisibles. Contrôle CRC complet via `7z t <zip>` ou `zipfile.ZipFile(...).testzip()` ; coûteux sur 19 Go, à lancer quand pertinent.
- Contrôler les SHA de chaque binaire et les comparer aux sources officielles/artefacts de build. Sur fichiers extraits dans un dossier de travail isolé : `Get-AuthenticodeSignature -LiteralPath <exe-ou-dll>` ; l'absence de signature n'est pas une détection antivirus.
- Analyser les fichiers exécutables individuellement avec Microsoft Defender actif ; conserver résultat + hash + version des définitions. Exemple d'analyse ciblée : `Start-MpScan -ScanType CustomScan -ScanPath <dossier-extrait>`. Consulter `Get-MpThreatDetection` et vérifier date/chemin ; ne pas modifier la configuration des protections.
- Chercher les rapports VirusTotal existants par SHA-256 : `https://www.virustotal.com/gui/file/<sha256>` ; relever date, nombre, moteurs, noms et **Relations → Bundled Files**. [Limite VirusTotal](https://docs.virustotal.com/reference/files-upload-url) : 650 MB par fichier, inspection individuelle préférable pour les gros bundles. Ne pas envoyer automatiquement de binaires ou ressources inédites à VirusTotal (les soumissions peuvent être partagées). Le scan Nexus du ZIP complet et les scans individuels répondent à deux questions différentes.
- Restitution attendue : archive/variante + SHA, taille/plafond, conteneurs imbriqués (chemin/type/action), exécutables (SHA/provenance/scan), alertes réelles ou faux positifs présumés, éléments non vérifiés et corrections précises à la chaîne de packaging. Aucun résultat local ne garantit un badge Nexus vert.

## Si Nexus empêche le téléchargement

1. Lire le badge du fichier dans **Files**, puis rapport VirusTotal et relations. Isoler la cause et confirmer les hashes.
2. Corriger le format ou les membres réellement incompatibles via les générateurs (`Copy-BG2HD-LicenseFiles.ps1`, builders/révision ciblée, [MANIFESTS](MANIFESTS.md)), vérifier l'intégrité, le contenu, les licences et le contrat runtime du ZIP résultant.
3. Si la détection persiste sur un binaire officiel ou reproductible : fournir hash, lien officiel, rapport et justification à `support@nexusmods.com` / modérateur ([procédure Nexus](https://help.nexusmods.com/article/117-file-scan-statuses)). Préserver l'historique du fichier bloqué ; une mise à jour corrigée peut archiver l'ancien fichier. L'équipe Nexus décide de la levée de quarantaine ; elle ne garantit pas l'absence de faux positifs lors d'une prochaine version.
