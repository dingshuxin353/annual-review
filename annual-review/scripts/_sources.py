"""Read the selected Codex stores without opening attachments or following source paths."""
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
from datetime import datetime
from gzip import open as gzip_open
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import zlib


def timestamp(value, zone):
    try:
        if isinstance(value, str) and not value.isdecimal():
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                return None
            return dt.astimezone(zone)
        value = int(value)
        return datetime.fromtimestamp(value / 1000 if value > 100000000000 else value, zone)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def label(value):
    if isinstance(value, dict):
        return "subagent" if "subagent" in value else "unknown"
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value):
        return value
    return "unknown"


def lines(path, errors):
    try:
        opener = gzip_open if path.suffix == ".gz" else open
        with opener(path, "rb") as stream:
            for number, raw in enumerate(stream, 1):
                if not raw.strip():
                    continue
                try:
                    item = json.loads(raw)
                    if isinstance(item, dict):
                        yield number, item
                        continue
                except (ValueError, UnicodeError):
                    pass
                errors["invalid_lines"] += 1
    except (OSError, EOFError, zlib.error):
        errors["unreadable_files"] += 1


def database(root, name, table, required, errors, stack):
    files = [p for p in root.glob(name + "_*.sqlite") if not p.is_symlink()
             and p.is_file() and re.fullmatch(name + r"_[0-9]+", p.stem)]
    if not files:
        return None, set()
    path = max(files, key=lambda p: int(p.stem.split("_")[-1]))
    if len(files) > 1:
        errors["older_databases_skipped"] += len(files) - 1
    if Path(str(path) + "-wal").exists():
        errors["wal_not_in_snapshot"] += 1
    try:
        db = stack.enter_context(closing(sqlite3.connect(
            path.as_uri() + "?mode=ro&immutable=1", uri=True)))
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        if required <= columns:
            return db, columns
    except sqlite3.Error:
        pass
    errors["unsupported_databases"] += 1
    return None, set()


