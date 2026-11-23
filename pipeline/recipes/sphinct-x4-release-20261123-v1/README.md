# SPHINCT ×4 — candidat du 23 novembre 2026

- QA en jeu explicite le 23 novembre 2026 sur la copie indépendante : décor devant SPHINCT dans AR0516 et AR0517.
- AR0516 (3002) : 49 images SPHINCT ×4 et 144 autres images ×2. AR0517 (3181) : 49 images ×4, masque de l’arche dans l’alpha.
- Registres V4 et images loose pour ces deux zones. WeiDU retire les index correspondants si présents. Archive x2 partagée et autres zones inchangées.
- Source : copie de test et reçu SHA-256 `8A9AE443DD581E5D895F7A19693C98A77A42EC8E95961407CEC295453AD3EAA4`. Sélection ×4 d’origine : [QA Spline Fit1 v7](../../../animations/index/qa-decisions/SPHINCT/2026-10-10-accepted-sphinct-planar-final-v1.json).
- Construction : `python -B releases/BG2-HD-Upscale/tools/package_sphinct_x4.py <zip-eeex30> <zip-sphinct-x4> <copie-test> <recu>`. Les fichiers générés dans `run/` sont exclus de Git.
- Archive : `config://installer_backup_root/installateur/0.1.0-alpha.16-water-route2.1/sphinct-x4-20261123-v1/`, SHA-256 `AE1D85C840277189BD759856403CD06E5B9F96CD07CB585C5DDBE28A70EA79D4`.
- Contrôles : Phase 6B réussie ; installation WeiDU ciblée (293 fichiers vérifiés) ; les deux index préexistants sont retirés à l’installation et restaurés à la désinstallation.
