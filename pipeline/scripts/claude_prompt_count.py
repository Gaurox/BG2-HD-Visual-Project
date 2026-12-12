"""Compte les prompts utilisateur Claude Code d'un projet (suivi docs/SUIVI_TRAVAIL_IA.md).

Usage :
  python pipeline/scripts/claude_prompt_count.py                 # projet G--AI-BG2-Upscale
  python pipeline/scripts/claude_prompt_count.py --all-projects  # tous projets Claude
  python pipeline/scripts/claude_prompt_count.py --until 2026-12-06T10:58:31+01:00  # rejouer un relevé

Règles : 1 par entrée `type=user` avec texte ou image, dédupliquée par `uuid`.
Écartés : isSidechain, isMeta, isCompactSummary, tool_result, notifications et sorties de commandes.
"""
import argparse, collections, glob, json, os
from datetime import datetime
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
EXCLUDED_PREFIXES = (
    "<local-command-stdout>", "<local-command-stderr>", "[Request interrupted",
    "<side-sessions-event>", "<ci-monitor-event>", "<task-notification>",
    "<command-message>", "Caveat:",
)


def prompt_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict)]
        if any(b.get("type") == "tool_result" for b in blocks):
            return None
        texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        if texts or any(b.get("type") == "image" for b in blocks):
            return "\n".join(texts) or "[image]"
    return None


def turn_durations(paths, until=None):
    """Durée estimée des tours : aucun champ de durée dans les transcripts Claude.

    Un tour commence à une entrée user textuelle (prompt ou déclenchement automatique, ex.
    <task-notification>) et finit à la dernière entrée user/assistant du fil principal avant le tour suivant.
    Tours dédupliqués par uuid de départ (sessions reprises).
    """
    total, seen = 0, set()
    for path in paths:
        rows = []
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                ts = e.get("timestamp")
                # queue-operation, snapshots, etc. sont horodatés hors tour : seuls user/assistant comptent.
                if not ts or e.get("isSidechain") or e.get("type") not in ("user", "assistant"):
                    continue
                when = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if until and when > until:
                    continue
                start = (e.get("type") == "user" and not e.get("isMeta") and not e.get("isCompactSummary")
                         and e.get("toolUseResult") is None)
                text = prompt_text(e.get("message", {}).get("content")) if start else None
                start = text is not None and not text.lstrip().startswith(
                    ("<local-command-stdout>", "<local-command-stderr>", "[Request interrupted", "Caveat:"))
                rows.append((when, start, e.get("uuid")))
        rows.sort(key=lambda r: r[0])
        cur = None
        for when, start, uuid in rows + [(None, True, None)]:
            if start:
                if cur and cur[0] not in seen:
                    seen.add(cur[0])
                    total += int((cur[2] - cur[1]).total_seconds() * 1000)
                cur = (uuid, when, when) if when else None
            elif cur:
                cur = (cur[0], cur[1], max(cur[2], when))
    return total, len(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--project", default="G--AI-BG2-Upscale")
    ap.add_argument("--all-projects", action="store_true")
    ap.add_argument("--until", help="horodatage ISO ; ignore les prompts postérieurs")
    args = ap.parse_args()
    until = datetime.fromisoformat(args.until) if args.until else None

    pattern = os.path.join(args.root, "*" if args.all_projects else args.project, "*.jsonl")
    seen, sessions, last = set(), set(), None
    per_project, dups = collections.Counter(), 0
    for path in glob.glob(pattern):
        project = os.path.basename(os.path.dirname(path))
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if (e.get("type") != "user" or e.get("isSidechain") or e.get("isMeta")
                        or e.get("isCompactSummary") or e.get("toolUseResult") is not None):
                    continue
                text = prompt_text(e.get("message", {}).get("content"))
                if text is None or text.lstrip().startswith(EXCLUDED_PREFIXES):
                    continue
                ts = e.get("timestamp")
                when = datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
                if until and when and when > until:
                    continue
                if e.get("uuid") in seen:
                    dups += 1
                    continue
                seen.add(e.get("uuid"))
                sessions.add(e.get("sessionId"))
                per_project[project] += 1
                if when and (last is None or when > last):
                    last = when

    turns_ms, turns = turn_durations(glob.glob(pattern), until)
    now = datetime.now(PARIS)
    h, rem = divmod(turns_ms // 1000, 3600)
    print(f"relevé        : {now:%Y-%m-%d %H:%M:%S %z} (Europe/Paris)")
    print(f"durée tours   : {h} h {rem // 60:02d} min {rem % 60:02d} s ({turns} tours, {turns_ms} ms)")
    print(f"dernier prompt: {last.astimezone(PARIS):%Y-%m-%d %H:%M:%S %z}" if last else "dernier prompt: -")
    if args.all_projects:
        for p, n in per_project.most_common():
            print(f"  {n:6} {p}")
    print(f"prompts       : {sum(per_project.values())}")
    print(f"chats         : {len(sessions)}")
    print(f"doublons uuid : {dups}")


if __name__ == "__main__":
    main()
