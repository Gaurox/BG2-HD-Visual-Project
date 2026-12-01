# BG2 HD Visual Project — release

> **Règle documentaire : écrire pour des agents IA — concis, factuel, opérationnel, non narratif. Éviter la verbosité et les répétitions. Toute nouvelle documentation ou modification doit privilégier la densité d’information, les listes/tableaux, les chemins et commandes précises. Éviter la prose longue, le contexte narratif, les répétitions et les explications principalement destinées à un lecteur humain.**

Source de l'installeur WeiDU `bg2hd` pour BG2EE Steam 2.7.3.0, Windows x64. Ce dossier n'est ni
l'`override` de développement ni un dépôt d'archives construites.

[`manifests/release.json`](manifests/release.json) est l'autorité de version, de cible et de statut.
La release courante reste `blocked` pour les validations de cycle de vie en jeu, mais son payload
local est `buildable`. Les quantités de fichiers/composants se lisent dans `content.json` et `components.json`;
elles ne sont pas recopiées ici.

## Modes

- Production quotidienne : [`../../docs/PRODUCTION_RAPIDE.md`](../../docs/PRODUCTION_RAPIDE.md) ;
  écrire seulement l'autorité candidate du domaine.
- Alpha.14 : `python -B tools/build_complete_candidate.py` depuis ce dossier. Le builder part
  du ZIP alpha.13 et conserve son transport compact. Il synchronise les manifestes et le TP2.
- Alpha.16 : `python -B tools/build_alpha16.py build` puis `python -B tools/build_alpha16.py sync`.
  Source ZIP : candidat alpha.15 V10/UI vérifié. Sortie : `config://installer_backup_root/installateur/0.1.0-alpha.16/volume-20261123-v1/`.
- Alpha.20 : [archive locale r6 et contrôles](manifests/local-archive-alpha.20-r6.json).
  La r6 projette le pont-levis AR1300 v2 depuis la [r3](manifests/local-archive-alpha.20-r3.json)
  avec `python -B tools/repack_local_candidate.py <r3.zip> <r6.zip> --keep-parent-renderer`.
  `tools/build_alpha20_candidate.py` projette les nouveautés depuis le ZIP alpha.19 Phase 6B.
  [Archive r2](manifests/local-archive-alpha.20.json).

## Références de finalisation

- Utilisateur : [`README_FR.md`](README_FR.md) ou [`README_EN.md`](README_EN.md).
- Agent d'intégration :
  [`docs/INSTALLER_AND_UPSCALE_WORKFLOW.md`](docs/INSTALLER_AND_UPSCALE_WORKFLOW.md).
- Contrats : [`docs/MANIFESTS.md`](docs/MANIFESTS.md),
  [`docs/TESTING.md`](docs/TESTING.md),
  [`docs/DEPENDENCY_BOOTSTRAP.md`](docs/DEPENDENCY_BOOTSTRAP.md).
- Exploitation : [`docs/STEAM_INTEGRATION.md`](docs/STEAM_INTEGRATION.md),
  [`docs/RECOVERY.md`](docs/RECOVERY.md),
  [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md).
- Diffusion : [`docs/LICENCES.md`](docs/LICENCES.md),
  [`docs/DISTRIBUTION_POLICY.md`](docs/DISTRIBUTION_POLICY.md).
- Suivi : [`CHANGELOG.md`](CHANGELOG.md), [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md).

Payload, staging, `content.json` et archive ne sont jamais reconstruits pendant l'acceptation
quotidienne d'un asset.

## Licences

Code et documentation originaux : [MIT, Gaurox](../../LICENSE). Moteur d'origine : MIT,
Gabriel / TheForgotten69. [Notices et exclusions](../../THIRD_PARTY_NOTICES.md) et
[licences du package](docs/LICENCES.md) distinguent code, dependances et assets HD.
Les builders ajoutent les textes et la source correspondante WeiDU avant checksums ; cette
mise en place ne leve aucun blocage de diffusion ni ne reconstruit les archives historiques.
