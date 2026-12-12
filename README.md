# taiko-rf-switch-patches

**日本語** | [English](README.en.md)

Nintendo Switch 版『太鼓の達人 ドンダフルフェスティバル』向け ExeFS パッチ（`.pchtxt` / `.ips`）とビルドスクリプトです。

## 対応バージョン

| バリアント | Title ID | NSO Build ID |
|---|---|---|
| JP v6.2.0 | `0100BCA0135A0000` | `8FB1F9DFF2F56B29DFC870D432899168` |
| JP v7.0.0 | `0100BCA0135A0000` | `D907A35C2F7F0ED627C1A930CBE0803E` |
| US v7.0.0 | `01006B0016AD6000` | `3529F63D750C6ABD6363F2DB5A43AC36` |
| ASIA v6.2.0 | `01002460135A4000` | `A32D8BD5E6D5DE22BE624934850DF843` |

## 機能一覧

- ミュージックパス曲アンロック検証スキップ
- オフライン専用 大音符判定緩和
- 起動画面スキップ（ロゴ・警告・BootMovie・フリフリ説明）
- リザルト報酬ダイアログスキップ（報酬付与・セーブは維持）
- タイトルから通常選曲画面へ直行
- タイトルから太鼓塾へ直行（選曲画面への直行とは排他利用）
- 高速ロード＆遷移短縮（GC重複・各種待機スキップ）
- 2人プレイ時 太鼓SEハードパン修正（中央定位）
- セーブ所持曲フィルタ解除（全曲表示）

## 導入方法

1. **Atmosphere**: `atmosphere` フォルダを SD カードのルートへコピーします（Build ID 別 `.ips` 同梱、自動適用）。
2. **IPSwitch**: `switch` フォルダをコピーし、該当バージョンの `v<バージョン>-<地域>-shimix.pchtxt` で `@enabled` / `@disabled` を切り替えて `.ips` を生成します。※ タイトルからの直行先はどちらか一方のみ有効にしてください。

## 再ビルド・テスト

```bash
python scripts/build_patches.py                    # 全バリアント生成（--variant JP7,US7 等で選択可）
python tests/test_patches.py                       # テスト
```

新しいバージョンへの移植には `scripts/find_port.py`（正規化命令列パターン照合）を使います。

## 注意事項

- 対象は上表のバリアント専用です（Build ID が一致しない `.ips` は Atmosphere に無視されます）。
- ARM64 逆アセンブルで検証していますが、Switch 実機での網羅的検証は未実施です。オフライン環境で自己責任にてご利用ください。
