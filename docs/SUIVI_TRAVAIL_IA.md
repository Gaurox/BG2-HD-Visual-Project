# Suivi du travail IA

## Mise à jour complète

Envoyer **« Actualise le suivi du travail IA. »** dans les deux outils, dans cet ordre, depuis le même dépôt `G:\AI\BG2_Upscale`.

1. **Claude Code.** Exécuter `python pipeline/scripts/claude_prompt_count.py` et ajouter une ligne horodatée à **Claude Code**. Attendre l’enregistrement avant de passer à Codex.
2. **Codex.** Relire ce fichier après l’étape Claude Code. Recalculer le relevé **Codex** depuis ses bases locales et le relevé **Steam** avec `python pipeline/scripts/bg2_steam_playtime.py`. Ajouter les deux lignes, puis sommer les derniers relevés **Codex** et **Claude Code** dans **Total du mod**. Reporter la durée IA en heures et en jours de 24 h. Le temps Steam figure dans son propre tableau.

Conserver l’historique et utiliser l’heure réelle de fin de chaque vérification (`Europe/Paris`). Si le relevé Claude Code du passage manque, enregistrer les résultats Codex et Steam disponibles, puis signaler que le total IA attend Claude Code. Si Steam est indisponible, signaler le relevé manquant et poursuivre le total IA.

## Total du mod

| Vérification (Paris) | Prompts Codex + Claude Code | Chats cumulés | Durée cumulée estimée | Équivalent en jours de 24 h |
|---|---:|---:|---:|---:|
| 2026-12-06 11:01:46 | 6 529 | 340 | 566 h 55 min 34 s | 23 j 14 h 55 min 34 s |
| 2026-12-21 11:53:36 | 7 440 | 375 | 622 h 25 min 11 s | 25 j 22 h 25 min 11 s |

La durée totale additionne le temps enregistré par Codex et le temps estimé à partir des transcriptions de Claude Code. Les traitements simultanés s’additionnent.

## Codex

| Vérif. des prompts (Paris) | Prompts cumulés | Chats | Vérif. de la durée (Paris) | Durée cumulée des tours |
|---|---:|---:|---|---:|
| 2026-12-06 10:52:57 | 5 471 | 278 | 2026-12-06 10:55:10 | 476 h 52 min 59 s |
| 2026-12-06 11:01:43 | 5 476 | 279 | 2026-12-06 11:01:43 | 476 h 57 min 15 s |
| 2026-12-21 11:52:00 | 6 137 | 305 | 2026-12-21 11:52:00 | 498 h 29 min 16 s |

- Périmètre du relevé : historique local du projet Codex **BG2 Upscale** (`G:\AI\BG2_Upscale`), chats actifs et archivés disponibles. Le chat de ce relevé est inclus.
- Sources : sous `%USERPROFILE%\.codex`, sélectionner les chats dans `state_5.sqlite` (`threads`, projet ou chemin de travail normalisé) et joindre par identifiant de chat à `thread_history_1.sqlite`. Écarter les chats de sous-agents et de revue automatique.
- Prompts : compter les `thread_items` de type `userMessage`, relances et réponses comprises. Écarter les déclenchements `<heartbeat>` (11 sur 5 482 messages au premier relevé).
- Durée : sommer les `thread_turns.duration_ms` renseignées sur les mêmes chats, y compris les tours automatiques, échoués ou interrompus. Les tours simultanés s’additionnent et leur durée peut inclure des attentes. Premier relevé : 5 094 tours mesurés (1 716 778 664 ms) et 15 tours sans durée.

## Claude Code

| Vérif. des prompts (Paris) | Prompts cumulés | Chats | Vérif. de la durée (Paris) | Durée cumulée des tours |
|---|---:|---:|---|---:|
| 2026-12-06 10:54:35 | 1 051 | 61 | — | — |
| 2026-12-06 10:58:47 | 1 052 | 61 | — | — |
| 2026-12-06 11:00:20 | 1 053 | 61 | 2026-12-06 11:00:20 | 89 h 58 min 00 s |
| 2026-12-06 11:01:46 | 1 053 | 61 | 2026-12-06 11:01:46 | 89 h 58 min 19 s |
| 2026-12-21 11:53:36 | 1 303 | 70 | 2026-12-21 11:53:36 | 123 h 55 min 55 s |

- Commande : `python pipeline/scripts/claude_prompt_count.py` (heure de vérification, dernier prompt compté, prompts, chats, durée) ; `--all-projects` pour tous les projets ; `--until <ISO>` pour rejouer un relevé passé. Relevé 11:00:20 : dernier prompt compté à 10:59:22, tous projets 1 894 prompts / 162 chats.
- Durée : estimation, les transcripts Claude n’enregistrent aucune durée de tour. Un tour va d’une entrée `user` textuelle (prompt ou déclenchement automatique comme `<task-notification>`) à la dernière entrée `user`/`assistant` du fil principal avant le tour suivant ; `queue-operation` et autres entrées de service sont ignorées (elles ajoutaient ~394 h d’inactivité). Tours dédupliqués par `uuid`. Comme pour Codex, les attentes dans un tour sont incluses et les sessions simultanées s’additionnent. Premier relevé : 1 292 tours (323 880 828 ms).
- Périmètre : transcripts `%USERPROFILE%\.claude\projects\G--AI-BG2-Upscale\*.jsonl` (projet `G:\AI\BG2_Upscale`, onglet Code du desktop et CLI). Le chat de ce relevé est inclus. Hors périmètre, tous projets Claude confondus : 1 892 prompts / 162 chats.
- Comptage : 1 par entrée `type=user` portant du texte ou une image, dédupliquée par `uuid`. Compter les `sessionId` distincts retenus. Écarter `isSidechain`, `isMeta`, `isCompactSummary`, `toolUseResult` et les blocs `tool_result`.
- Préfixes Claude à écarter après retrait des espaces initiaux : `<local-command-stdout>`, `<local-command-stderr>`, `[Request interrupted`, `<side-sessions-event>`, `<ci-monitor-event>`, `<task-notification>`, `<command-message>`, `Caveat:`. Les commandes `/…` tapées comptent.

## Temps de jeu Steam

| Vérification (Paris) | Dernière fermeture (Paris) | Sessions | Durée cumulée | Équivalent en jours de 24 h |
|---|---|---:|---:|---:|
| 2026-12-06 11:06:41 | 2026-12-06 10:39:34 | 1 996 | 73 h 05 min 11 s | 3 j 01 h 05 min 11 s |
| 2026-12-21 11:52:34 | 2026-12-21 11:44:06 | 2 291 | 84 h 54 min 18 s | 3 j 12 h 54 min 18 s |

- Mise à jour : `python pipeline/scripts/bg2_steam_playtime.py`. Le script trouve `logs/gameprocess_log.txt` via le registre Windows. Si nécessaire, passer `--log <journal complet>`.
- Périmètre : Baldur’s Gate II: Enhanced Edition (Steam AppID `257350`) sur ce PC depuis le premier chat Codex du projet, le `2026-08-14 01:26:09` à Paris.
- Comptage : du premier processus suivi par Steam au retrait du jeu de la liste des applications en cours (`Remove 257350 from running list`), une fois par session terminée. Le temps où le jeu reste ouvert inclut les essais et l’inactivité. Les lancements hors suivi Steam et ceux d’un autre PC sont hors périmètre.
