# Copies des releases sur H:

- Décision 2026-12-01. Copier uniquement les ZIP des installateurs compilés, leurs empreintes
  et leurs reçus sur H:, dans
  `config://installer_backup_root/installateur/<version>/<run>/`.
- Copie depuis G: dans un dossier distinct. Comparer les tailles et relire le SHA-256 sur H:.
  Publier `completed.json` avec `status=complete` après contrôle.

## Conservation décidée le 2026-12-23

État : **exécuté le 2026-12-23**. Remplace la règle « une copie par édition » du 2026-12-14. Les mentions « G: et H: » plus bas décrivent l'état à la date de chaque ajout. SHA-256 de r15 et 1.0.0 r3 relus sur G: avant suppression.

| Volume | Conservé | Supprimé |
|---|---|---|
| G: | beta.2 r15 ×2 splash ; 1.0.0 r1, r2, r3 ; beta.2 r10 décor ×4 | beta.2 r9 ×2 et ×4, r10 ×2, r11 splash et sans splash, r12, r13, r14 |
| H: | beta.2 r15 ; 1.0.0 r1, r3 ; alpha.20 r20 (seule copie) ; beta.2 r10 décor ×4 | beta.2 r11 splash et sans splash, r12, r13, r14 |

- r10 ×4 copiée le 2026-12-23 : `installateur/0.1.0-beta.2/archive-20261223-beta2-r10-x4/`, 17 277 653 824 o, SHA-256 `81D50AA3EF2CACCDE5708D2FDC766C887ACB3BB86760F7360F2DAE9CED867E05` relu sur H:, `completed.json` présent.
- Les reçus `local-archive-*.json` des ZIP supprimés restent dans Git.
- Même passe sur G: : `dev.tar` du 2026-11-27, snapshot du 2026-12-05, corbeille Windows, `build/beta2-r5`, `build/beta2-r6-area-x4`, anciens stagings alpha5 à alpha8 (`archive/staging-before-alpha6-20261011`, `archive/payload-alpha8-before-shared-20261110-v1`, `release-inputs/{maps,sprites}-finalization-before-20261012-v1`), `.tmp/` de fabrication, `effects/installations/*/backups`, `backups/animations/area-tests`. Les documents historiques qui les citent ne sont pas réécrits ; le retour arrière de ces lots n'est plus possible.

## Ajout du 2026-12-26

- 1.0.0 r11 x2 splash : G: et H: · [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-1.0.0-r11-area-animations-x2-splash.json), `installateur/1.0.0/archive-20261226-r11-x2-splash/`, 19 299 214 810 o ; SHA-256 `7D321F0E779574EC3D3BE6AB9FA9D5EB201B1F608E315053D3374085CC9E80CA` relu sur H:, `completed.json` présent.

## Ajout du 2026-12-23

- 1.0.0 r3 x2 splash : G: et H: · [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json), `installateur/1.0.0/archive-20261223-r3-x2-splash/`, 19 301 738 779 o ; SHA-256 `8A32FABF3C086414F0B7C0373039FDA181313BBAE9B7837BE177D3F39BA664EB` relu sur H:, `completed.json` présent. r2 non copiée (installation bloquée sur EEex).

## Ajout du 2026-12-22

- 1.0.0 r1 x2 splash : G: et H: · [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-1.0.0-r1-area-animations-x2-splash.json), `installateur/1.0.0/archive-20261222-r1-x2-splash/`, 19 305 427 567 o ; SHA-256 `B1E760923A8AD291FE06280BC21BA0AC26C246AECFC8B845633E824092250D84` relu sur H:, `completed.json` présent.

## Ajout du 2026-12-19

- r15 x2 splash : G: et H: · [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r15-area-animations-x2-splash.json), `installateur/0.1.0-beta.2/archive-20261219-beta2-r15-x2-splash/`, 19 301 568 765 o ; SHA-256 `AFA6141821FDD7A3DCF07AC7D157A3049DE7D1982241B8B2D0C5D2F4D7E71C54` relu sur H:, `completed.json` présent.

- r14 x2 splash : G: et H: · [reçu](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r14-area-animations-x2-splash.json), `installateur/0.1.0-beta.2/archive-20261219-beta2-r14-x2-splash/`, 19 301 563 865 o ; SHA-256 `9F6027C6C35B90D23221C9A50FDC84DDDF45986C06698542D57C65E3C3F69B86` relu sur H:, `completed.json` présent.

## Ajout du 2026-12-16

- G: et H: · bêta 2 r11 décor ×2, [splash](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r11-area-animations-x2-splash.json) et [sans splash](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r11-area-animations-x2-sans-splash.json) · H: `installateur/0.1.0-beta.2/archive-20261216-beta2-r11-x2-{splash,sans-splash}/`, SHA-256 relus, `completed.json`.
- r12 x2 splash (2026-12-16) : `installateur/0.1.0-beta.2/archive-20261216-beta2-r12-x2-splash/`,
  SHA-256 `8229038294B9A5B9A4AF295A82BEA6BC5ABDC86C370702B7D60F03BDE53E295B` relu sur H:, `completed.json` présent.
