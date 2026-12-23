<div align="center">

[English](./README.md) · **简体中文** · [Русский](./README.ru.md) · [日本語](./README.ja.md)

<img src="./guide/z7y-launcher.png" alt="z7y 启动器：开始游戏、好友联机、GM 工作台、备份与恢复、游玩指南" width="840" />

# 赛尔号 1 · 尼尔号 z7y 版本

**Windows x64 本地怀旧客户端、离线服务端、双人好友房间与图文 GM 工作台**

[![版本](https://img.shields.io/badge/版本-v1.1.0-2563eb)](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0)
[![运行环境](https://img.shields.io/badge/平台-Windows%20x64%20%2B%20WSL%202-0ea5e9)](#运行条件与存档)
[![精灵图鉴](https://img.shields.io/badge/GM%20图鉴-1%2C248%20种精灵原图-10b981)](#这一版能玩什么)
[![自动复查](https://img.shields.io/badge/发行复查-13%2F13%20通过-22c55e)](./app/verification/audit/release-suite.json)

[从发行版恢复](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) · [界面预览](#界面预览) · [快速开始](#快速开始) · [好友联机](#先和朋友碰面) · [版本总结](./z7y版本总结.md) · [内容目录](./app/verification/audit/content-catalog.csv)

</div>

---

## 简介

**赛尔号 1 · 尼尔号 z7y 版本** 基于原客户端 `NieoWin2.1.0_R1795949114` 与本地适配的离线服务端（源自 [ReSeer 源码快照](https://github.com/hex3f/Reseer/tree/29bf4ac9db970cec3e98cd1a64f233600c1ad162/luvit_version)）整合构建，仅作个人本地怀旧与备份，不公开分发。登录服务、游戏服务和资源服务会随启动器一起启停，无需单独启服。

- **一体化启动器（`z7y.cmd`）** — 集成「开始游戏」「好友联机」「GM 工作台」「备份与恢复」「游玩指南」。若启动器就绪后放置一会儿再次启动偏慢，可使用 [Windows 快速入口](./tools/windows-launch/README.md)（仅在就绪时限时保温 Ubuntu，不改 v1.1.0 包内文件，首次唤醒仍需等待）。
- **双人好友房间（`F6`）** — 支持房间码（PeerJS + WebRTC）、互发邀请、自定义 TURN 中继或[自建 HTTPS 房间服](./app/friends/房间服说明.txt)；进同一张公共地图即可互相看到、移动、发中文消息并邀请首发精灵 1 对 1 切磋（不写档、不发奖励）。
- **图文 GM 工作台** — 内置 **1,248 种精灵原图**，支持装扮、家具、活动预览及任务、首领、战斗与备份管理；先加入草稿再「备份并保存」（游戏运行时只读）。
- **全流程自动验收** — 本版 13 组发行包自动批测全部通过（含模拟延迟与丢包重试），结果留存 [`release-suite.json`](./app/verification/audit/release-suite.json)；恢复后双击 `功能检查.html` 可按玩法与证据等级筛选 389 条内容。

> [!IMPORTANT]
> **并非旧服的完整复刻，且程序备份不等于进度备份。** 旧服竞技匹配、全部旧剧情与历史限时活动、专属首胜奖励及部分技能效果未恢复。发行包和 Git 均**不含**私人存档、玩家账号、口令、日志或个人备份；请妥善保留原 Windows 用户下的本机加密备份与原 Ubuntu，切勿为排错重置有进度的 Ubuntu。

## 界面预览

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./guide/gm-picture-dex.png" alt="图文 GM 工作台：1248 种精灵原图与发放" width="100%" /><br />
      <sub>图文 GM 工作台：1,248 种精灵原图、装扮、仓库与备份管理</sub>
    </td>
    <td align="center" width="50%">
      <img src="./guide/room-lobby.png" alt="好友联机房间大厅" width="100%" /><br />
      <sub>好友联机房间（F6）：房间码、互发邀请与自建房间服</sub>
    </td>
  </tr>
</table>

## 快速开始

### 已有完整文件夹或本地完整 ZIP

将 ZIP **全部解压**，双击 **`z7y.cmd`**，点击「开始游戏」。无需单独启动服务器，也不要直接运行原版程序。

### 从 GitHub 找回整套 v1.1.0 程序

1. 在 Windows x64 上安装并登录 GitHub CLI（`gh auth login`），使用能访问本仓库的账号。
2. 从 [v1.1.0 发行页](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) 下载 **[`z7y-restore.cmd`](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/download/v1.1.0/z7y-restore.cmd)** 到一个空文件夹，双击等待“恢复完成”（约 3.32 GB；网络中断可在同目录重试，已核实分卷自动跳过）。
3. 双击 `z7y-recovered\z7y\z7y.cmd`。首次使用点「准备并启动」，环境就绪后直接点「开始游戏」。解压后的 `开始使用.html` 可离线阅读。
4. 首次游玩先创建本机角色并正常退出，再打开「GM 工作台」调整并点「备份并保存」。找回旧进度请使用启动器里的「备份与恢复」。

> [!NOTE]
> **不要只下载 Source code 或 `z7y-Windows-x64.zip`。** 源码不含二进制运行时与原客户端，小 ZIP 仅含主程序。恢复脚本会自动补齐 42 个客户端分卷与 8 个运行环境分卷，并按 [`SHA256SUMS.txt`](./SHA256SUMS.txt) 校验 SHA-256。

## 先和朋友碰面

1. 双方各自运行 1.1.0 完整包，点击「好友联机」，进入飞船（地图 1）。
2. 切回自动打开的房间页（或游戏内按 **`F6`**）。房主创建房间并私发房间码，朋友粘贴加入，不要关闭最初连接的标签页。
3. 进入同一张公共地图即可互见、移动、发中文消息和发起首发精灵 1v1 切磋。好友不需要你的 GitHub 登录信息或存档。
4. [房间码](./app/verification/audit/native-short.json)、[互发邀请](./app/verification/audit/native-manual.json)与[自建服](./app/verification/audit/native-server.json)均通过同机双原版客户端测试（非两地公网实测）。

## 运行条件与存档

- 需要 **Windows x64**、已启用的 **WSL 2** 以及名为 **`Ubuntu`** 的已初始化 x86-64 发行版（含 Python 3.10+ 及常用 Linux 工具）；建议 Windows 预留 ≥ 12 GB、Ubuntu 可用空间 ≥ 7 GB。
- 启动器优先使用已安装的 Windows Python 3.11–3.13（含 Tk），并附备用解释器；若窗口打不开可试 `备用入口.cmd`。
- 换电脑不会自动迁移角色，请务必独立备份本机加密存档。

## 这一版能玩什么

已实测进图、捕捉、换宠、倒下接力、培养、仓库存取、基地布置，机械室潜水装和喷水套装均已在原游戏领取；模拟室三处投影、[钢牙鲨](./app/verification/audit/field-22.json)与[里奥斯](./app/verification/audit/field-17.json)均实测胜利、结算和回图（在 `功能检查.html` →「实测首领」可看图找入口）。详见[版本总结与实测边界](./z7y版本总结.md)、[任务检查](./app/verification/audit/story-check.csv)、[地图联机检查](./app/verification/audit/world-routes.csv)及[小游戏清单](./app/verification/audit/z7y-minigames.csv)。

## 目录结构

| 目录 / 文件 | 说明 |
| --- | --- |
| `app/backend` | 本地离线游戏服务端逻辑 |
| `app/gm` | 图文 GM 工作台与图片清单 |
| `app/native-check` | 本机游戏窗口与存档工具 |
| `app/friends` | 房间页、配对与可选独立 Python 房间服务 |
| `app/packaging` · `manifests` | 启动器、恢复与构建脚本及分卷清单 |
| `app/verification/audit` | [整包记录](./app/verification/audit/release-check.txt)、[后端回归](./app/verification/audit/archive-regression.txt)、[图片覆盖率](./app/verification/audit/preview-report.json)、[批测结果](./app/verification/audit/release-suite.json) |
| `tools/release-qa` · `tools/windows-launch` | [发行包自动复查](./tools/release-qa/README.md) 与 [Windows 快速入口](./tools/windows-launch/README.md) |
