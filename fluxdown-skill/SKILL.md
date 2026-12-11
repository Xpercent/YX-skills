---
name: fluxdown-skill
description: 通过 FluxDown 的 aria2 兼容 JSON-RPC 发起下载并查询进度。当需要用命令行或脚本下载文件（HTTP/HTTPS/FTP/磁力链/种子）、查看下载进度与速度、暂停/继续/移除任务，或用户提到「用 FluxDown 下载」「推给下载器」时使用。
---

# FluxDown 下载

用 `scripts/fluxdown.py` 调用本机 FluxDown 的 aria2 兼容 JSON-RPC，完成添加下载、查询进度、管理任务。

## 前提

- FluxDown 正在运行，且「设置 → API 服务 → aria2 RPC 兼容」已开启。
- 默认地址 `http://127.0.0.1:17800/jsonrpc`，可用 `--rpc <url>` 或环境变量 `FLUXDOWN_RPC` 覆盖。
- 只用标准库，需要 `python`（Windows 上是 `python`，不是 `python3`）。

调用方式（路径相对本 SKILL.md 所在目录）：

```bash
python scripts/fluxdown.py <命令> [参数]
```

## 命令

| 命令 | 作用 |
|---|---|
| `add <url> [<url>...]` | 添加下载任务，支持 HTTP/HTTPS/FTP/磁力链 |
| `torrent <file.torrent>` | 添加种子文件 |
| `status <gid>` | 查看单个任务的进度、速度、保存目录 |
| `wait <gid>` | 轮询直到任务结束，任务完成时退出码为 0 |
| `list` | 列出正在下载的任务 |
| `list --waiting` / `list --stopped --limit N` | 列出等待中 / 已结束的任务 |
| `pause <gid>...` / `resume <gid>...` | 暂停 / 继续任务 |
| `pause-all` / `resume-all` | 暂停 / 继续全部任务 |
| `remove <gid>...` | 移除任务，**不会删除已下载的文件** |
| `stat` | 全局下载速度与任务数 |
| `version` | 接口版本与支持特性 |

通用参数（放在子命令前后都可以）：

- `--json`：输出原始 JSON，需要程序解析时使用。
- `--rpc <url>`：指定其他 FluxDown 实例。

`add` 的可选参数：`--dir <目录>`、`--out <文件名>`、`--pause`（添加后先暂停）、`--header 'Name: value'`（可重复）。

## 典型流程

```bash
# 1. 添加，返回 gid
python scripts/fluxdown.py add "https://example.com/file.zip" --dir "E:/Group/Downloads"

# 2. 等待完成（每 1 秒输出一次变化，完成时退出码 0）
python scripts/fluxdown.py wait <gid>

# 3. 大文件不想一直等，就只看一眼进度
python scripts/fluxdown.py status <gid>
```

## 注意事项

- **多个 URL 是多个独立任务**，不是同一个任务的镜像地址。
- `--dir` 用正斜杠（`E:/Group/Downloads`），避免 JSON 转义问题。
- `--out` 只在单个 URL 时有意义。
- **进度百分比可能拿不到**：源站没有返回 Content-Length 时 `totalLength` 一直是 `0`，此时输出 `?%`，应改用已下载字节数和速度判断进度；任务完成后也会保持 `0`。带 Content-Length 的源（如 GitHub raw）可以正常显示百分比。
- `wait` 的退出码：`0` 表示 `complete`，`1` 表示出错、被移除、暂停或超时。`--timeout <秒>` 可限制最长等待。
- `remove` 对进行中和已结束的任务都可用；已下载的文件保留，需要自己删。

## 排错

- `无法连接 FluxDown … 目标计算机积极拒绝`：FluxDown 没运行，或「API 服务」没开，或端口不对。
- `GID xxx is not found`：gid 写错，或该任务的记录已被清除（用 `list --stopped` 确认）。
- 输出为 `?%` 属正常现象，见上面关于 `totalLength` 的说明。

## 资源

- `scripts/fluxdown.py`：全部功能实现，无第三方依赖。