def metadata(args, zone, stack, errors):
    root, stores = args.codex, args.store
    records = defaultdict(lambda: {"source": "unknown", "archive": None, "files": []})
    history, columns = None, set()
    if "sqlite" in stores:
        state, fields = database(root, "state", "threads", {"id"}, errors, stack)
        if state:
            names = sorted(fields & {"id", "thread_source", "source", "archived", "created_at",
                                     "created_at_ms", "updated_at", "updated_at_ms"})
            try:
                for row in state.execute("SELECT " + ",".join(names) + " FROM threads"):
                    d = dict(row)
                    rec = records[str(d["id"])]
                    rec.update(source=label(d.get("thread_source") or d.get("source")),
                               archive=bool(d["archived"]) if d.get("archived") is not None else None,
                               created=timestamp(d.get("created_at_ms") or d.get("created_at"), zone),
                               updated=timestamp(d.get("updated_at_ms") or d.get("updated_at"), zone))
            except sqlite3.Error:
                errors["state_read_errors"] += 1
        history, columns = database(root, "thread_history", "thread_items",
                                    {"thread_id", "item_type", "created_at_ms"}, errors, stack)
        if history:
            try:
                for row in history.execute(
                    "SELECT thread_id, count(created_at_ms) FROM thread_items "
                    "WHERE item_type IN ('userMessage','agentMessage') GROUP BY thread_id"
                ):
                    rec = records[str(row[0])]
                    rec["history"] = True
                    rec["has_dated_items"] = bool(row[1])
            except sqlite3.Error:
                errors["history_read_errors"] += 1
    if "jsonl" in stores:
        index = root / "session_index.jsonl"
        if args.archive == "both" and index.is_file() and not index.is_symlink():
            for _, item in lines(index, errors):
                if item.get("id"):
                    rec = records[str(item["id"])]
                    if not rec.get("updated"):
                        rec["updated"] = timestamp(item.get("updated_at"), zone)
        for directory in ("sessions", "archived_sessions"):
            if args.archive != "both" and (directory == "archived_sessions") != (args.archive == "archived"):
                continue
            base = root / directory
            if base.is_symlink() or not base.is_dir():
                continue
            for p in sorted(base.rglob("*.jsonl*")):
                if not p.name.endswith((".jsonl", ".jsonl.gz")) or not p.is_file():
                    continue
                if p.is_symlink() or not p.resolve().is_relative_to(base):
                    errors["links_skipped"] += 1
                    continue
                match = re.search(r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\.jsonl", p.name)
                if match and ((args.thread and match[1] not in args.thread) or match[1] in args.exclude_thread):
                    continue
                # Only a session header or a rollout filename can establish the identity.
                with closing(lines(p, errors)) as stream:
                    first = next(stream, (0, {}))[1]
                info = first.get("payload") if first.get("type") == "session_meta" else {}
                info = info if isinstance(info, dict) else {}
                tid = info.get("id") or (match.group(1) if match else None)
                if not tid:
                    errors["files_without_id"] += 1
                    continue
                rec = records[str(tid)]
                if rec["source"] == "unknown":
                    rec["source"] = label(info.get("thread_source") or info.get("source"))
                if rec["archive"] is None:
                    rec["archive"] = directory == "archived_sessions"
                rec["files"].append(p)
                if info.get("forked_from_id"):
                    rec["parent"] = str(info["forked_from_id"])
    return records, history, columns


def content(item):
    value = item.get("content", item.get("text", item.get("message")))
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(v["text"] for v in value if isinstance(v, dict)
                         and v.get("type", "text") in ("text", "input_text", "output_text")
                         and isinstance(v.get("text"), str))
    return ""


def rollout(path, zone, issues):
    for number, row in lines(path, issues):
        what, payload = row.get("type"), row.get("payload")
        if not isinstance(payload, dict):
            continue
        kind = payload.get("type")
        if what == "compacted":
            # Rewritten history has no reliable original time or authorship.
            issues["compacted"] += 1
            continue
        if what == "response_item" and kind == "message":
            role = payload.get("role")
        elif what == "event_msg" and kind in ("user_message", "agent_message"):
            role = "user" if kind == "user_message" else "assistant"
        else:
            continue
        if role in ("user", "assistant") and payload.get("phase") != "commentary":
            yield (timestamp(row.get("timestamp"), zone), role, content(payload),
                   number, what)


def sql_rows(db, columns, tid, zone, issues, first_ms, last_ms):
    body = next((name for name in ("item_json", "content_json", "text") if name in columns), None)
    names = ["created_at_ms", "item_type"] + sorted(columns & {"item_id", "rollout_ordinal"})
    if body:
        names.append(body)
    order = "created_at_ms" + (",rollout_ordinal" if "rollout_ordinal" in columns else "")
    sql = ("SELECT " + ",".join(names) + " FROM thread_items WHERE thread_id=? "
           "AND item_type IN ('userMessage','agentMessage') "
           "AND (created_at_ms IS NULL OR (created_at_ms>=? AND created_at_ms<?)) ORDER BY " + order)
    try:
        for record in db.execute(sql, (tid, first_ms, last_ms)):
            row = dict(record)
            role = "user" if row["item_type"] == "userMessage" else "assistant"
            value = row.get(body)
            text = ""
            if value and body == "text":
                text = value if isinstance(value, str) else ""
            elif value:
                try:
                    item = json.loads(value)
                    if isinstance(item, list):
                        item = {"content": item}
                    if isinstance(item, dict):
                        if item.get("phase") == "commentary":
                            continue
                        text = content(item)
                except (ValueError, UnicodeError, TypeError):
                    pass
            yield (timestamp(row["created_at_ms"], zone), role, text,
                   row.get("item_id") or row.get("rollout_ordinal"), "sqlite")
    except sqlite3.Error:
        issues["history_read_errors"] += 1


def read_threads(args, start, stop, gaps):
    zone = start.tzinfo
    with ExitStack() as stack:
        records, history, columns = metadata(args, zone, stack, gaps)
        if not records and not gaps:
            gaps["no_recognized_records"] += 1
        for tid, rec in sorted(records.items(), key=lambda pair: bool(pair[1].get("parent"))):
            if ((args.thread and tid not in args.thread) or tid in args.exclude_thread or
                    (args.source and rec["source"] not in args.source) or
                    (args.archive != "both" and rec["archive"] != (args.archive == "archived"))):
                gaps["out_of_scope_threads"] += 1
                continue
            if rec["source"].lower() == "subagent" and not (args.thread or args.source):
                gaps["subagent_threads_skipped"] += 1
                continue
            issues, seen, in_scope, missing = Counter(), Counter(), [], set()
            dated = rec.get("has_dated_items", False)
            streams = [(str(p.relative_to(args.codex)), rollout(p, zone, issues)) for p in rec["files"]]
            if rec.get("history"):
                streams.append(("thread_items", sql_rows(history, columns, tid, zone, issues,
                                                          int(start.timestamp()*1000), int(stop.timestamp()*1000))))
            for location, stream in streams:
                occurrences = Counter()
                for at, role, text, position, channel in stream:
                    if not at:
                        issues["undated_messages"] += 1
                        continue
                    dated = True
                    if not start <= at < stop:
                        continue
                    if not text.strip():
                        missing.add((at, role))
                        continue
                    # The same turn can appear in the event, response and SQLite records.
                    # Count occurrences in each stream so repeated short answers survive.
                    key = (at.date(), role, sha256(text.strip().encode("utf-8", "replace")).digest())
                    occurrences[channel, key] += 1
                    if occurrences[channel, key] <= seen[key]:
                        issues["duplicate_copies"] += 1
                        continue
                    seen[key] = occurrences[channel, key]
                    in_scope.append((at, role, text, location, position))
            missing.difference_update((at, role) for at, role, *_ in in_scope)
            if missing:
                issues["missing_messages"] += len(missing)
            gaps.update(issues)
            if not in_scope and not missing:
                if dated or (rec.get("created") and rec["created"] >= stop) or (
                        rec.get("updated") and rec["updated"] < start):
                    continue
                if not rec.get("updated") and not rec.get("created") and not issues:
                    gaps["unknown_period_threads"] += 1
                    continue
            in_scope.sort(key=lambda row: row[0])
            yield tid, rec, in_scope, missing, issues
