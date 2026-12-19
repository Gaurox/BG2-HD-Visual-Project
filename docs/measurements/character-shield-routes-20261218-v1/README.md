# Boucliers Character WQH → WQS — Steam dev, 2026-12-18

- Symptôme `CHGOOD01` / `0x6103` / `SHLD01`, `WQSC0G1`, cycle 18 slot 46. Logs 2026-12-16 23:40:49 et 2026-12-18 11:29:23 : résolution offhand impossible, composite entier natif. INI `height_code_shield=WQH`, `height_code=WQS` ; aucune ressource WQH stock/override ; WQSC0G1 présent HD mais 6103 absent de ses 22 routes.
- 14 IDs : `5003 5103 5303 6003 6004 6014 6103 6104 6114 6204 6214 6303 6304 6314`. 12 codes bouclier `C0..C7 D1..D4`, 5 BAMs chacun. 840 nouvelles routes/membres exacts, 63 029 → 63 869 ; 13 378 shards existants intacts.
- Générateur : `pipeline/scripts/run_creature_sprite_x2.py::character_equipment_resources` partagé avec `build_sprite_inventory.py` ; fallback hauteur générale pour bouclier lorsqu'aucun BAM animé de hauteur spécifique n'existe. Index stock régénérés, 168 familles bouclier corrigées. Tests identité 5/5 ; scanner 11/12 (échec documentaire préexistant README racine sans lien `sprite/index/`).
- Preuve : `iee_creature_interpolation_probe.exe`, 45 374 créneaux, 23 954 intermédiaires, toutes les 840 associations exercées. QA visuelle ouverte.
- Catalogue avant : `04EF48D57E2AE823A798B7DF60EE2CB95F0F6949FC60AD87982203298B16AB5E`.
- Catalogue installé : `F1C2B1557241563DA0C7487D0494545629794D57F7089F1C7654356457A66FF1`. DLL v13 `5E7018D25C83EC7FDF7A042615D5037EE84E3E89973F78C68FED44764960B3FF`.
- Retour catalogue : `backups/bg2ee-installations/2026-12-18_character-shield-routes-v1/CreatureSprites-XN.catalog` (SHA avant vérifié). Jeu + InfinityLoader fermés avant remplacement. Retour complet v12 : `77831daa0` et `docs/measurements/sprite-interior-shadow-audit-20261218-v1/baseline-v12.md`.
- Candidat, reçu, oracle : `.work/character-shield-routes-20261218-v1/`.

- QA utilisateur 2026-12-18 : H02–H04 validés. Session 12:27:09–12:28:35, catalogue 63 869 routes ; les 30 IDs ont une composition HD ×2 et une frame intermédiaire loguées. Zéro avertissement/erreur. 6103 : WQSC0G1, A1/A3/A5 composés avec corps et arme, BOX/NEAREST. Confirmation du cas reproduit ; autres IDs corrigés à retester avec bouclier lorsque non exercés.
