# MPFIX v13 — retraitement global des ombres internes, Steam dev

- Retour avant retraitement : `77831daa0` et [sauvegarde v12](baseline-v12.md).
- Périmètre catalogue HD ×2 : 4 984 / 13 378 ressources, 294 / 331 IDs, 72 262 / 4 599 133 frames accessibles candidates (dont les neuf dragons v12). Les 112 ressources V6 n'ont aucun candidat accessible. V7 fixe : 55 526 frames ; V7 range : 16 736 frames.
- Correction à la reconstruction runtime : masque individuel par frame/layer (alpha native 127 ou 128 vers 255), masque assemblé des poses quatre/neuf parties (alpha 127 vers 255). Conservation des ombres reliées à la transparence/bord et des effets d'alpha dynamique. Les masques individuels sont calculés lors des uploads / composites hors cache. Catalogue, shards, INI et assets natifs inchangés.
- Vérification hors jeu : compilation MSVC 2019 x64 Release réussie ; probe des fonctions de correction sur alpha 127/128, transparence diagonale, transparence dynamique, 17 combinaisons profil/propriétaire et 14 IDs spatiaux candidats, nombres de texels identiques à l'audit sur les échantillons. QA visuelle exhaustive utilisateur en attente.
- DLL candidate et installée : `5E7018D25C83EC7FDF7A042615D5037EE84E3E89973F78C68FED44764960B3FF`. Build local : `.work/multipart-hd-fix-20261218-v13/build/InfinityEngine-Enhancer.dll`. Vérification : `.work/multipart-hd-fix-20261218-v13/verification.log`.
- Installation Steam dev vérifiée par SHA-256 ; v12 sauvegardée ; traces `MPFIX v13 individual interior shadow`, `MPFIX v13 multipart interior shadow` et `MPFIX v13 multipart result` pour la QA.
