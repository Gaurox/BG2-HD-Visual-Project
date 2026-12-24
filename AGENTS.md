# Reprise agent IA — BG2 HD Visual Project

> La documentation de ce dépôt est une mémoire de solutions, pas un workflow imposé.

> **Règle documentaire : écrire pour des agents IA. Toute nouvelle documentation ou modification doit privilégier la densité d’information.
> Éviter la prose longue ; préférer les chemins,
> commandes et décisions vérifiables.**

## Principe de travail

- Doctrine canonique : [`docs/PRODUCTION_RAPIDE.md`](docs/PRODUCTION_RAPIDE.md). Par défaut, une
  tâche ajoute ou corrige un asset autonome puis s'arrête ; la compilation globale appartient à une
  finalisation explicitement demandée.
- Partir de la demande utilisateur et du plus petit périmètre utile.
- Références MiniMax : [cadrer au plus près de l’asset animé](maps/custom-animations/README.md#cadrage-des-images-minimax)
  sur toute sa course, avec un rectangle commun et les pixels HD natifs. Toujours livrer les PNG aux
  dimensions du workflow et indiquer le ratio, `megapixels`, `multiple` et la résolution en pixels.
- Gros sprites divisés spatialement : utiliser systématiquement le [pipeline Q3m contextuel](pipeline/SPRITES_Q3M_MULTIPART.md)
  (demande utilisateur, 2026-10-04) ; assemblage avant inférence, bandes de raccord seules,
  dessins/centres/cycles natifs conservés. Ne pas confondre tuiles et équipements superposés.
- Ne jamais exiger la lecture intégrale d'un document. Ouvrir uniquement la rubrique liée au
  symptôme, au format ou à l'outil rencontré.
- Les runbooks, recettes, audits, manifests historiques et commandes sont des aides facultatives.
  Ils ne définissent ni ordre obligatoire, ni préflight, ni gate, ni checklist universelle.
- Une solution connue peut être réutilisée directement si le cas est compatible. Une méthode peut
  être adaptée, remplacée ou ignorée si elle n'aide pas le problème courant.
- Ne produire une preuve, un reçu ou une mise à jour de suivi que lorsqu'elle sert le résultat
  demandé ou enregistre une décision finale. Les essais intermédiaires n'imposent aucune cérémonie.
- Tests, audits, reconstructions et projections ne sont exécutés que sur demande utilisateur ou
  lorsqu'ils sont techniquement nécessaires pour produire l'artefact demandé. Ne pas imposer de
  menu « ciblés / tous / aucun ».

## Démarrage rapide

1. Exécuter seulement `git status --short` pour repérer les changements à préserver.
2. Inspecter les fichiers et références strictement nécessaires au problème.
3. Appliquer la correction la plus directe et vérifier seulement son risque réel.

## Repères facultatifs

| Besoin | Référence |
|---|---|
| Suivi du travail IA | [Mise à jour des relevés dans Claude Code puis Codex](docs/SUIVI_TRAVAIL_IA.md#mise-à-jour-complète) |
| Décision ou essai déjà connu | [`docs/DECISIONS.md`](docs/DECISIONS.md) |
| Symptôme encore ouvert | [`pipeline/PROBLEMES_A_RESOUDRE.md`](pipeline/PROBLEMES_A_RESOUDRE.md) |
| Eau : symptôme → solution | [`pipeline/water/VALIDATED_WATER_RECIPES.md`](pipeline/water/VALIDATED_WATER_RECIPES.md) |
| Eau : traiter une map (x4, 30 FPS, contours) | [`pipeline/water/WATER_MAP_RUNBOOK.md`](pipeline/water/WATER_MAP_RUNBOOK.md) |
| Formats BG2EE | [`BG2EE_Documentation_Modders_FR/INDEX.md`](BG2EE_Documentation_Modders_FR/INDEX.md) |
| Cartes | [`areas.csv`](areas.csv) |
| Animations | [`animations/index/`](animations/index/) |
| Effects : file/asset/acceptation | [`effects/README.md`](effects/README.md#quotidien--minimum-utile) ; `effect_tracking.py queue`, `effect_workflow.py status/accept` |
| Projectiles : suivi / déplacement à reprendre | [`projectiles/README.md`](projectiles/README.md) ; étude reportée [`PROJ-MOTION-001`](pipeline/PROBLEMES_A_RESOUDRE.md#proj-motion-001) |
| Sprites | [`sprite/index/`](sprite/index/) |
| Interface / HUD : suivi réduit | [`interface/tracking/README.md`](interface/tracking/README.md) ; `interface/index/work-tracking.json` |
| Compatibilité des mods : constats à publier | [`docs/COMPATIBILITE_MODS.md`](docs/COMPATIBILITE_MODS.md) |
| Release : base ZIP actuelle, delta restant, cible | [`PROCHAINE_RELEASE.md`](releases/BG2-HD-Upscale/docs/PROCHAINE_RELEASE.md#état-courant) |
| Release : manifeste de compilation générique (peut être antérieur au dernier ZIP) | [`releases/BG2-HD-Upscale/manifests/release.json`](releases/BG2-HD-Upscale/manifests/release.json) |
| Nexus Mods : compatibilité antivirus du ZIP, faux positifs, audit futur | [`NEXUS_VIRUS_SCAN.md`](releases/BG2-HD-Upscale/docs/NEXUS_VIRUS_SCAN.md) |
| Résolution des détections antivirus : résultats par SHA, chantiers, démarches éditeurs, essais en cours | [`NEXUS_ANTIVIRUS_REMEDIATION.md`](releases/BG2-HD-Upscale/docs/NEXUS_ANTIVIRUS_REMEDIATION.md) |
| Prochaine release : nouveaux lots à intégrer | [`PROCHAINE_RELEASE.md`](releases/BG2-HD-Upscale/docs/PROCHAINE_RELEASE.md#delta-à-intégrer) ; ajouter ici toute nouvelle demande |
| Historique release : anciennes préparations, révisions et qualifications ; jamais une base de travail | [`docs/historique/`](releases/BG2-HD-Upscale/docs/historique/) |
| Installeur x2 ou x4 : chaîne, générateurs, pièges | [`MANIFESTS.md` · Installeur x2 ou x4](releases/BG2-HD-Upscale/docs/MANIFESTS.md#installeur-x2-ou-x4-animations-de-décor--beta2) |

## Sources de vérité

**Release :** pour « prochaine release », partir du dernier ZIP effectivement fabriqué de la variante demandée (`local-archive-*.json` et archive correspondante). Comparer son contenu et ses pins aux candidats ultérieurs ; une projection sans ZIP reste un delta à intégrer. Lister une ligne par nouveau lot fonctionnel, préciser l'amélioration d'une fonction déjà livrée. Les titres historiques, `release.json` générique et l'état Steam dev peuvent être décalés. Après fabrication, déplacer les lots intégrés de `PROCHAINE_RELEASE.md` vers `docs/historique/`, puis actualiser la base et le delta. `PROCHAINE_RELEASE.md` est le seul document de préparation : ne pas en créer d'autre.

Chaque domaine conserve séparément les états `source`, `production`, `QA`, `installation` et
`release`. Les index de domaine et manifestes finaux indiqués ci-dessus font autorité ; un état ne
permet jamais d'en déduire un autre.

Pour les sprites : production = génération courante ; QA = décisions immuables ; installation =
reçu actif ; release = candidats puis `content.json`. Aucun registre global ne réconcilie ces états.
Une QA acceptée reste acquise tant que ses octets et son contrat runtime ne changent pas.

Références de démarrage sous `visuels/bannieres/` : une paire PNG (avec titre/logo et fond seul)
par usage validé. `*-x4-REF.png` = 6400 × 3600. `*-1080p-REF.png` = 1920 × 1080.
`*-fenetre-REF.png` = 1280 × 720. Sur désignation explicite de l’utilisateur, déplacer `-REF` vers
la nouvelle paire pour l’usage concerné. Conserver l’ancienne paire avec son nom ordinaire.

## Vérifications ciblées

`python pipeline/scripts/test_changed.py --targeted --path <fichier> --run` sélectionne les tests
liés dans `pipeline/tests`. Les chemins locaux passent par `config://`. Ne jamais réécrire un run
historique : produire une nouvelle version lorsque son remplacement est nécessaire.

## Garde-fous irréductibles

- Préserver les changements utilisateur hors périmètre.
- Ne pas modifier une autre map, variante jour/nuit ou famille sans demande explicite.
- Fermer le jeu et InfinityLoader avant de remplacer des fichiers installés.
- Ne jamais déduire une validation ingame ou une intégration release.
- Ne pas modifier payload, staging, `content.json`, TP2, archive ou manifeste release sans demande
  explicite.
- Les artefacts déjà désignés comme preuves finales ou historiques restent immuables ; créer une
  nouvelle version seulement si leur remplacement est réellement nécessaire.
- Snapshot dev à conserver : `backups/bg2ee-installations/2026-12-19-steam-dev-v19-before-r14-clean-test/`.
  Les `dev.tar` du 2026-11-27 et du 2026-12-05 ont été supprimés (décision utilisateur, 2026-12-23).
  [Base dev active et procédure de retour arrière](docs/SAUVEGARDE_INSTALLATIONS_BG2EE.md).
- **Ménage à faire à la fin de toute l'adaptation des mods** : supprimer les copies de jeu
  `backups/compat-tests/r3-mods/*/game/` et `backups/compat-tests/2026-12-06-tweaks-v18/tweaks-playtest/`
  (~218 Go réels). D'ici là, les garder. Conserver captures, journaux et audits placés à côté.
  Demander confirmation avant de supprimer. [Suivi](releases/BG2-HD-Upscale/docs/PLAN_COMPATIBILITE_MODS.md#ménage-de-fin-de-campagne).

## Git et copies des releases sur H:

- Décision du 2026-12-01. Git couvre le code, la documentation, les index et les manifestes.
  Conserver les preuves suivies et l'historique Git. Le projet, les sources de recompilation
  et les ZIP locaux de référence restent sur G:.
- H: conserve les ZIP des releases, leurs SHA-256 et reçus sous
  `config://installer_backup_root` + `installateur/<version>/<run>/`. Ce périmètre est exclusif sur H:.
  Chaque copie utilise un dossier distinct. Relire le SHA-256 sur H: et vérifier `completed.json`.
- ZIP conservés au 2026-12-23 : beta.2 r15, 1.0.0 r1 et r3, beta.2 r10 décor ×4 sur G: et H: ;
  1.0.0 r2 sur G: seulement ; alpha.20 r20 sur H: seulement. Autres ZIP bêta supprimés.
- `main` suit `origin/main`. `pre-push` conserve Git LFS seulement et ne lance aucune sauvegarde.
- Les outils de sauvegarde du projet et des entrées d'installateur sont historiques.
- Détails : [`docs/SAUVEGARDE_INSTALLATEUR_H.md`](docs/SAUVEGARDE_INSTALLATEUR_H.md).

## Site public séparé

- URL : `https://bg2hd.gaurox.dev/`.
- Dépôt : `https://github.com/Gaurox/bg2-hd-website.git`.
- Checkout canonique : `config://website_checkout`.
- Ne pas recréer le site dans ce dépôt. Détails facultatifs : [`docs/WEBSITE.md`](docs/WEBSITE.md).

## Mod Autoroll autonome

- `G:\AI\Its_Legit_I_Rolled_The_Dice\AGENTS.md` : consignes de développement et lanceur rapide des essais sur la copie vanilla. À consulter pour toute demande concernant Autoroll.
