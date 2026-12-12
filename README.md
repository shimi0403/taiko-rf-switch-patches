# taiko-rf-switch-patches

Nintendo Switch 版『太鼓の達人 ドンダフルフェスティバル』向けの ExeFS パッチ（`.pchtxt` / `.ips`）およびビルドスクリプトです。

## 対応バージョン

| バリアント | バージョン | Title ID | NSO Build ID |
|---|---|---|---|
| JP | v6.2.0 | `0100BCA0135A0000` | `8FB1F9DFF2F56B29DFC870D432899168` |
| JP | v7.0.0 | `0100BCA0135A0000` | `D907A35C2F7F0ED627C1A930CBE0803E` |
| US | v7.0.0 | `01006B0016AD6000` | `3529F63D750C6ABD6363F2DB5A43AC36` |
| ASIA | v6.2.0 | `01002460135A4000` | `A32D8BD5E6D5DE22BE624934850DF843` |

JP v6.2.0 を基準に、各バイナリを正規化命令列パターン照合（`scripts/find_port.py`）で移植し、延長マッチ採点・呼び出し元 BL デコード・クラスタ間隔・逆アセンブル確認で検証しています。ASIA 版は JP 版より遅れて v6.2.0 のため、JP/US の v7.0.0 とは別バリアントとして同梱しています。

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
リポジトリ内の `atmosphere` フォルダをそのまま Switch SD カードのルートにコピーします。各バリアントの `.ips` は Build ID 単位で同梱されており、Atmosphere が自動で対応するものを選んで適用します。例（JP v6.2.0）：
```text
sd:/atmosphere/exefs_patches/Taiko no Tatsujin Rhythm Festival/8FB1F9DFF2F56B29DFC870D43289916800000000000000000000000000000000.ips
```

### 2. IPSwitch を使う場合（個別 ON/OFF を切り替えたい場合）
`switch` フォルダを SD カードにコピーし、IPSwitch 上でお使いのバージョンに合う `v<バージョン>-<地域>-shimix.pchtxt`（例: `v7.0.0-JP-shimix.pchtxt` / `v7.0.0-US-shimix.pchtxt` / `v6.2.0-ASIA-shimix.pchtxt`）から任意のセクションの `@enabled` / `@disabled` を切り替えて `.ips` を生成します。
※ `#4a` と `#4b` は同じ箇所をフックするため、**どちらか一方のみ**を有効にしてください。

## パッチの再ビルド方法

Python 3（標準ライブラリのみ、外部パッケージ不要）で `.pchtxt` と `.ips` を再生成できます：
```bash
python scripts/build_patches.py                  # 全バリアント
python scripts/build_patches.py --variant JP7,US7 # 指定バリアントのみ (JP62 / JP7 / US7 / ASIA62)
```
任意の出力先を指定する場合：
```bash
python scripts/build_patches.py --out-dir /path/to/output
```

テスト（マスキング／照合ロジック、全バリアントのアドレス表整合、JP v6.2.0 出力の回帰ハッシュ）：
```bash
python tests/test_patches.py
```

### 新しいバージョンへの移植（開発者向け）

基準バリアント（例: JP62）の main NSO と対象バイナリの main NSO があれば、`scripts/find_port.py` が正規化（PC相対即値マスク）した命令列パターン照合で各パッチ箇所の対応アドレスを探索します（要 `lz4` パッケージ）：
```bash
python scripts/find_port.py --base-variant JP62 --base <jp62-main> --target <target-main>
```
曖昧な候補は延長マッチ長でランク付けされます。getter 等の汎用関数は呼び出し元コンテキストからの BL デコードや近傍関数の間隔一致でも裏付けを取ってください。

## 注意事項・免責

- 対象は上表のバリアント専用です。それ以外のバージョン／リージョンでは動作しません（Build ID が一致しない `.ips` は Atmosphere に無視されます）。
- 収録パッチは ARM64 逆アセンブルによる検証を行って生成していますが、Switch 実機での網羅的な動作検証は行っていません。必ずオフライン環境でご自身の責任にてご利用ください。

---

## English

ExeFS patches (`.pchtxt` / `.ips`) and a build script for **Taiko no Tatsujin: Rhythm Festival** on Nintendo Switch.

### Supported versions

