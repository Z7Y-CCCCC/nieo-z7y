# 赛尔号 1 · 尼尔号 z7y 版本

**Windows x64 · 单人冒险与双人房间 · v1.1.0**　|　[从私有发行版恢复](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0)　·　[版本总结](z7y版本总结.md)　·　[内容目录](app/verification/audit/content-catalog.csv)

已经有完整文件夹或本地完整 ZIP？把 ZIP **全部解压**，双击 `z7y.cmd`，点「开始游戏」。登录服务、游戏服务和资源服务会随客户端一起启停。无需单独启动服务器，也不要直接运行原版程序。

如果启动器显示就绪后放了一会儿，点游戏却又要等很久，可用 [Windows 快速入口](tools/windows-launch/README.md)。它只在已就绪时短暂保持 Ubuntu 运行，不改 v1.1.0 包内文件，也不需要重新下载游戏。第一次唤醒仍需等待。

![z7y 启动器：开始游戏、好友联机、GM 工作台、备份与恢复、游玩指南](guide/z7y-launcher.png)

## 先和朋友碰面

两边各自使用 1.1.0 完整包，点「好友联机」，进入飞船（地图 1）。切回自动打开的房间页，或在游戏中按 **F6** 打开它。房主创建、私发房间码，朋友粘贴加入。不要关闭最初连接的标签页。进同一张公共地图就能互相看到、移动、发中文消息和邀请首发精灵 1 对 1 切磋。切磋不写入角色档，也不发奖励。

房间码使用 PeerJS 配对和 WebRTC 传输，配对服务不可用时可试「互发邀请」。网络无法直连时可选自己的 TURN 中继或[自建 HTTPS 房间服](app/friends/房间服说明.txt)。[房间码](app/verification/audit/native-short.json)、[互发邀请](app/verification/audit/native-manual.json)和[自建服](app/verification/audit/native-server.json)均通过同机双原版客户端测试，不是两地公网实测。好友不需要你的 GitHub 登录信息或存档。

## 从 GitHub 找回整套程序

1. 在 Windows x64 上安装并登录 GitHub CLI（`gh auth login`），使用能看到本私有仓库的账号。
2. 从 [v1.1.0 发行页](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) 把 **[z7y-restore.cmd](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/download/v1.1.0/z7y-restore.cmd)** 下载到一个空文件夹。双击它，等待“恢复完成”。约 3.32 GB。网络中断可在同一文件夹重试，已核实的分卷会跳过。
3. 双击 `z7y-recovered\z7y\z7y.cmd`。首次使用点「准备并启动」，按提示等待；若环境已就绪，直接点「开始游戏」。解压后的 `开始使用.html` 可离线阅读。
4. 首次游玩先创建本机角色并正常退出。打开「GM 工作台」看图找精灵或装备，先加入草稿，再点「备份并保存」。游戏运行时只读。找回以前的本机进度，请用启动器里的「备份与恢复」。

**不要只下载 Source code 或 z7y-Windows-x64.zip。** 源码不含二进制运行时和原客户端；小 ZIP 只是主程序。恢复脚本会自动补齐 42 个客户端分卷和 8 个运行环境分卷，并校验 SHA-256。[附件校验清单](SHA256SUMS.txt)

## 运行条件与存档

- 需要 Windows x64、已启用的 WSL 2，以及已初始化且名为 `Ubuntu` 的 x86-64 发行版（含 Python 3.10+ 及常用 Linux 工具）。建议为游戏文件和首装预留至少 12 GB，Ubuntu 可用空间不少于 7 GB。
- 启动器优先使用已安装的 Windows Python 3.11–3.13（含 Tk），也带有备用解释器。若系统不允许备用解释器调用 WSL，请使用已安装的 Python。启动器窗口打不开时可试 `备用入口.cmd`。
- **程序备份不等于进度备份。** 发行包和 Git 都不含私人存档、玩家账号、口令、日志或个人备份。请保留原 Windows 用户下的本机加密备份和原 Ubuntu。换电脑不会自动迁移角色，不要为排错重置有进度的 Ubuntu。

## 这一版能玩什么

已实测进图、捕捉、换宠、倒下接力、培养、仓库存取和基地布置。机械室潜水装和喷水套装均已在原游戏领取。模拟室三处投影、[钢牙鲨](app/verification/audit/field-22.json)与[里奥斯](app/verification/audit/field-17.json)都已实测胜利、结算和回图；在「功能检查 → 实测首领」可看图找入口。GM 内有 1,248 种精灵的原图，另有装扮、家具、活动预览以及任务、首领、战斗和备份管理。

**并非旧服的完整复刻。** 旧服竞技匹配、全部旧剧情和历史限时活动、专属首胜奖励及部分技能效果未恢复。目录里有图片或资源不代表对应活动能参加。恢复后双击「功能检查.html」，可按玩法、证据等级和图片筛选 389 条内容。详见[版本总结与实测边界](z7y版本总结.md)、[任务检查](app/verification/audit/story-check.csv)、[地图联机检查](app/verification/audit/world-routes.csv)及[小游戏清单](app/verification/audit/z7y-minigames.csv)。

## 来源与目录

使用者提供的原客户端 `NieoWin2.1.0_R1795949114` 保持原文件；离线服务端基于 [ReSeer 源码快照](https://github.com/hex3f/Reseer/tree/29bf4ac9db970cec3e98cd1a64f233600c1ad162/luvit_version) 做本地适配。仅作个人本地怀旧与私有备份，不公开分发。

- `app/backend`：本地游戏逻辑；`app/gm`：图文工作台与图片清单；`app/native-check`：本机游戏窗口和存档工具。
- `app/friends`：房间页、配对和可选房间服务。独立房间服附件只含两个 Python 文件、启动命令和说明，不含客户端和存档。
- `app/packaging`：启动器、恢复与构建脚本；`manifests`：客户端和运行时的分卷清单。
- `app/verification/audit`：可复查的[整包记录](app/verification/audit/release-check.txt)、[后端回归](app/verification/audit/archive-regression.txt)、[图片覆盖率](app/verification/audit/preview-report.json)及内容表。
- [发行包自动复查](tools/release-qa/README.md)：本版 13 组批测全部通过，包括模拟延迟、聊天和选招响应丢失后的重试。[结构化结果](app/verification/audit/release-suite.json)
