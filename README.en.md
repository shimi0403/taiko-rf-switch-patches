# taiko-rf-switch-patches

[日本語](README.md) | **English**

ExeFS patches (`.pchtxt` / `.ips`) and a build script for **Taiko no Tatsujin: Rhythm Festival** on Nintendo Switch.

## Supported versions

| Variant | Title ID | NSO Build ID |
|---|---|---|
| JP v6.2.0 | `0100BCA0135A0000` | `8FB1F9DFF2F56B29DFC870D432899168` |
| JP v7.0.0 | `0100BCA0135A0000` | `D907A35C2F7F0ED627C1A930CBE0803E` |
| US v7.0.0 | `01006B0016AD6000` | `3529F63D750C6ABD6363F2DB5A43AC36` |
| ASIA v6.2.0 | `01002460135A4000` | `A32D8BD5E6D5DE22BE624934850DF843` |

## Included patches

| ID | State | Description |
|---|---|---|
| `MusicPass` | enabled | Skips the Music Pass subscription-song unlock check |
| `#1` | enabled | Offline only: single Don/Katsu counts as Big Don/Katsu |
| `#2` | enabled | Skips boot screens (logos, warnings, BootMovie, FuriFuri explanation) |
| `#3` | enabled | Skips result reward dialogs (reward granting and saving are preserved) |
| `#4a` | enabled | Jump straight from title to the normal song select screen |
| `#4b` | disabled | Jump straight from title to the Training Dojo (mutually exclusive with `#4a`) |
| `#5` | enabled | Faster loading & transitions (deduped GC, skipped waits) |
| `#6` | enabled | Fixes 2-player drum SE hard panning (centered) |
| `#7` | enabled | Removes the save-data owned-song filter (shows all songs) |

## Installation

1. **Atmosphere**: copy the `atmosphere` folder to the SD card root (`.ips` files per Build ID included, applied automatically).
2. **IPSwitch**: copy the `switch` folder, then in the `.pchtxt` matching your version (`v<version>-<region>-shimix.pchtxt`) toggle sections between `@enabled` / `@disabled` to generate an `.ips`. Note: enable only one of `#4a` / `#4b`.

## Rebuilding & tests

```bash
python scripts/build_patches.py                    # build all variants (--variant JP7,US7 to select)
python tests/test_patches.py                       # tests
```

Porting to a new version uses `scripts/find_port.py` (normalized instruction-pattern matching).

## Notes

- These patches target only the variants listed above (an `.ips` with a non-matching Build ID is ignored by Atmosphere).
- Verified by ARM64 disassembly analysis, but not comprehensively tested on real Switch hardware. Use offline at your own risk.
