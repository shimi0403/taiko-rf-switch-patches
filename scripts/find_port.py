"""Port JP62 patch addresses to another build by normalized pattern matching.

Given a baseline NSO (v6.2.0-JP, whose patch addresses are known) and a target
NSO (e.g. v7.0.0-JP / v7.0.0-US / v6.2.0-ASIA), find the corresponding address
of every symbolic patch site in the target by searching for instruction
windows whose words match after masking PC-relative immediates (BL/B,
B.cond, CBZ/CBNZ, TBZ/TBNZ, ADR/ADRP, LDR-literal, and ADRP+ADD/LDR page
offsets). The same code compiled/linked into a different build keeps its
instruction sequence; only the address-bearing immediates change.

Usage:
    python scripts/find_port.py --base <jp62-main-nso> --target <target-main-nso>
    python scripts/find_port.py --base-text jp62-text.bin --target-text us7-text.bin

Raw decompressed .text files are also accepted (see --base-text/--target-text).
NSO inputs are decompressed with the lz4 package (`pip install lz4`).

Output: one line per symbol with the ported VA (or candidates / NOT FOUND),
plus a JSON address table on stdout when --json is given.
"""
import argparse, array, json, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_patches as bp

# Symbols whose window should start at the symbol address itself (function
# entries). Everything else is treated as an interior site (centered window).
ENTRY_SYMBOLS = {
    'cave_bighit', 'cave_host_end',
    'global_instance', 'enso_mgr', 'settings_getter', 'mono_onupdate',
    'transition_mgr_getter', 'scene_ctrl_mgr_getter', 'to_scene_name',
    'string_equals', 'regist_connected_info', 'init_song_select',
    'get_songselect_name', 'change_menu_scene',
    'mp1', 'mp2', 'mp3', 'crown_ret', 'coinexp_ret', 'filter_ret',
    'preview_ret', 'subupd_stub', 'gc_skip2nd',
}

WINDOW_WORDS = (64, 48, 32, 24, 16, 12)


def normalize(data: bytes) -> bytes:
    """Return masked copy of .text bytes (4-byte words, little-endian).

    Masks PC-relative immediates (B/BL, B.cond, CBZ/CBNZ, TBZ/TBNZ, ADR/ADRP,
    LDR literal) and page-offset immediates of ADD/load/store instructions
    whose base register was loaded by an ADRP within the last 4 instructions.
    """
    n = len(data) // 4
    a = array.array('I')
    a.frombytes(data[:n * 4])
    out = array.array('I', bytes(n * 4))
    # reg -> countdown of following instructions still tainted by ADRP
    taint = {}
    for i, w in enumerate(a):
        if w & 0x7C000000 == 0x14000000:      # B / BL
            mw = w & 0xFC000000
        elif w & 0xFF000010 == 0x54000000:    # B.cond
            mw = w & 0xFF00000F
        elif w & 0x7E000000 == 0x34000000:    # CBZ / CBNZ
            mw = w & 0xFF00001F
        elif w & 0x7E000000 == 0x36000000:    # TBZ / TBNZ
            mw = w & 0xFFF8001F
        elif w & 0x1F000000 == 0x10000000:    # ADR / ADRP
            mw = w & 0x9F00001F
        elif w & 0x3B000000 == 0x18000000:    # LDR literal (GP/SIMD)
            mw = w & 0xFF00001F
        else:
            mw = w
        just_set = -1
        if w & 0x9F000000 == 0x90000000:      # ADRP: taint dest for next 4 insns
            just_set = w & 31
            taint[just_set] = 4
        elif taint and (w & 0x1F000000 == 0x11000000 or w & 0x3B000000 == 0x39000000):
            # ADRP+ADD / load-store page offset: mask imm12 if Rn is tainted
            if (w >> 5) & 31 in taint:
                mw = w & 0xFF8003FF if w & 0x1F000000 == 0x11000000 else w & 0xFFC003FF
        out[i] = mw
        if taint:
            for r in list(taint):
                if r == just_set:
                    continue
                taint[r] -= 1
                if taint[r] <= 0:
                    del taint[r]
    return out.tobytes()


def load_text(path):
    """Load decompressed .text from an NSO file or a raw .text.bin."""
    with open(path, 'rb') as f:
        head = f.read(0x100)
    if head[:4] != b'NSO0':
        with open(path, 'rb') as f:
            return f.read()
    try:
        import lz4.block
    except ImportError:
        raise SystemExit('lz4 package required for NSO inputs: pip install lz4')
    u32 = lambda o: struct.unpack_from('<I', head, o)[0]
    text_foff = u32(0x10)
    text_size = u32(0x18)
    text_fsize = u32(0x60)
    with open(path, 'rb') as f:
        f.seek(text_foff)
        comp = f.read(text_fsize)
    flags = u32(0x0C)
    if flags & 1:
        return lz4.block.decompress(comp, uncompressed_size=text_size)
    return comp[:text_size]


