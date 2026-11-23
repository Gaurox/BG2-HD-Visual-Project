# END15FPS HD — synchronisation des sous-titres

- BG2EE 2.7.3.0, `C:PlayMovie("END15FPS")`. Le lecteur plein écran compare le compteur d’images aux deux bornes inclusives de `movies` dans `BGEE.LUA`. `END15FPS.2DA` contient les mêmes repères natifs. Texte par STRREF 70669–70673 dans les TLK localisés.
- Vanilla 720p15 → lot VP8 720p→1080p30. Les SHA des paquets Vorbis sont identiques aux originaux pour défaut, DE, IT et PL. En français, le film et le son utilisent la version commune. Les cinq débuts prévus sont 32,000 / 83,000 / 92,467 / 99,467 / 104,000 s à partir de la première image.
- `M_E15SUB.lua` prêt pour un essai local en `override/`, exclusivement avec `END15FPS` HD30. `INCLUDES.LUA` charge les fichiers `M_*.LUA` après `BGEE.LUA`. La recette ne change que les cinq repères natifs concordants et conserve les textes, langues et alignements.
- Test de position si le texte reste rogné après recalage : changer `verticalAlignment` de `nil` à `2`, relancer, rejouer la même cinématique. Comparer les deux passages français longs vers 83 et 104 s. Le centrage sert à isoler le rognage en bas. Le correctif permanent de mise en page dépend du résultat.
- Test utilisateur (2026-11-23) : synchronisation validée en jeu avec l’alignement vanilla bas-droite (`1, 1` pour les cinq lignes dans `BGEE.LUA`). Rognage non reconfirmé après recalage.
- Retour du test local : retirer uniquement `M_E15SUB.lua` en fermant le jeu et InfinityLoader. Retirer également ce fichier si les vidéos originales à 15 i/s sont restaurées.
