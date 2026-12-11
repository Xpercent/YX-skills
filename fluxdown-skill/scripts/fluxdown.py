#!/usr/bin/env python3
"""FluxDown aria2 兼容 JSON-RPC 的命令行封装：发起下载、查询进度、管理任务。"""

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_RPC = "http://127.0.0.1:17800/jsonrpc"
TASK_KEYS = ["gid", "status", "completedLength", "totalLength", "downloadSpeed", "dir", "files"]


class RpcError(Exception):
    pass


def call(method, params=None, rpc=None):
    url = rpc or os.environ.get("FLUXDOWN_RPC", DEFAULT_RPC)
    body = json.dumps(
        {"jsonrpc": "2.0", "id": "fluxdown-skill", "method": method, "params": params or []}
    ).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.URLError as exc:
        raise RpcError(
            f"无法连接 FluxDown（{url}）：{exc.reason}。请确认 FluxDown 正在运行且「API 服务」已开启。"
        ) from None
    if "error" in payload:
        error = payload["error"]
        raise RpcError(f"{method} 失败：{error.get('message', error)}")
    return payload.get("result")


def human_size(value):
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f}{unit}" if unit == "B" else f"{size:.1f}{unit}"
        size /= 1024


def task_name(task):
    files = task.get("files") or []
    if not files:
        return "-"
    path = (files[0].get("path") or "").replace("\\", "/").rstrip("/")
    return path.split("/")[-1] or "-"


def percent(task):
    total = int(task.get("totalLength") or 0)
    done = int(task.get("completedLength") or 0)
    return f"{done * 100 // total}%" if total > 0 else "?%"


def format_task(task):
    return (
        f"{task.get('gid')}  {task.get('status')}  {percent(task)}  "
        f"{human_size(task.get('completedLength'))}/{human_size(task.get('totalLength'))}  "
        f"{human_size(task.get('downloadSpeed'))}/s  {task_name(task)}"
    )


def output(args, result, lines):
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for line in lines:
            print(line)
    return 0


def cmd_add(args):
    options = {}
    if args.dir:
        options["dir"] = args.dir
    if args.out:
        options["out"] = args.out
    if args.pause:
        options["pause"] = "true"
    if args.header:
        options["header"] = args.header
    tasks = []
    for url in args.urls:
        gid = call("aria2.addUri", [[url], options], args.rpc)
        tasks.append({"gid": gid, "url": url})
    return output(args, tasks, [f"已添加 {t['gid']}  {t['url']}" for t in tasks])


def cmd_torrent(args):
    with open(args.file, "rb") as handle:
        data = base64.b64encode(handle.read()).decode()
    options = {"dir": args.dir} if args.dir else {}
    gid = call("aria2.addTorrent", [data, [], options], args.rpc)
    return output(args, {"gid": gid}, [f"已添加 {gid}  {args.file}"])


def cmd_status(args):
    task = call("aria2.tellStatus", [args.gid, TASK_KEYS], args.rpc)
    lines = [format_task(task)]
    if task.get("dir"):
        lines.append(f"目录 {task['dir']}")
    return output(args, task, lines)


def cmd_wait(args):
    deadline = time.time() + args.timeout if args.timeout else None
    last = None
    task = {}
    while True:
        task = call("aria2.tellStatus", [args.gid, TASK_KEYS], args.rpc)
        line = json.dumps(task, ensure_ascii=False) if args.json else format_task(task)
        if line != last:
            print(line, flush=True)
            last = line
        if task.get("status") not in ("active", "waiting"):
            break
        if deadline and time.time() >= deadline:
            print(f"超时：{args.timeout} 秒内任务未结束", file=sys.stderr)
            return 1
        time.sleep(args.interval)
    return 0 if task.get("status") == "complete" else 1


def cmd_list(args):
    if args.stopped:
        tasks = call("aria2.tellStopped", [0, args.limit, TASK_KEYS], args.rpc)
    elif args.waiting:
        tasks = call("aria2.tellWaiting", [0, args.limit, TASK_KEYS], args.rpc)
    else:
        tasks = call("aria2.tellActive", [TASK_KEYS], args.rpc)
    return output(args, tasks, [format_task(t) for t in tasks] or ["没有任务"])


def cmd_pause(args):
    for gid in args.gids:
        call("aria2.pause", [gid], args.rpc)
    return output(args, {"gids": args.gids}, [f"已暂停 {gid}" for gid in args.gids])


def cmd_resume(args):
    for gid in args.gids:
        call("aria2.unpause", [gid], args.rpc)
    return output(args, {"gids": args.gids}, [f"已继续 {gid}" for gid in args.gids])


