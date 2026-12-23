<div align="center">

[English](./README.md) · [简体中文](./README.zh-CN.md) · [Русский](./README.ru.md) · **日本語**

<img src="./guide/z7y-launcher.png" alt="Nieo z7y Launcher" width="840" />

# 賽爾号 1 · Nieo z7y エディション

**Windows x64 ローカル懐古クライアント・オフラインサーバー・2 人ルーム＆図鑑 GM ツール**

[![Version](https://img.shields.io/badge/Version-v1.1.0-2563eb)](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64%20%2B%20WSL%202-0ea5e9)](#動作環境とセーブデータ)
[![Sprites](https://img.shields.io/badge/GM%20図鑑-1%2C248%20種-10b981)](#プレイ可能範囲)
[![QA](https://img.shields.io/badge/QA%20テスト-13%2F13%20合格-22c55e)](./app/verification/audit/release-suite.json)

[v1.1.0 復元](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) · [画面プレビュー](#画面プレビュー) · [クイックスタート](#クイックスタート) · [フレンド対戦](#フレンドと遊ぶ) · [詳細サマリー](./z7y版本总结.md)

</div>

---

## 概要

**Nieo z7y** はオリジナルクライアント `NieoWin2.1.0_R1795949114` とローカル向けオフラインサーバー（[ReSeer](https://github.com/hex3f/Reseer/tree/29bf4ac9db970cec3e98cd1a64f233600c1ad162/luvit_version) ベース）を統合した個人バックアップ・ローカル懐古環境です。ログイン・ゲーム・リソースの各サービスはランチャー `z7y.cmd` と連動して自動起動・終了します。

- **統合ランチャー（`z7y.cmd`）** — ゲーム開始、フレンド通信、GM ワークベンチ、バックアップ＆復元、プレイガイドをワンクリック操作。待機後の再起動を高速化する [Windows クイック起動ヘルパー](./tools/windows-launch/README.md) も同梱。
- **2 人フレンドルーム（`F6`）** — PeerJS ルームコード・手動招待・カスタム TURN・[自前 HTTPS ルームサーバー](./app/friends/房间服说明.txt) に対応。同一公開マップ上で移動・中国語チャット・先頭精霊 1v1 スパーリングが可能（セーブ書き込みなし）。
- **図鑑付き GM ワークベンチ** — **1,248 種の精霊原画**、衣装、家具、ボス、任務、バックアップ管理を収録（下書き追加 → バックアップ保存、ゲーム起動中は読み取り専用）。
- **自動 QA 検証済み** — 13 セットのリリース自動テストに全合格（[`release-suite.json`](./app/verification/audit/release-suite.json)）。`功能检查.html` で 389 件の収録項目をオフライン検索できます。

> [!IMPORTANT]
> **旧公式サーバーの完全再現ではなく、プログラムバックアップに個人セーブデータは含まれません。** ランク対戦・全旧ストーリー・期間限定イベント等は未復元です。Git やリリースパッケージにはアカウントやセーブを含めないため、ローカルの暗号化バックアップと既存 Ubuntu を必ず保持してください。

## 画面プレビュー

<table>
  <tr>
    <td align="center" width="50%">
      <img src="./guide/gm-picture-dex.png" alt="GM 図鑑ワークベンチ" width="100%" /><br />
      <sub>GM ワークベンチ：1,248 種の精霊図鑑と配布・倉庫管理</sub>
    </td>
    <td align="center" width="50%">
      <img src="./guide/room-lobby.png" alt="フレンドルーム" width="100%" /><br />
      <sub>フレンドルーム（F6）：ルームコード・手動招待・自前サーバー</sub>
    </td>
  </tr>
</table>

## クイックスタート

### すでに完全 ZIP をお持ちの場合

ZIP を**すべて解凍**し、`z7y.cmd` をダブルクリックして「开始游戏」を押すだけで起動します。

### GitHub から v1.1.0 一式を復元する

1. Windows x64 で GitHub CLI を導入・ログイン（`gh auth login`）。
2. [v1.1.0 リリースページ](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/tag/v1.1.0) から **[`z7y-restore.cmd`](https://github.com/Z7Y-CCCCC/nieo-z7y/releases/download/v1.1.0/z7y-restore.cmd)** を空フォルダへ保存して実行（約 3.32 GB、中断時は同フォルダで再開可能、[`SHA256SUMS.txt`](./SHA256SUMS.txt) で自動検証）。
3. `z7y-recovered\z7y\z7y.cmd` を実行し、初回は「准备并启动」、準備完了後は「开始游戏」をクリック。
4. 初回はキャラクターを作成して正常終了した後、GM ワークベンチを利用してください。

## フレンドと遊ぶ

双方で v1.1.0 完全版を起動し「好友联机」から宇宙船（マップ 1）へ入場、`F6` でルーム画面を開いてホストのルームコードを共有します（初期タブは閉じないこと）。同機デュアルクライアントにて[ルームコード](./app/verification/audit/native-short.json)・[手動招待](./app/verification/audit/native-manual.json)・[自前サーバー](./app/verification/audit/native-server.json)を検証済みです。

## 動作環境とセーブデータ

- **Windows x64** ＋ **WSL 2** ＋ 初期化済み x86-64 **`Ubuntu`**（Python 3.10+）。Windows 側 12 GB 以上、Ubuntu 側 7 GB 以上の空き容量を推奨。
- ランチャーは Windows 版 Python 3.11–3.13（Tk 付き）を優先利用します。起動しない場合は `备用入口.cmd` を試してください。

## プレイ可能範囲

マップ移動・捕獲・育成・倉庫・基地配置・潜水／放水スーツ・模擬室 3 投影・[鋼牙シャーク](./app/verification/audit/field-22.json)・[リオス](./app/verification/audit/field-17.json) の討伐決済まで実測済み。詳細は [`z7y版本总结.md`](./z7y版本总结.md) および [`content-catalog.csv`](./app/verification/audit/content-catalog.csv) を参照してください。
