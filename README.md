# taiko-rf-switch-patches

Nintendo Switch 版『太鼓の達人 ドンダフルフェスティバル』**v6.2.0-JP**（Title ID: `0100BCA0135A0000` / Build ID: `8FB1F9DFF2F56B29DFC870D432899168`）向けの ExeFS パッチ（`.pchtxt` / `.ips`）およびビルドスクリプトです。

## 同梱パッチ一覧

| ID | 状態 | 内容 |
|---|---|---|
| `MusicPass` | 有効 (`@enabled`) | ミュージックパス曲アンロック検証のスキップ |
| `#1` | 有効 (`@enabled`) | オフライン専用 大音符判定緩和（片面入力を大ドン・大カッツ扱い） |
| `#2` | 有効 (`@enabled`) | 起動画面スキップ（ロゴ・注意文・BootMoviePlayer・フリフリ説明画面） |
| `#3` | 有効 (`@enabled`) | リザルト報酬ダイアログスキップ（クラウン・コイン／経験値・ごほうび ※報酬付与・セーブ処理は維持） |
| `#4a` | 有効 (`@enabled`) | タイトル／メインメニューから通常選曲画面へ直行 |
| `#4b` | 無効 (`@disabled`) | タイトル／メインメニューから太鼓塾へ直行（`#4a` と排他利用） |
| `#5` | 有効 (`@enabled`) | 高速ロード＆遷移短縮（重複フルGC削減・プレビュー/サブスク待機スキップ・曲開始前/遷移の待機短縮 ※曲終了後のクリア・フルコンボ演出は維持） |
| `#6` | 有効 (`@enabled`) | 2人プレイ時の太鼓SEハードパン修正（1P=-30 / 2P=+30 を中央定位 `0.0` に修正） |
| `#7` | 有効 (`@enabled`) | セーブデータの所持曲フィルタ解除（「すべての曲」や通常ジャンルに全曲表示） |

## 導入方法

### 1. Atmosphere を使う場合（`.ips` 適用済み）
リポジトリ内の `atmosphere` フォルダをそのまま Switch SD カードのルートにコピーします：
```text
sd:/atmosphere/exefs_patches/Taiko no Tatsujin Rhythm Festival/8FB1F9DFF2F56B29DFC870D43289916800000000000000000000000000000000.ips
```

### 2. IPSwitch を使う場合（個別 ON/OFF を切り替えたい場合）
`switch` フォルダを SD カードにコピーし、IPSwitch 上で `v6.2.0-JP-shimix.pchtxt` から任意のセクションの `@enabled` / `@disabled` を切り替えて `.ips` を生成します。
※ `#4a` と `#4b` は同じ箇所をフックするため、**どちらか一方のみ**を有効にしてください。

## パッチの再ビルド方法

Python 3（標準ライブラリのみ、外部パッケージ不要）で `.pchtxt` と `.ips` を再生成できます：
```bash
python scripts/build_patches.py
```
任意の出力先を指定する場合：
```bash
python scripts/build_patches.py --out-dir /path/to/output
```

## 注意事項・免責

- 対象バージョンは **v6.2.0-JP**（NSO Build ID `8FB1F9DFF2F56B29DFC870D432899168`）専用です。他バージョンや他リージョン版では動作しません。
- 収録パッチは ARM64 逆アセンブルによる検証を行って生成していますが、Switch 実機での網羅的な動作検証は行っていません。必ずオフライン環境でご自身の責任にてご利用ください。
