# TFT Replay Review

[English](README.md) · **日本語**

終了したTFTの録画を振り返り、判断時点で選べた手を比較するためのSkillとPythonツールです。セット19の盤面リンクに対応しています。

**開発用・Riotへの製品登録は未確認です。** 本プロジェクトはRiot Gamesの公認を受けておらず、同社や関係者の見解を代表しません。Riot Gamesと関連する名称・資産の権利は各権利者に帰属します。

## できること

- 動画の概要、ステージ・レベル・所持金の切り抜き、指定秒のフレームをローカルに保存
- 手入力またはSkillで確認した盤面から、PredicTFTの比較用リンクを生成
- 実測した決着を集計。基準盤面で実戦の勝敗を再現できない場合は判断を保留

Pythonは盤面の自動認識や対戦サイトの操作を行いません。動画や結果をネットワークへ送信しません。共有リンクには盤面データが含まれます。録画の画像には個人情報が映ることがあるため、出力は非公開の場所に保存してください。

## 使い方

Python 3.10以上でリポジトリのルートから実行します。盤面比較だけなら追加依存は不要です。AIエージェントで使う場合は [SKILL.md](SKILL.md) を読み込ませてください。

### 1. 動画から判断前後を切り出す

```sh
python -m pip install ".[video]"
python -m tft_replay_review frames replay.mp4 output
python -m tft_replay_review frames replay.mp4 output 285 286.5
```

最初の抽出で preview.jpg と、長さ18秒以上なら hud.jpg を出力します。HUDは16:9の標準配置を想定し、15秒から25秒ごとに縦に読み、次の列へ移ります。録画ごとに別の出力先を使ってください。

### 2. 比較する盤面を決める

[架空の入力例](examples/boards.json) を編集します。両軍とも自分の視点で、11は最前列左、47は最後列右。駒は「マス 英語ID 星数 装備ID最大3個」。敵の左右はコードで変換します。特殊な駒は共有リンクのIDを確認してください。

- stage は整数、round はラウンド。actual は実戦の勝ち W、負け L、不明 ?。
- mine と enemy は両軍の駒。aug と enemyAug は各軍のオーグメントID。
- variants の先頭は元配置。replace は元のマスをキーとし、入れ替えを同時適用します。削除は空文字、追加は add に指定します。

```sh
python -m tft_replay_review plan examples/boards.json -o plan.json
```

plan.json の各URLを開いて [World Model](https://predictft.com/world-model/) で確認します。非公式の共有形式のため、サイトの変更で動作しなくなる場合があります。[盤面の検証手順](references/predictft.md) と [判断の振り返り方](references/analysis.md) を参照してください。

### 3. 結果を比較する

以下の勝敗は使い方を示す架空の入力です。盤面ごとに順番に W または L と決着秒を渡します。未検証はハイフンです。JSON の runs には勝敗（win / loss）と決着秒が入ります。

```sh
python -m tft_replay_review compare examples/boards.json "L18 L21 W20" "W19 L20 W23" "-" -o review.md
python -m tft_replay_review compare examples/boards.json "L18 L21 W20" "W19 L20 W23" "-" --json -o results.json
python -m unittest discover -s tests
```

この例は元配置が1勝2敗、後列交換が2勝1敗、控え追加は未検証です。個別戦闘の結果だけでは他の対戦候補への効果や平均順位の改善は推定できません。

## MetaTFT の装備候補を調べる（任意）

```sh
python -m pip install ".[metatft]"
python -m playwright install chromium
python -m tft_replay_review.metatft sync Jax Qiyana --patch 19.2b
python -m tft_replay_review.metatft show 19.2b Jax --kind artifact
python -m tft_replay_review.metatft show 19.2b Jax --kind radiant
```

指定した駒の [MetaTFT](https://www.metatft.com/units) 公開ビルド表を表示順に読み、作業ディレクトリの `metatft.sqlite` に保存します。`--patch` は表示中のパッチを照合します。過去のパッチは保存済みの場合のみ参照できます。同じ駒・パッチ・集計条件の再取得で候補を入れ替えます。

`items.kind` は通常装備（`normal`）、アーティファクト（`artifact`）、レディアント（`radiant`）の3種類です。`normal` は3枠とも通常のビルド、他の2種類は該当装備を含むビルドを返します。混在するビルドは両方の枠に数えます。各種類の上限は既定で4件です（`sync --limit` で変更可能）。`show` はオフラインで使えます。

## 利用範囲

- 試合後の学習専用です。対戦中の判断支援、相手のリアルタイム追跡、ゲームの自動操作は対象外です。
- [RiotのTFTポリシー](https://developer.riotgames.com/docs/tft) と [一般ポリシー](https://developer.riotgames.com/policies/general) を確認してください。プレイヤー向け製品にはAPI利用の有無を問わず登録が求められます。提供前に登録・審査・指定の権利表示を確認してください。
- [TFT Academy](https://tftacademy.com/policies/terms-of-use) と [MetaTFT](https://www.metatft.com/tos) は任意の参照先です。サイトのデータ、画像、SQLiteや外部Skillは同梱しません。
