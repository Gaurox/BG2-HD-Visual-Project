# Copies des releases sur H:

- Décision 2026-12-01. Copier uniquement les ZIP des installateurs compilés, leurs empreintes
  et leurs reçus sur H:, dans
  `config://installer_backup_root/installateur/<version>/<run>/`.
- Copie depuis G: dans un dossier distinct. Comparer les tailles et relire le SHA-256 sur H:.
  Publier `completed.json` avec `status=complete` après contrôle.
- Conservation au 2026-12-05. Deux installateurs sur G: et H:, SHA-256 vérifiés sur les deux volumes.
  - Bêta ouverte localisée `0.1.0-beta.2 r1` ·
    `0.1.0-beta.2/archive-locale-20261205-beta2-r1-localisation/completed.json`.
    [Manifeste](../releases/BG2-HD-Upscale/manifests/local-archive-beta.2-r1.json).
  - Dernière version avant la bêta `0.1.0-alpha.20 r20` ·
    `0.1.0-alpha.20/archive-locale-20261205-r20-v2/completed.json`.
    [Manifeste](../releases/BG2-HD-Upscale/manifests/local-archive-alpha.20-r20.json).
- Anciens ZIP de distribution retirés des deux volumes, doublons inclus. Sources de
  recompilation, manifestes de release et historique Git conservés sur G:.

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