- r13 x2 splash (2026-12-16) : `installateur/0.1.0-beta.2/archive-20261216-beta2-r13-x2-splash/`,
  SHA-256 `AA694B88BA453A40F0F7E32CFC515504A138FA3BF58873D4A96DF4E6EAA773CF` relu sur H:, `completed.json` présent.

## Conservation au 2026-12-14

- Une copie par édition conservée. SHA-256 relus sur les trois ZIP avant retrait.
- G: · [bêta 2 r9 décor ×2](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r9-area-animations-x2.json) et [bêta 2 r9 décor ×4](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r9-area-animations-x4.json), sous `dist-local/0.1.0-beta.2/`.
- H: · [alpha.20 r20, dernière hors bêta](../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r20.json), sous `installateur/0.1.0-alpha.20/archive-locale-20261205-r20-v2/`, avec SHA-256 et `completed.json`.
- Retrait : 7 ZIP sur G:, 3 sur H:, 13 fichiers associés. Espace libre mesuré : +117 823 324 160 octets sur G:, +49 189 367 808 octets sur H:.
- Le staging historique alpha5 est référencé dans [l’audit sprites](SPRITES_AUDIT_NETTOYAGE_RELEASE_20261012.md) et demeure sur G: avec les sources de recompilation.

## Historique de la conservation au 2026-12-06

- Conservation au 2026-12-06. SHA-256 des ZIP relus sur les volumes indiqués.

| Version | Volumes | Reçu relatif à `installateur/` |
|---|---|---|
| [Bêta finale locale `0.1.0-beta.2 r6`](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r6.json) | G: et H: | `0.1.0-beta.2/archive-20261213-beta2-r6-finale/completed.json` · SHA-256 relu le 2026-12-13 |
| [Bêta finale locale `0.1.0-beta.2 r5`](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r5.json) | G: et H: | `0.1.0-beta.2/archive-20261206-beta2-r5-finale/completed.json` |
| [Bêta finale locale `0.1.0-beta.2 r4`](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r4.json) | G: et H: | `0.1.0-beta.2/archive-20261206-beta2-r4-finale/completed.json` |
| [Dernière version hors bêta `0.1.0-alpha.20 r20`](../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r20.json) | G: et H: | `0.1.0-alpha.20/archive-locale-20261205-r20-v2/completed.json` |

- Inventaire vérifié après rotation · 3 ZIP par disque, 50 487 075 173 octets de ZIP par disque, soit 100,97 Go (décimaux) avec les deux copies.
- Retrait autorisé après contrôle des 3 SHA-256 · bêta r3 sur G: (16 830 398 582 octets avec SHA-256), bêta r1/r2/r3 sur H: (50 487 366 382 octets avec SHA-256 et reçus).
- Sources de recompilation, manifestes de release et historique Git conservés sur G:.

## Ancienne sauvegarde des entrées d'installateur · 2026-11-10

Politique du 2026-11-10 conservée pour référence historique. Le périmètre en vigueur figure ci-dessus.

| Rôle | Contrat |
|---|---|
| Git | Code, documentation, index, manifestes ; preuves historiques suivies conservées |
| H: | Fichiers sélectionnés du futur installateur ; aucun cache/essai/source GPU |
| Destination | `config://installer_backup_root` + `installateur/<version>/<run>/` |
| Identité | Commit Git, version, SHA-256 de `content.json`, inventaire par fichier |
| Réussite | `<snapshot>/completed.json`, `status=complete`, SHA-256 source/destination vérifiés |

```powershell
python -B pipeline/scripts/backup_installer.py --plan
python -B pipeline/scripts/backup_installer.py
```

- Payload : `content.json` → `bg2hd/payload-allvalidated/<payload_group>/<basename(source)>`.
- Autres entrées : fichiers Git actifs sous `bg2hd/`, `manifests/`, `tools/`, `bootstrap/`,
  `schemas/`, `docs/`, documents racine de release ; WeiDU binaire/source, licences du projet.
- Arborescence relative au dépôt conservée sous `<snapshot>/files/` ; code/manifeste complémentaires
  présents sur Git. Copie de sauvegarde d'inputs, pas un nouvel installateur compilé/public.
- Snapshot neuf, création exclusive ; aucune purge, aucun remplacement, aucun lien vers G:.
  Snapshots incomplets conservés avec `running.json`/`failed.json` ; ne valent pas sauvegarde réussie.
- SHA-256 calculé pendant copie et relu sur H: ; hashes payload comparés à `content.json`.
  Sources modifiées pendant l'opération → échec, pas de reçu réussi.
- `inventory.jsonl` : chemin, octets, SHA-256 de chaque fichier effectivement vérifié.
- Aucun parcours des millions de fichiers du projet ; aucun changement QA, staging, release ou jeu.
- `pre-push` conserve Git LFS. L'outil
  `sync_full_project_backup.py` relève de la sauvegarde complète historique.
- Restauration : checkout du commit indiqué puis copie de `files/` dans un autre dossier ; vérifier
  les SHA-256 de `inventory.jsonl` avant tout remplacement de production.
