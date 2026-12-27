#!/usr/bin/env python3
"""Plan and resume private Codex reading batches. Only scan opens the selected source."""
import argparse
from collections import Counter
from datetime import datetime, date, time, timedelta
from hashlib import sha256
import json
from math import ceil
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory, NamedTemporaryFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from _sources import read_threads

REPORTS = ["阅读清单.md", "对话片段.md", "年度周期表.md", "前后对照.md"]
SYSTEM = {"# AGENTS.md instructions": "</INSTRUCTIONS>",
          "<environment_context>": "</environment_context>",
          "<turn_aborted>": "</turn_aborted>",
          "<subagent_notification>": "</subagent_notification>",
          "<permissions instructions>": "</permissions instructions>",
          "<user_instructions>": "</user_instructions>"}
FENCE = re.compile(r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$")
SECRET = re.compile(r"(?i)\b(?:sk-[\w-]{15,}|Bearer\s+[\w./+=-]{10,}|"
                    r"(?:api[_-]?key|password|cookie|authorization)\s*[:=]\s*[^\n]+|"
                    r"data:image/[^\s]+)")


def clean(role, text):
    text = text.strip()
    while text.startswith(tuple(SYSTEM)):
        marker = next(end for start, end in SYSTEM.items() if text.startswith(start))
        text = text.partition(marker)[2].lstrip()
    text = SECRET.sub("〔已隐去〕", FENCE.sub("〔代码段〕", text)).strip()
    if role == "assistant" and len(text) > 900:
        text = text[:400] + "\n〔中段省略〕\n" + text[-500:]
    return text


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"


def write(path, value):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, path)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def estimate(text):
    # No tokenizer downloads. Use the actual distribution in the selected text.
    ascii_count = len(text.encode("ascii", "ignore"))
    other = len(text) - ascii_count
    return [ceil(ascii_count / 5 + other / 2), ceil(ascii_count / 2 + other * 1.5)]


def plus(a, b):
    return [x + y for x, y in zip(a, b)]


def costs(tokens):
    # Instructions, excerpts for verification, private notes and reply.
    return [tokens[0] + 600 + ceil(tokens[0] * .05) + 1000,
            tokens[1] + 1200 + ceil(tokens[1] * .2) + 3600]


