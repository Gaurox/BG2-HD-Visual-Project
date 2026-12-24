# Qualification Steam · Bêta 0.1.0-beta.2 r10

> **Archive, ne pas utiliser pour préparer une release.** État courant : [PROCHAINE_RELEASE.md](../PROCHAINE_RELEASE.md).

Windows x64, BG2EE Steam 2.7.3.0. Utiliser une installation de test et des copies des sauvegardes. Garder la même variante pour la mise à niveau r9 → r10. Tester les deux ZIP si les deux sont destinés aux testeurs. Arrêter jeu, Steam et InfinityLoader pendant les modifications.

| Essai | Action | Réussite |
|---|---|---|
| ZIP et installation neuve | Comparer le SHA-256 du ZIP au sidecar. Sur une racine Steam propre contenant `Baldur.exe` et `chitin.key`, extraire avec les sous-dossiers. Ouvrir `Install-BG2HD-GUI.exe`, sélectionner l’installation complète, suivre le bootstrap EEex si demandé. | L’installation se termine. Steam et le raccourci BG2 HD atteignent le menu. Le bandeau bêta, le menu principal et le sélecteur s’affichent. |
| Mise à niveau r9 → r10 | Sur une deuxième copie de test ou après restauration de la copie r9, extraire la même variante r10 à la racine, accepter le remplacement des fichiers du paquet et relancer l’installateur. Garder la sélection existante, y compris UI, cartes HD et ouverture rapide si elle était active. | Aucun échec WeiDU, notamment sur 120, 125, 1040, 3490, 5220, 3008, 3039 et 6000. La r10 démarre depuis Steam. |
| Interface | Ouvrir carte et marqueurs de points d’intérêt, barre latérale et boutons loupe, cadenas et groupe. Essayer action, survol et désactivation quand disponibles. Mettre et retirer la pause plusieurs fois. Ouvrir les options BG2 HD, cocher une option, sortir et revenir. | Aucun carré ni bord parasite. Les états des boutons sont lisibles. L’horloge ne saute ni ne se décale. Les coches sont entières et le réglage survit à la réouverture. |
| Cartes et eau | Charger AR0603, AR1401 et AR5204 depuis des sauvegardes ou les atteindre par les transitions habituelles. Observer les bords sous défilement/zoom. Contrôler AR0512 ou AR1604, puis une situation de pluie déjà validée dans la [file d’eau](../../../../pipeline/water/requests/water-motion-test-20261213-v1/QUEUE.md). | AR0603 garde le bord transparent retouché. Lave continue sur AR1401 et AR5204, sans saut dans l’atlas ni décalage entre tuiles. Reconnaissance Route 2 dans le journal aux entrées correspondantes. |
| Décors et ouverture rapide | Revoir en priorité AR0309, AR2300, AR2804, AR1607 et AR1300/AR1304. Ouvrir une carte HD puis une zone vanilla. Tester un changement de carte, intérieur/extérieur et plein écran/fenêtré. | Les décors gardent leur position et s’animent. Cascade d’AR2804 et pont d’AR1300 visibles. Aucune erreur d’ouverture ni blocage. |
| Réparation Steam | Sur la copie de test installée, lancer « Vérifier l’intégrité des fichiers du jeu » dans Steam. Fermer Steam, puis exécuter `Install-BG2HD-GUI.exe` → Réparer. | Le lancement via Steam revient au menu avec le mod. [Procédure Steam](../STEAM_INTEGRATION.md) |
| Sauvegarde et retour vanilla | Charger une copie d’une sauvegarde compatible vanilla sous r10. Changer de zone, enregistrer dans un nouveau slot, quitter puis recharger. Scanner ce slot avec le script ci-dessous. Ouvrir `Uninstall-BG2HD-GUI.exe` et sélectionner le retour complet à vanilla sur la copie de test. | Contrôle de sauvegarde réussi. Steam lance le jeu vanilla. Charger le nouveau slot, sauvegarder dans un autre slot et recharger. Vérifier également le retrait avec conservation d’EEex sur une installation de test séparée. |

```powershell
pwsh -NoProfile -File .\tools\Test-BG2HD-FutureSaveCompatibility.ps1 -SaveDirectory 'CHEMIN_DU_NOUVEAU_SLOT'
```

Consigner variante, parcours neuf/mise à niveau, zone, heure et résultat. En cas d’échec, garder `setup-bg2hd.debug`, `WeiDU.log` et les journaux renderer avant de relancer. Tester le formulaire « Report a Bug » jusqu’à l’affichage du diagnostic et fermer le formulaire après contrôle.

Qualification à consigner séparément pour chaque ZIP. Le statut de diffusion publique et les droits GUIBG sont suivis séparément dans [MANIFESTS.md](../MANIFESTS.md).
