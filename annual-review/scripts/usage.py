"""读取当前 Codex 登录工作区的个人用量。只输出统计，不读取会话。"""
import argparse
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from queue import Queue, Empty
from shutil import which
from subprocess import Popen, PIPE, DEVNULL, TimeoutExpired
import sys
from threading import Thread
from time import monotonic

FIELDS = ("lifetimeTokens", "peakDailyTokens", "longestRunningTurnSec",
          "longestStreakDays", "currentStreakDays")


def fetch():
    executable = which("codex")
    if not executable:
        raise RuntimeError("未找到 Codex CLI。也可以提供个人资料页的用量截图。")
    process = Popen([executable, "app-server", "--listen", "stdio://"],
                    stdin=PIPE, stdout=PIPE, stderr=DEVNULL, text=True, encoding="utf-8")
    replies = Queue()

    def read():
        try:
            for line in process.stdout:
                msg = json.loads(line)
                if isinstance(msg, dict) and "id" in msg and "method" not in msg:
                    replies.put(msg)
        except ValueError:
            replies.put(RuntimeError("无法解析 Codex 返回的内容，请核对 CLI 版本。"))
        finally:
            replies.put(None)

    def send(payload):
        process.stdin.write(json.dumps(payload) + "\n")
        process.stdin.flush()

    def request(sequence, method, **kwargs):
        send(dict(id=sequence, method=method, **kwargs))
        deadline = monotonic() + 30
        while True:
            reply = replies.get(timeout=max(0, deadline - monotonic()))
            if isinstance(reply, RuntimeError):
                raise reply
            if reply is None:
                raise RuntimeError("Codex 未返回用量。请核对 CLI 版本和登录状态。")
            if reply["id"] == sequence:
                if "error" in reply:
                    code = reply["error"].get("code")
                    raise RuntimeError(f"{method} 请求失败（{code}）。请检查 Codex 版本、工作区和登录方式。")
                return reply["result"]

    worker = Thread(target=read, daemon=True)
    worker.start()
    try:
        request(1, "initialize", params={"clientInfo": {
            "name": "annual_review", "title": "Annual Review", "version": "1.0.0"}})
        send({"method": "initialized", "params": {}})
        return request(2, "account/usage/read")
    finally:
        try:
            process.stdin.close()
        except BrokenPipeError:
            pass
        try:
            process.wait(timeout=3)
        except TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=3)
            except TimeoutExpired:
                process.kill()
                process.wait()
        worker.join()
        process.stdout.close()


def collect(include_daily):
    data = fetch()
    available = data.get("summary") or {}
    summary = {key: available.get(key) for key in FIELDS}
    if any(v is not None and (type(v) is not int or v < 0) for v in summary.values()):
        raise ValueError("个人资料数值格式异常")
    output = {"capturedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "summary": summary}
    if include_daily:
        daily = data.get("dailyUsageBuckets")
        if daily is not None:
            buckets = {}
            for row in daily:
                day = date.fromisoformat(row["startDate"]).isoformat()
                value = row["tokens"]
                if day in buckets or type(value) is not int or value < 0:
                    raise ValueError("每日记录中有重复日期或异常用量")
                buckets[day] = value
            output["dailyUsageBuckets"] = [
                {"startDate": day, "tokens": buckets[day]} for day in sorted(buckets)]
    if not any(v is not None for v in summary.values()) and not output.get("dailyUsageBuckets"):
        raise RuntimeError("当前工作区没有返回所选统计。可改用截图或手填。")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="另存为新的本地 JSON 文件，默认只在终端显示")
    parser.add_argument("--daily", action="store_true", help="同时保留服务返回的每日统计")
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error("输出文件已存在，请使用新文件名。")
    try:
        result = json.dumps(collect(args.daily), ensure_ascii=False, indent=2)
        if args.out:
            with open(args.out, "x", encoding="utf-8",
                      opener=lambda path, flags: os.open(path, flags, 0o600)) as output:
                output.write(result + "\n")
            print("用量统计已保存到", args.out)
        else:
            print(result)
    except Empty:
        sys.exit("Codex 读取超时。也可以提供个人资料页的用量截图。")
    except (RuntimeError, OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