def messages(key, rows, parent, seen, stats, sources, limit):
    """Remove matching inherited prefixes. Keep repeated answers within a conversation."""
    chain, inherited = sha256(), 0
    for number, (at, role, raw, _, _) in enumerate(rows, 1):
        chain.update(encode([at.isoformat(), role, raw]).encode())
        owner = seen.setdefault(chain.digest(), key)
        if owner != key and (owner == parent or number > 1):
            inherited = number
    for number, (at, role, raw, name, pos) in enumerate(rows, 1):
        stats["before_chars"] += len(raw)
        if number <= inherited:
            stats["inherited"] += 1
            continue
        text = clean(role, raw)
        if not text:
            stats["filtered"] += 1
            continue
        stats["after_chars"] += len(text)
        base = f"{key}.{number}"
        sources[base] = [name, pos, text != raw]
        part = 0
        while text:
            # A single long message may need several pieces. Keep its source and order.
            block = text[:max(1, (limit - 140) * 2 // 3)]
            if len(text) > len(block):
                boundary = max(block.rfind("\n"), block.rfind("。"))
                if boundary >= len(block) // 2:
                    block = block[:boundary + 1]
            part += 1
            item = {"id": f"{base}.{part}", "time": at.isoformat(), "role": role, "text": block}
            amount = estimate(encode(item))
            while amount[1] > limit:
                block = block[:len(block)//2]
                item["text"] = block
                amount = estimate(encode(item))
            yield item, amount
            text = text[len(block):]


def split(items, limit):
    buffer, total = [], 0
    for item, amount in items:
        if buffer and total + amount[1] > limit:
            # Prefer a new request at a turn boundary to separating question and answer.
            cut = len(buffer)
            if item["role"] != "user":
                cut = next((i for i in range(len(buffer)-1, 0, -1)
                            if buffer[i][0]["role"] == "user"), cut)
            if sum(x[1][1] for x in buffer[cut:]) + amount[1] > limit:
                cut = len(buffer)
            yield buffer[:cut]
            buffer = buffer[cut:]
            total = sum(x[1][1] for x in buffer)
        buffer.append((item, amount))
        total += amount[1]
    if buffer:
        yield buffer


def inventory(args, start, stop, tmp):
    gaps = Counter()
    stats = Counter(before_chars=0, after_chars=0, filtered=0, inherited=0)
    counts = Counter(readable=0, partial=0, index_only=0)
    archives = Counter(active=0, archived=0, unknown=0)
    months, lookup, refs, known, seen, segments = {}, {}, {}, {}, {}, []
    for m in range(start.month, (stop - timedelta(days=1)).month + 1):
        months[f"{start.year}-{m:02d}"] = Counter(readable=0, partial=0, missing=0,
                                                  user_messages=0, selected_user_messages=0)
    for tid, rec, rows, missing, issues in read_threads(args, start, stop, gaps):
        key = f"T{len(lookup)+1:06d}"
        known[tid] = key
        user_months = Counter(at.strftime("%Y-%m") for at, role, *_ in rows if role == "user")
        lost = {at.strftime("%Y-%m") for at, role in missing if role == "user"}
        status = "readable" if user_months else "index_only"
        if rows and (not user_months or any(k != "duplicate_copies" for k in issues)):
            status = "partial"
        counts[status] += 1
        archives[{True: "archived", False: "active", None: "unknown"}[rec["archive"]]] += 1
        for month in set(user_months) | lost:
            months[month]["user_messages"] += user_months[month]
            months[month][status if month in user_months else "missing"] += 1
        lookup[key] = {"thread": tid, "source": rec["source"], "archived": rec["archive"],
                       "status": status, "issues": issues, "months": sorted(user_months),
                       "missing_months": sorted(lost)}
        if not user_months:
            if rows:
                gaps["no_user_text"] += 1
            continue
        items = messages(key, rows, known.get(rec.get("parent")), seen, stats, refs, args.batch_tokens)
        prior = stats.copy()
        for i, chunk in enumerate(split(items, args.batch_tokens), 1):
            name = f"{key}-{i}"
            path = tmp / name
            with path.open("w", encoding="utf-8") as f:
                for item, _ in chunk:
                    f.write(encode(item))
                    if item["role"] == "user" and item["id"].endswith(".1"):
                        months[item["time"][:7]]["selected_user_messages"] += 1
            segments.append({"segment": name, "thread": key, "source": rec["source"],
                             "archived": rec["archive"], "status": status,
                             "first": chunk[0][0]["id"], "last": chunk[-1][0]["id"],
                             "months": sorted({item["time"][:7] for item, _ in chunk}),
                             "messages": len(chunk),
                             "input": [sum(t[j] for _, t in chunk) for j in (0, 1)]})
        lookup[key]["text"] = stats - prior
        if stats["after_chars"] == prior["after_chars"]:
            gaps["empty_after_filter"] += 1
    write(tmp / "sources.json", {"threads": lookup, "positions": refs})
    coverage = {"since": start.date().isoformat(), "until": (stop-timedelta(days=1)).date().isoformat(),
                "timezone": str(start.tzinfo), "threads": counts, "archive": archives,
                "months": months, "gaps": gaps,
                "text": stats, "unmatched_thread_ids": len(set(args.thread) - set(known))}
    write(tmp / "coverage.json", coverage)
    return coverage, segments


def batches(segments, limit):
    """Take a short, cross-month and longer first segment when space permits."""
    first = {s["thread"]: s for s in reversed(segments)}
    ordered = sorted(first.values(), key=lambda s: s["input"][1])
    if not ordered:
        return
    trial, remaining = [], limit
    for candidates in (ordered, [s for s in ordered if len(s["months"]) > 1], reversed(ordered)):
        found = next((s for s in candidates if s not in trial and s["input"][1] <= remaining), None)
        if found:
            trial.append(found)
            remaining -= found["input"][1]
    if trial:
        yield trial
    group, remaining = [], limit
    for s in segments:
        if s in trial:
            continue
        if group and remaining < s["input"][1]:
            yield group
            group, remaining = [], limit
        remaining -= s["input"][1]
        group.append(s)
    if group:
        yield group


def scan(args):
    zone = ZoneInfo(args.timezone)
    first = args.since or date(args.year, 1, 1)
    last = args.until or date(args.year, 12, 31)
    if first.year != args.year or last.year != args.year or first > last:
        raise ValueError("起止日期必须属于指定年份，并按时间先后排列。")
    start = datetime.combine(first, time.min, zone)
    stop = datetime.combine(last + timedelta(days=1), time.min, zone)
    args.codex = args.codex.expanduser().resolve(strict=True)
    if not args.codex.is_dir() or args.out.is_relative_to(args.codex):
        raise ValueError("请指定源目录，并在源目录外新建私人输出目录。")
    if args.out.exists():
        raise ValueError("输出目录已经存在。请用 status 查看进度，重新盘点须指定新目录。")
    args.store = args.store or ["jsonl", "sqlite"]
    plan = {"budget": args.budget, "reserve": args.reserve, "batch_tokens": args.batch_tokens,
            "batches": [], "spent": 0, "calibration": 1.0}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as home:
        tmp = Path(home)
        coverage, segments = inventory(args, start, stop, tmp)
        prior = {}
        for idx, group in enumerate(batches(segments, args.batch_tokens), 1):
            bid = f"B{idx:05d}"
            path = tmp / "batches" / bid
            path.mkdir(parents=True)
            dependencies = {prior[s["thread"]] for s in group if s["thread"] in prior}
            if idx > 1:
                dependencies.add(plan["batches"][0]["id"])
            dependencies = sorted(dependencies)
            with (path / "input.jsonl").open("wb") as f:
                for segment in group:
                    source = tmp / segment["segment"]
                    f.write(source.read_bytes())
                    source.unlink()
                    prior[segment["thread"]] = bid
            tokens = [sum(x["input"][j] for x in group) for j in (0, 1)]
            write(path / "manifest.json", {"id": bid, "trial": idx == 1, "segments": group,
                                          "reports": REPORTS, "depends_on": dependencies,
                                          "input": tokens, "estimate": costs(tokens)})
            plan["batches"].append({"id": bid, "state": "pending", "depends_on": dependencies,
                                    "lines": sum(s["messages"] for s in group),
                                    "input": tokens, "next_line": 1, "attempts": []})
        write(tmp / "plan.json", plan)
        tmp.rename(args.out)
    print(encode({"coverage": coverage, "progress": summary(plan)}), end="")


def expected(plan, batch):
    if batch["state"] == "active":
        return batch["reserved"]
    return [ceil(x * plan["calibration"]) for x in costs(batch["input"])]


def summary(plan):
    states, remaining, measured = Counter(), [0, 0], 0
    assigned, processed = 0, 0
    for batch in plan["batches"]:
        states[batch["state"]] += 1
        assigned += batch["lines"]
        processed += batch["next_line"] - 1
        measured += sum(attempt["actual"] or 0 for attempt in batch["attempts"])
        if batch["state"] != "done":
            remaining = plus(remaining, expected(plan, batch))
    return {"states": states, "processed_pieces": processed, "pending_pieces": assigned-processed,
            "spent": plan["spent"], "measured": measured, "estimated_spent": plan["spent"]-measured,
            "remaining": remaining, "review_and_writing": plan["reserve"],
            "total": [plan["spent"] + plan["reserve"] + x for x in remaining],
            "budget": plan["budget"], "calibration": plan["calibration"]}


def folder(root, bid):
    path = root / "batches" / bid
    if not re.fullmatch(r"B[0-9]{5,}", bid) or path.resolve() != path or not path.is_dir():
        raise ValueError("批次目录无效。")
    for name in ("input.jsonl", "manifest.json"):
        if (path / name).is_symlink() or not (path / name).is_file():
            raise ValueError("批次文件缺失或为链接。")
    return path


def locate(args):
    path = folder(args.out, args.batch)
    plan = read(args.out / "plan.json")
    if not any(b["id"] == args.batch and b["state"] in ("active", "done", "paused")
               for b in plan["batches"]):
        raise ValueError("请先领取指定批次。")
    with (path / "input.jsonl").open(encoding="utf-8") as f:
        for line, raw in enumerate(f, 1):
            if json.loads(raw)["id"] == args.piece:
                sources = read(args.out / "sources.json")
                key = args.piece.split(".")[0]
                name, pos, changed = sources["positions"][args.piece.rsplit(".", 1)[0]]
                result = {"line": line, "source": name, "position": pos, "edited": changed}
                if name == "thread_items":
                    result["thread"] = sources["threads"][key]["thread"]
                print(encode(result), end="")
                return
    raise ValueError("本批次中没有这个片段。")


def claim(args, plan):
    done = {b["id"] for b in plan["batches"] if b["state"] == "done"}
    active = sum(b["reserved"][1] for b in plan["batches"] if b["state"] == "active")
    for batch in plan["batches"]:
        if batch["state"] not in ("pending", "paused") or not set(batch["depends_on"]) <= done:
            continue
        path = folder(args.out, batch["id"])
        reserved = expected(plan, batch)
        needed = plan["spent"] + plan["reserve"] + active + reserved[1]
        if plan["budget"] is not None and needed > plan["budget"]:
            return {"state": "budget_limit", "next": batch["id"], "required_total": needed}
        batch.update(state="active", reserved=reserved)
        return {"state": "active", "batch": batch["id"], "directory": str(path),
                "from_line": batch["next_line"], "estimate": reserved}
    return {"state": "complete" if len(done) == len(plan["batches"]) else "waiting"}


def record(args, plan):
    batch = next((b for b in plan["batches"] if b["id"] == args.batch), None)
    if not batch or batch["state"] != "active":
        raise ValueError("只能更新正在处理的批次。")
    path = folder(args.out, args.batch)
    finish = args.command == "finish"
    through = getattr(args, "through", None)
    if finish or through:
        for name in REPORTS:
            report = path / name
            if report.is_symlink() or not report.is_file() or not report.read_text(encoding="utf-8").strip():
                raise ValueError("缺少有效的批次材料 " + name)
    with (path / "input.jsonl").open(encoding="utf-8") as stream:
        rows = stream.readlines()
    if len(rows) != batch["lines"]:
        raise ValueError("输入行数与盘点记录不符。请先核实文件。")
    first = batch["next_line"] - 1
    last = len(rows) if finish else first
    if through:
        last = next((i + 1 for i in range(first, len(rows)) if json.loads(rows[i])["id"] == through), 0)
        if not last or last == len(rows):
            raise ValueError("请使用本次已处理的最后一个片段编号。全部完成请用 finish。")
    remaining = [0, 0]
    for row in rows[last:]:
        remaining = plus(remaining, estimate(row))
    projected = batch.pop("reserved")
    charge = args.actual_tokens if args.actual_tokens is not None else projected[1]
    batch["attempts"].append({"from_line": first+1, "through_line": last,
                              "estimated": projected, "actual": args.actual_tokens, "charged": charge})
    batch.update(state="done" if finish else "paused", next_line=last+1, input=remaining)
    plan["spent"] += charge
    if finish and args.actual_tokens is not None and first == 0:
        raw = read(path / "manifest.json")["estimate"]
        plan["calibration"] = round(max(1.0, args.actual_tokens * 1.15 / raw[1]), 4)
    return {"state": batch["state"], "batch": args.batch, "charged": charge}


def update(args):
    # The coordinator serializes changes. An OS lock also protects concurrent claims.
    with (args.out / "coverage.json").open("rb") as lock:
        if os.name != "nt":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        plan = read(args.out / "plan.json")
        result = {}
        if args.command == "claim":
            result = claim(args, plan)
        elif args.command == "budget":
            plan["budget"] = args.budget
        elif args.command in ("finish", "pause"):
            result = record(args, plan)
        else:
            result["active"] = [b["id"] for b in plan["batches"] if b["state"] == "active"]
            result["paused"] = [b["id"] for b in plan["batches"] if b["state"] == "paused"]
        if args.command != "status":
            write(args.out / "plan.json", plan)
        print(encode({**result, "progress": summary(plan)}), end="")


def nonnegative(value):
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("请输入非负整数。")
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("scan", "status", "claim", "pause", "finish", "budget", "locate"):
        cmd = commands.add_parser(action)
        cmd.add_argument("--out", required=True, type=Path)
        if action == "scan":
            cmd.add_argument("--codex", type=Path, required=True)
            cmd.add_argument("--year", type=int, required=True)
            cmd.add_argument("--timezone", required=True)
            cmd.add_argument("--since", type=date.fromisoformat)
            cmd.add_argument("--until", type=date.fromisoformat)
            for flag in ("source", "thread", "exclude-thread"):
                cmd.add_argument("--" + flag, action="append", default=[])
            cmd.add_argument("--archive", choices=["active", "archived", "both"], default="both")
            cmd.add_argument("--store", action="append", choices=["jsonl", "sqlite"])
            cmd.add_argument("--batch-tokens", type=int, default=16000)
            cmd.add_argument("--reserve", type=nonnegative, default=8000)
        if action in ("scan", "budget"):
            cmd.add_argument("--budget", type=nonnegative, required=action == "budget")
        if action in ("pause", "finish", "locate"):
            cmd.add_argument("--batch", required=True)
        if action in ("pause", "finish"):
            cmd.add_argument("--actual-tokens", type=nonnegative)
        if action == "locate":
            cmd.add_argument("--piece", required=True)
        if action == "pause":
            cmd.add_argument("--through")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        args.out = args.out.expanduser().resolve()
        if args.out.is_relative_to(Path(__file__).resolve().parents[1]):
            raise ValueError("私人材料必须保存在 Skill 安装目录之外。")
        if args.command == "scan":
            if args.batch_tokens < 512:
                raise ValueError("每批输入预算至少为 512 Token。")
            scan(args)
        elif args.command == "locate":
            locate(args)
        else:
            update(args)
    except (OSError, ValueError, KeyError, OverflowError, ZoneInfoNotFoundError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
