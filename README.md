# 赛尔号 1 · 尼尔号 z7y 版本

**Windows x64 · 本机单人版 · v1.0.0**　|　[从私有发行版恢复](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.0.0)　·　[版本总结](z7y版本总结.md)　·　[内容目录](app/verification/audit/content-catalog.csv)

已经有完整文件夹或本地完整 ZIP？把 ZIP **全部解压**，双击 `z7y.cmd`，点「开始游戏」。登录服务、游戏服务和资源服务会随客户端一起启停。无需单独启动服务器，也不要直接运行原版程序。

![z7y 启动器：开始游戏、GM 工作台、备份与恢复、游玩指南](guide/z7y-launcher.png)

## 从 GitHub 找回整套程序

1. 在 Windows x64 上安装并登录 GitHub CLI（`gh auth login`），使用能看到本私有仓库的账号。
2. 从 [v1.0.0 发行页](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.0.0) 把 **[z7y-restore.cmd](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/download/v1.0.0/z7y-restore.cmd)** 下载到一个空文件夹。双击它，等待“恢复完成”。约 3.32 GB。网络中断可在同一文件夹重试，已核实的分卷会跳过。
3. 双击 `z7y-recovered\z7y\z7y.cmd`。首次使用点「准备并启动」，按提示等待；若环境已就绪，直接点「开始游戏」。解压后的 `开始使用.html` 可离线阅读。
4. 首次游玩先创建本机角色并正常退出。打开「GM 工作台」看图找精灵或装备，先加入草稿，再点「备份并保存」。游戏运行时只读。找回以前的本机进度，请用启动器里的「备份与恢复」。

**不要只下载 Source code 或 z7y-Windows-x64.zip。** 源码不含二进制运行时和原客户端；小 ZIP 只是主程序。恢复脚本会自动补齐 42 个客户端分卷和 8 个运行环境分卷，并校验 SHA-256。[附件校验清单](SHA256SUMS.txt)

## 运行条件与存档

- 需要 Windows x64、已启用的 WSL 2，以及已初始化且名为 `Ubuntu` 的 x86-64 发行版（含 Python 3.10+ 及常用 Linux 工具）。建议为游戏文件和首装预留至少 12 GB，Ubuntu 可用空间不少于 7 GB。
- 启动器优先使用已安装的 Windows Python 3.11–3.13（含 Tk），也带有备用解释器。若系统不允许备用解释器调用 WSL，请使用已安装的 Python。启动器窗口打不开时可试 `备用入口.cmd`。
- **程序备份不等于进度备份。** 发行包和 Git 都不含私人存档、玩家账号、口令、日志或个人备份。请保留原 Windows 用户下的本机加密备份和原 Ubuntu。换电脑不会自动迁移角色，不要为排错重置有进度的 Ubuntu。

## 这一版能玩什么

已实测进图、捕捉、换宠、倒下接力、培养、仓库存取和基地布置。机械室潜水装和喷水套装均已在原游戏领取。模拟室三处投影可打本地普通战斗。GM 内有 1,248 种精灵的原图，另有装扮、家具、活动预览以及任务、首领、战斗和备份管理。

**并非旧服的完整复刻。** 真人联机、全部旧剧情和历史限时活动、专属首胜奖励及部分技能效果未恢复。目录里有原版图片或资源，不代表对应活动能参加。详见[版本总结与实测边界](z7y版本总结.md)。

## 来源与目录

使用者提供的原客户端 `NieoWin2.1.0_R1795949114` 保持原文件；离线服务端基于 [ReSeer 源码快照](https://github.com/hex3f/Reseer/tree/29bf4ac9db970cec3e98cd1a64f233600c1ad162/luvit_version) 做本地适配。仅作个人本地怀旧与私有备份，不公开分发。

- `app/backend`：本地游戏逻辑；`app/gm`：图文工作台与图片清单；`app/native-check`：本机游戏窗口和存档工具。
- `app/packaging`：启动器、恢复与构建脚本；`manifests`：客户端和运行时的分卷清单。
- `app/verification/audit`：可复查的[整包记录](app/verification/audit/release-check.txt)、[后端回归](app/verification/audit/archive-regression.txt)、[图片覆盖率](app/verification/audit/preview-report.json)及内容表。
