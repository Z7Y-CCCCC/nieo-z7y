<div align="center">

**English** · [简体中文](./README.zh-CN.md) · [Русский](./README.ru.md) · [日本語](./README.ja.md)

<img src="./guide/z7y-launcher.png" alt="Nieo z7y Launcher" width="840" />

# Nieo z7y (Seer 1 Nostalgia Edition)

**Windows x64 local nostalgia client, offline server, 2-player friend rooms & illustrated GM workbench**

[![Version](https://img.shields.io/badge/Version-v1.1.0-2563eb)](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64%20%2B%20WSL%202-0ea5e9)](#requirements--saves)
[![Sprites](https://img.shields.io/badge/GM%20Dex-1%2C248%20Sprites-10b981)](#playable-scope)
[![QA Suite](https://img.shields.io/badge/Release%20QA-13%2F13%20Passed-22c55e)](./app/verification/audit/release-suite.json)

[Restore v1.1.0](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) · [Screenshots](#screenshots) · [Quick start](#quick-start) · [2-player rooms](#play-with-a-friend) · [Playable scope](#playable-scope) · [Version summary](./z7y版本总结.md)

</div>

---

## Introduction

**Nieo z7y** packages the original `NieoWin2.1.0_R1795949114` desktop client together with a locally adapted offline server (based on the [ReSeer](https://github.com/hex3f/Reseer/tree/29bf4ac9db970cec3e98cd1a64f233600c1ad162/luvit_version) snapshot), a unified Windows launcher (`z7y.cmd`), two-player friend rooms, and an illustrated GM workbench. Login, game, and asset services start and stop automatically alongside the client.

- **Unified launcher (`z7y.cmd`)** — One-click *Start Game*, *Friend Room*, *GM Workbench*, *Backup & Restore*, and *Play Guide*. If the launcher sits idle and feels slow on re-entry, use the optional [Windows quick-launch keep-warm helper](./tools/windows-launch/README.md) (keeps ready Ubuntu warm briefly without modifying v1.1.0 package files).
- **2-player friend rooms (`F6`)** — Connect via PeerJS short room code, manual invitation exchange, custom TURN relay, or a [self-hosted HTTPS room server](./app/friends/房间服说明.txt). See each other on public maps, walk around, chat in Chinese, and challenge each other to 1v1 lead-sprite spars (non-persistent, no rewards written to saves).
- **Illustrated GM workbench** — Browse **1,248 original sprite artworks**, outfits, base furniture, events, bosses, quests, battle settings, and save backups. Queue edits into a draft and click *Backup & Save* (read-only while the game is running).
- **Verified audit trail** — Includes 13/13 automated release QA batches ([`release-suite.json`](./app/verification/audit/release-suite.json)), [content catalog](./app/verification/audit/content-catalog.csv), and interactive offline checker (`功能检查.html`) covering 389 indexed entries.

> [!IMPORTANT]
> **Personal nostalgia backup—not a complete replica of the legacy live servers.** Legacy ranked matchmaking, full historical story arcs, limited-time events, exclusive first-clear rewards, and certain skill effects are not restored. **Program backups do not contain personal saves**—neither Git nor release packages hold user accounts, passwords, or saves. Keep your local encrypted Windows backup and original Ubuntu instance.

## Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./guide/gm-picture-dex.png" alt="Illustrated GM Sprite Dex" width="100%" /><br />
      <sub>GM Workbench: 1,248 illustrated sprites, outfits & warehouse tools</sub>
    </td>
    <td align="center" width="50%">
      <img src="./guide/room-lobby.png" alt="Two-player friend room lobby" width="100%" /><br />
      <sub>Friend Room (F6): Room code, manual invite, or self-hosted HTTPS server</sub>
    </td>
  </tr>
</table>

## Quick start

### Already have the full local ZIP?

Extract **all** files from the ZIP archive, double-click **`z7y.cmd`**, and click **Start Game**. Do not start servers manually or run the raw client executable directly.

### Restore the complete v1.1.0 package from GitHub

1. Install and sign in to GitHub CLI (`gh auth login`) on Windows x64 using an account with access to this repository.
2. Download **[`z7y-restore.cmd`](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/download/v1.1.0/z7y-restore.cmd)** from the [v1.1.0 release page](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) into an empty folder and double-click it (~3.32 GB total; interrupted downloads can safely resume and skip verified volumes).
3. Double-click `z7y-recovered\z7y\z7y.cmd`. On first launch click **Prepare & Start**; once ready, click **Start Game**. You can also open `开始使用.html` offline.
4. Create a local character and exit cleanly once before using **GM Workbench** (*add to draft → Backup & Save*). Use **Backup & Restore** in the launcher to restore prior local progress.

> [!NOTE]
> **Do not download only Source code or `z7y-Windows-x64.zip`.** Source archives exclude the binary runtime and original client. `z7y-restore.cmd` automatically assembles all 42 client volumes + 8 runtime volumes and verifies every SHA-256 hash against [`SHA256SUMS.txt`](./SHA256SUMS.txt).

## Play with a friend

1. Both players run the full v1.1.0 package, click **Friend Room**, and enter the spaceship (Map 1).
2. Switch back to the room page (or press **`F6`** in-game). The host creates a room and sends the room code privately; the friend pastes it to join (keep the initial browser tab open).
3. Enter the same public map to see each other move, send Chinese chat messages, and start 1v1 lead-sprite spars. Friends never need your GitHub credentials or save files.
4. Verified locally with dual native clients across [short code](./app/verification/audit/native-short.json), [manual invite](./app/verification/audit/native-manual.json), and [self-hosted server](./app/verification/audit/native-server.json).

## Requirements & saves

- **OS & WSL**: Windows x64 with **WSL 2** enabled and an initialized x86-64 **`Ubuntu`** distro (Python 3.10+ and standard Linux utilities). Reserve at least **12 GB** on Windows and **7 GB** free inside Ubuntu.
- **Python**: Launcher prefers installed Windows Python 3.11–3.13 (with Tk) and includes a fallback interpreter. If the launcher window fails to open, try `备用入口.cmd`.
- **Save safety**: Moving PCs does not migrate saves automatically; never reset an Ubuntu distro containing progress during troubleshooting.

## Playable scope

Verified end-to-end: map travel, sprite capture, team swaps, faint relay, training, storage, base decoration, diving/water suits in the Mechanical Room, all 3 Simulator projections, plus [Steel-Tooth Shark](./app/verification/audit/field-22.json) and [Lios](./app/verification/audit/field-17.json) boss victories. See [`z7y版本总结.md`](./z7y版本总结.md), [`story-check.csv`](./app/verification/audit/story-check.csv), [`world-routes.csv`](./app/verification/audit/world-routes.csv), and [`z7y-minigames.csv`](./app/verification/audit/z7y-minigames.csv).

## Repository structure

| Path | Description |
| --- | --- |
| `app/backend` | Local offline game server logic |
| `app/gm` | Illustrated GM workbench & sprite/item catalogs |
| `app/native-check` | Native client window automation & save tools |
| `app/friends` | Friend room web UI, WebRTC/PeerJS pairing & optional Python room server |
| `app/packaging` · `manifests` | Launcher, SHA-256 restore script & split volume manifests |
| `app/verification/audit` | [Release check](./app/verification/audit/release-check.txt), [archive regression](./app/verification/audit/archive-regression.txt), [preview coverage](./app/verification/audit/preview-report.json), [QA suite](./app/verification/audit/release-suite.json) |
| `tools/release-qa` · `tools/windows-launch` | [Release QA runner](./tools/release-qa/README.md) & [Windows quick-launch helper](./tools/windows-launch/README.md) |
