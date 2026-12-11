# YX-skills

个人自用的 Qoder Skills 集合。每个 skill 是一个独立目录，让 AI 能直接调用本机工具完成任务。

## 技能列表

| Skill | 作用 |
|---|---|
| [fluxdown-skill](fluxdown-skill/) | 通过 aria2 兼容 JSON-RPC 驱动本机 FluxDown 下载器：添加下载、查询进度与速度、暂停/继续/移除任务 |

## 安装

把需要的 skill 目录复制到 Qoder 的 skills 目录，然后执行 `/skills reload`：

```bash
# 用户级，所有项目可用
cp -r fluxdown-skill ~/.qoder-cn/skills/

# 或项目级，只对当前项目生效
cp -r fluxdown-skill <项目根目录>/.qoder/skills/
```

之后可以直接用 `/fluxdown-skill` 调用，或让 AI 在合适的任务中自动触发。

## fluxdown-skill

封装了 FluxDown 的 aria2 兼容接口，纯 Python 标准库实现，无第三方依赖。

前提：FluxDown 正在运行，且「设置 → API 服务 → aria2 RPC 兼容」已开启（默认 `http://127.0.0.1:17800/jsonrpc`，可用 `--rpc` 或环境变量 `FLUXDOWN_RPC` 覆盖）。

```bash
python scripts/fluxdown.py add "https://example.com/file.zip" --dir "E:/Group/Downloads"
python scripts/fluxdown.py status <gid>          # 查看进度
python scripts/fluxdown.py wait <gid>            # 轮询到结束，完成时退出码 0
python scripts/fluxdown.py list                  # 正在下载的任务
python scripts/fluxdown.py remove <gid>          # 移除任务，不删除已下载文件
```

加 `--json` 输出原始 JSON，便于程序或 AI 解析。

注意：源站没有返回 Content-Length 时拿不到文件总大小，进度会显示 `?%`，此时用已下载字节数和速度判断进度。

## 目录结构

```
YX-skills/
├── README.md
└── fluxdown-skill/
    ├── SKILL.md            # 技能说明与使用指引
    └── scripts/
        └── fluxdown.py     # 功能实现
```
