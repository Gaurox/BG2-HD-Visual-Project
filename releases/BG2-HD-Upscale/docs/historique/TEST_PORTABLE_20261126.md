# Installateur local · test Steam propre sur portable

> **Archive, ne pas utiliser pour préparer une release.** État courant : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md).

| Élément | Valeur |
|---|---|
| Archive | `config://installer_backup_root/installateur/0.1.0-alpha.16-water-route2.1/portable-steam-20261126-v1/BG2HD-0.1.0-alpha.16-water-route2.1-windows-test-portable.zip` |
| SHA-256 | `C6FFA97904FB0F8B9C8F809EE5ACBADD6F90C2BA9C3CA4EC6454E3356958B665` |
| Parent | `sphinct-x4-20261123-v1`, SHA-256 `AE1D85C840277189BD759856403CD06E5B9F96CD07CB585C5DDBE28A70EA79D4` |
| Contenu | Route 2, SPHINCT ×4, renderer figé, défaut EEex 30 images/s si profil vierge. Ajout du guide portable et de son identification dans les métadonnées. |
| Contrôles | `PHASE6B_PACKAGE=PASSED`. Inspection du bootstrap sur dossier de contrôle vérifié `clean-steam`, EEex `absent`. Installation intégrale sur le portable à tester. |
| Taille | ZIP 16,3 Go, extraction 20,6 Go, fichiers installés par le patch complet 21,1 Go. Prévoir 65 Go libres si ZIP et jeu partagent le volume. |

Test initial sur Windows x64, BG2EE Steam 2.7.3.0. Mesurer vanilla puis **Core (0) + AR1000 HD (1140)** sur le même parcours. Ajouter les composants optionnels dans le même WeiDU selon le besoin. Guide `TEST-PORTABLE-FR.txt` dans le ZIP et à côté de lui. Usage privé.

Reconstruction depuis la racine du dépôt avec `python -B releases/BG2-HD-Upscale/tools/build_portable_test.py --output <nouveau-dossier>/BG2HD-0.1.0-alpha.16-water-route2.1-windows-test-portable.zip`. Choisir un chemin neuf pour comparer les empreintes.