def cmd_pause_all(args):
    call("aria2.pauseAll", [], args.rpc)
    return output(args, {"ok": True}, ["已暂停全部任务"])


def cmd_resume_all(args):
    call("aria2.unpauseAll", [], args.rpc)
    return output(args, {"ok": True}, ["已继续全部任务"])


def cmd_remove(args):
    removed = []
    for gid in args.gids:
        try:
            call("aria2.remove", [gid], args.rpc)
        except RpcError:
            # 已结束的任务不在下载队列里，只能清记录
            call("aria2.removeDownloadResult", [gid], args.rpc)
        removed.append(gid)
    return output(args, {"gids": removed}, [f"已移除 {gid}（已下载的文件保留）" for gid in removed])


def cmd_stat(args):
    stat = call("aria2.getGlobalStat", [], args.rpc)
    line = (
        f"下载 {human_size(stat.get('downloadSpeed'))}/s  上传 {human_size(stat.get('uploadSpeed'))}/s  "
        f"活动中 {stat.get('numActive')}  等待 {stat.get('numWaiting')}  已结束 {stat.get('numStopped')}"
    )
    return output(args, stat, [line])


def cmd_version(args):
    info = call("aria2.getVersion", [], args.rpc)
    return output(args, info, [f"aria2 兼容接口 {info.get('version')}  {', '.join(info.get('enabledFeatures', []))}"])


def build_parser():
    # 全局参数同时挂在主解析器和子解析器上，子解析器用 SUPPRESS 避免覆盖主解析器的值
    def add_common(target, suppress):
        default = argparse.SUPPRESS if suppress else None
        target.add_argument("--rpc", default=default, help=f"JSON-RPC 地址，默认 {DEFAULT_RPC}，可用环境变量 FLUXDOWN_RPC 覆盖")
        target.add_argument("--json", action="store_true", default=argparse.SUPPRESS if suppress else False, help="输出原始 JSON，便于程序解析")

    parser = argparse.ArgumentParser(description="FluxDown 下载器命令行封装")
    add_common(parser, suppress=False)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_sub(name, help_text):
        child = sub.add_parser(name, help=help_text)
        add_common(child, suppress=True)
        return child

    p = add_sub("add", "添加下载任务（HTTP/HTTPS/FTP/磁力链）")
    p.add_argument("urls", nargs="+", help="每个 URL 创建一个独立任务")
    p.add_argument("--dir", help="保存目录，用正斜杠，例如 E:/Group/Downloads")
    p.add_argument("--out", help="保存文件名，仅单个 URL 时使用")
    p.add_argument("--pause", action="store_true", help="添加后暂停，不立即下载")
    p.add_argument("--header", action="append", help="请求头，格式 'Name: value'，可重复")
    p.set_defaults(func=cmd_add)

    p = add_sub("torrent", "添加种子文件任务")
    p.add_argument("file", help="本地 .torrent 文件路径")
    p.add_argument("--dir", help="保存目录")
    p.set_defaults(func=cmd_torrent)

    p = add_sub("status", "查看单个任务进度")
    p.add_argument("gid")
    p.set_defaults(func=cmd_status)

    p = add_sub("wait", "轮询直到任务结束，退出码 0 表示下载完成")
    p.add_argument("gid")
    p.add_argument("--interval", type=float, default=1.0, help="轮询间隔秒数")
    p.add_argument("--timeout", type=float, default=0, help="最长等待秒数，0 表示不限")
    p.set_defaults(func=cmd_wait)

    p = add_sub("list", "列出任务")
    p.add_argument("--waiting", action="store_true", help="列出等待中的任务")
    p.add_argument("--stopped", action="store_true", help="列出已结束的任务")
    p.add_argument("--limit", type=int, default=20, help="waiting/stopped 最多返回条数")
    p.set_defaults(func=cmd_list)

    p = add_sub("pause", "暂停任务")
    p.add_argument("gids", nargs="+")
    p.set_defaults(func=cmd_pause)

    p = add_sub("resume", "继续任务")
    p.add_argument("gids", nargs="+")
    p.set_defaults(func=cmd_resume)

    p = add_sub("pause-all", "暂停全部任务")
    p.set_defaults(func=cmd_pause_all)

    p = add_sub("resume-all", "继续全部任务")
    p.set_defaults(func=cmd_resume_all)

    p = add_sub("remove", "移除任务（不删除已下载文件）")
    p.add_argument("gids", nargs="+")
    p.set_defaults(func=cmd_remove)

    p = add_sub("stat", "全局速度与任务数")
    p.set_defaults(func=cmd_stat)

    p = add_sub("version", "接口版本与特性")
    p.set_defaults(func=cmd_version)

    return parser


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except RpcError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