def find_candidates(base_norm, target_norm, base_addr, entry):
    """Return list of target VAs for one symbol (absolute, deduped, sorted)."""
    for win_words in WINDOW_WORDS:
        win_bytes = win_words * 4
        if entry:
            start = base_addr
            pre = 0
        else:
            pre = win_bytes // 2
            start = base_addr - pre
        if start < 0 or start + win_bytes > len(base_norm):
            continue
        pat = base_norm[start:start + win_bytes]
        hits = []
        pos = 0
        while True:
            pos = target_norm.find(pat, pos)
            if pos < 0:
                break
            if pos % 4 == 0:
                hits.append(pos + pre)
            pos += 1
        if hits:
            return sorted(set(hits)), win_words
    return [], 0


def extension_score(base_words, target_words, base_anchor, target_anchor, cap=1024):
    """Contiguous normalized match length (bytes) around an anchor pair."""
    bi = base_anchor // 4
    ci = target_anchor // 4
    fwd = 0
    while (fwd < cap and bi + fwd // 4 < len(base_words)
           and ci + fwd // 4 < len(target_words)
           and base_words[bi + fwd // 4] == target_words[ci + fwd // 4]):
        fwd += 4
    bwd = 0
    while (bwd < cap and bi - bwd // 4 - 1 >= 0 and ci - bwd // 4 - 1 >= 0
           and base_words[bi - bwd // 4 - 1] == target_words[ci - bwd // 4 - 1]):
        bwd += 4
    return fwd + bwd


def to_words(data: bytes):
    a = array.array('I')
    a.frombytes(data[:len(data) // 4 * 4])
    return a


def main():
    ap = argparse.ArgumentParser(description='Port JP62 patch addresses to a target NSO build.')
    ap.add_argument('--base', help='Baseline (JP62) main NSO file')
    ap.add_argument('--target', help='Target main NSO file')
    ap.add_argument('--base-text', help='Baseline decompressed .text.bin')
    ap.add_argument('--target-text', help='Target decompressed .text.bin')
    ap.add_argument('--symbol', action='append', help='Only port this symbol (repeatable)')
    ap.add_argument('--base-variant', default='JP62', help='Variant whose address table is the baseline (default: JP62)')
    ap.add_argument('--json', action='store_true', help='Also print JSON address table')
    args = ap.parse_args()

    if not (args.base or args.base_text) or not (args.target or args.target_text):
        raise SystemExit('specify --base/--target (NSO) or --base-text/--target-text (.bin)')

    print('loading base...', file=sys.stderr)
    base_text = load_text(args.base_text or args.base)
    print('loading target...', file=sys.stderr)
    target_text = load_text(args.target_text or args.target)
    print('normalizing...', file=sys.stderr)
    base_norm = normalize(base_text)
    target_norm = normalize(target_text)
    del base_text, target_text

    if args.base_variant.upper() not in bp.VARIANTS or bp.VARIANTS[args.base_variant.upper()]['addr'] is None:
        raise SystemExit(f'base variant {args.base_variant} has no address table')
    base_addr = bp.VARIANTS[args.base_variant.upper()]['addr']
    symbols = args.symbol or [s for s in base_addr if s not in ('cave_songselect', 'cave_training')]
    result = {}
    base_words = None
    target_words = None
    for sym in symbols:
        if sym not in base_addr:
            print(f'{sym}: UNKNOWN SYMBOL')
            continue
        cands, win = find_candidates(base_norm, target_norm, base_addr[sym], sym in ENTRY_SYMBOLS)
        if len(cands) == 1:
            result[sym] = cands[0]
            print(f'{sym}: {cands[0]:#010x} (delta {cands[0]-base_addr[sym]:+#x}, window {win}w)')
        elif cands:
            result[sym] = cands
            print(f'{sym}: AMBIGUOUS {len(cands)} candidates (window {win}w): ' +
                  ', '.join(f'{c:#x}' for c in cands))
            # Rank by contiguous normalized-match extension around the anchor:
            # the true counterpart normally matches far beyond the search
            # window, generic look-alikes (singleton getters etc.) do not.
            if base_words is None:
                base_words = to_words(base_norm)
                target_words = to_words(target_norm)
            scored = sorted(((extension_score(base_words, target_words, base_addr[sym], c), c)
                             for c in cands), reverse=True)
            print(f'    ranked by extension: ' +
                  ', '.join(f'{c:#x}({s}B)' for s, c in scored[:5]))
        else:
            print(f'{sym}: NOT FOUND')

    # Cave-interior placements derive from the cave host function start.
    if 'cave_bighit' in result and isinstance(result['cave_bighit'], int):
        host = result['cave_bighit']
        result['cave_songselect'] = host + (base_addr['cave_songselect'] - base_addr['cave_bighit'])
        result['cave_training'] = host + (base_addr['cave_training'] - base_addr['cave_bighit'])
        print(f"cave_songselect: {result['cave_songselect']:#010x} (host+0xB0)")
        print(f"cave_training: {result['cave_training']:#010x} (host+0x1F0)")

    if args.json:
        def enc(v):
            if isinstance(v, list):
                return [f'{c:#x}' for c in v]
            return f'{v:#x}'
        print(json.dumps({k: enc(v) for k, v in result.items()}, indent=2))


if __name__ == '__main__':
    main()