| Variant | Version | Title ID | NSO Build ID |
|---|---|---|---|
| JP | v6.2.0 | `0100BCA0135A0000` | `8FB1F9DFF2F56B29DFC870D432899168` |
| JP | v7.0.0 | `0100BCA0135A0000` | `D907A35C2F7F0ED627C1A930CBE0803E` |
| US | v7.0.0 | `01006B0016AD6000` | `3529F63D750C6ABD6363F2DB5A43AC36` |
| ASIA | v6.2.0 | `01002460135A4000` | `A32D8BD5E6D5DE22BE624934850DF843` |

The non-JP62 and JP v7.0.0 variants were ported from JP v6.2.0 by normalized instruction-pattern matching (`scripts/find_port.py`) and verified with extension-match scoring, caller BL decoding, function-cluster spacing, and disassembly checks. The ASIA release lags behind JP/US at v6.2.0, so it ships as its own variant.

### Included patches

| ID | State | Description |
|---|---|---|
| `MusicPass` | enabled | Skips the Music Pass subscription-song unlock check |
| `#1` | enabled | Offline only: single Don/Katsu inputs count as Big Don/Katsu |
| `#2` | enabled | Skips the boot screens (logos, warnings, BootMoviePlayer, FuriFuri explanation) |
| `#3` | enabled | Skips the result reward dialogs (crown / coin & EXP / rewards; reward granting and saving are preserved) |
| `#4a` | enabled | Jump straight from title/main menu to the normal song select screen |
| `#4b` | disabled | Jump straight from title/main menu to the Training Dojo (mutually exclusive with `#4a`) |
| `#5` | enabled | Fast loading & transitions (deduped full GC, skipped preview/subscription waits, shortened pre-song and transition waits; clear/full-combo animations after songs are kept) |
| `#6` | enabled | Fixes 2-player drum SE hard panning (1P=-30 / 2P=+30 corrected to center `0.0`) |
| `#7` | enabled | Removes the save-data owned-song filter (shows all songs in "All Songs" and standard genre lists) |

### Installation

#### 1. Atmosphere (`.ips` files included)
Copy the `atmosphere` folder in this repository to the root of your Switch SD card as-is. The `.ips` file for each variant is selected automatically by Build ID. Example (JP v6.2.0):
```text
sd:/atmosphere/exefs_patches/Taiko no Tatsujin Rhythm Festival/8FB1F9DFF2F56B29DFC870D43289916800000000000000000000000000000000.ips
```

#### 2. IPSwitch (toggle individual patches)
Copy the `switch` folder to your SD card, then in IPSwitch pick the `.pchtxt` matching your version (e.g. `v7.0.0-JP-shimix.pchtxt`, `v7.0.0-US-shimix.pchtxt`, `v6.2.0-ASIA-shimix.pchtxt`) and toggle sections between `@enabled` / `@disabled` to generate an `.ips`.
Note: `#4a` and `#4b` hook the same spot — enable **only one** of them.

### Rebuilding

Python 3 (standard library only, no external packages) regenerates the `.pchtxt` and `.ips` files:
```bash
python scripts/build_patches.py                   # all variants
python scripts/build_patches.py --variant JP7,US7 # selected variants only (JP62 / JP7 / US7 / ASIA62)
python scripts/build_patches.py --out-dir /path/to/output
```

Tests (masking/matching logic, address-table consistency across variants, JP v6.2.0 output regression hash):
```bash
python tests/test_patches.py
```

#### Porting to a new version (for developers)
Given a baseline variant's `main` NSO (e.g. JP62) and a target build's `main` NSO, `scripts/find_port.py` locates each patch site by pattern-matching instruction sequences with PC-relative immediates masked (requires the `lz4` package):
```bash
python scripts/find_port.py --base-variant JP62 --base <jp62-main> --target <target-main>
```
Ambiguous candidates are ranked by extension-match length. For generic functions such as singleton getters, corroborate with caller-context BL decoding or neighboring-function spacing.

### Notes / disclaimer

- These patches target only the variants listed above. They will not work on any other version or region (an `.ips` whose Build ID does not match is ignored by Atmosphere).
- The patches were produced and verified by ARM64 disassembly analysis, but comprehensive testing on real Switch hardware has not been done. Use them offline at your own risk.
