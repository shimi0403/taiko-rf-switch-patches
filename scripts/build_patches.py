import argparse, os, struct

NSOBID_FULL = '8FB1F9DFF2F56B29DFC870D43289916800000000000000000000000000000000'
NSOBID_SHORT = '8FB1F9DFF2F56B29DFC870D432899168'

DEFAULT_OUT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_parser = argparse.ArgumentParser(description='Build IPSwitch (.pchtxt) and Atmosphere (.ips) patches for v6.2.0-JP.')
_parser.add_argument('--out-dir', default=DEFAULT_OUT_ROOT, help='Output root directory (default: repository root)')
_args = _parser.parse_args()

OUT_ROOT = os.path.abspath(_args.out_dir)
PCHTXT_PATH = os.path.join(OUT_ROOT, 'switch', 'ipswitch', 'Taiko no Tatsujin Rhythm Festival', 'v6.2.0-JP-shimix.pchtxt')
IPS_PATH = os.path.join(OUT_ROOT, 'atmosphere', 'exefs_patches', 'Taiko no Tatsujin Rhythm Festival', f'{NSOBID_FULL}.ips')

# --- Minimal verified ARM64 encoder helpers ---
def enc_b(pc, target, link=False):
    diff = target - pc
    assert diff % 4 == 0, f"Unaligned branch {pc:#x} -> {target:#x}"
    imm26 = diff >> 2
    assert -(1 << 25) <= imm26 < (1 << 25), f"Branch out of range: {diff}"
    op = 0x94000000 if link else 0x14000000
    return op | (imm26 & 0x03FFFFFF)

def enc_cbz(pc, rt, target, is_nz=False, is64=False):
    diff = target - pc
    assert diff % 4 == 0
    imm19 = diff >> 2
    assert -(1 << 18) <= imm19 < (1 << 18)
    sf = 1 if is64 else 0
    op = 1 if is_nz else 0
    return (sf << 31) | (0x34 << 24) | (op << 24) | ((imm19 & 0x7FFFF) << 5) | (rt & 31)

def enc_tbz(pc, rt, bit, target, is_nz=False):
    diff = target - pc
    assert diff % 4 == 0
    imm14 = diff >> 2
    assert -(1 << 13) <= imm14 < (1 << 13)
    b5 = (bit >> 5) & 1
    b40 = bit & 0x1F
    op = 1 if is_nz else 0
    return (b5 << 31) | (0x36 << 24) | (op << 24) | (b40 << 19) | ((imm14 & 0x3FFF) << 5) | (rt & 31)

def enc_b_cond(pc, cond_code, target):
    diff = target - pc
    assert diff % 4 == 0
    imm19 = diff >> 2
    assert -(1 << 18) <= imm19 < (1 << 18)
    return 0x54000000 | ((imm19 & 0x7FFFF) << 5) | (cond_code & 0xF)

def enc_mov_reg32(rd, rm):
    return 0x2A0003E0 | ((rm & 31) << 16) | (rd & 31)

def enc_mov_reg64(rd, rm):
    return 0xAA0003E0 | ((rm & 31) << 16) | (rd & 31)

def enc_movz32(rd, imm16):
    assert 0 <= imm16 <= 0xFFFF
    return 0x52800000 | (imm16 << 5) | (rd & 31)

def enc_sub_imm32(rd, rn, imm12):
    assert 0 <= imm12 <= 0xFFF
    return 0x51000000 | (imm12 << 10) | ((rn & 31) << 5) | (rd & 31)

def enc_cmp_imm32(rn, imm12):
    assert 0 <= imm12 <= 0xFFF
    return 0x71000000 | (imm12 << 10) | ((rn & 31) << 5) | 31

def enc_clear_bit32(rd, rn, bit):
    assert 0 <= bit < 32
    # AND (immediate) 32-bit for ~(1 << bit): imms=30 gives 0x7FFFFFFF (zero at bit 31); ROR by (31 - bit) moves zero to bit
    immr = (31 - bit) & 31
    imms = 30
    return 0x12000000 | (immr << 16) | (imms << 10) | ((rn & 31) << 5) | (rd & 31)

def enc_stp_pre64(rt, rt2, rn, offset):
    assert offset % 8 == 0 and -512 <= offset <= 504
    imm7 = (offset // 8) & 0x7F
    return 0xA9800000 | (imm7 << 15) | ((rt2 & 31) << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_stp_off64(rt, rt2, rn, offset):
    assert offset % 8 == 0 and -512 <= offset <= 504
    imm7 = (offset // 8) & 0x7F
    return 0xA9000000 | (imm7 << 15) | ((rt2 & 31) << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_ldp_post64(rt, rt2, rn, offset):
    assert offset % 8 == 0 and -512 <= offset <= 504
    imm7 = (offset // 8) & 0x7F
    return 0xA8C00000 | (imm7 << 15) | ((rt2 & 31) << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_ldp_off64(rt, rt2, rn, offset):
    assert offset % 8 == 0 and -512 <= offset <= 504
    imm7 = (offset // 8) & 0x7F
    return 0xA9400000 | (imm7 << 15) | ((rt2 & 31) << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_str64(rt, rn, offset):
    assert offset % 8 == 0 and 0 <= offset < 0x8000
    imm12 = offset // 8
    return 0xF9000000 | (imm12 << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_ldr64(rt, rn, offset):
    assert offset % 8 == 0 and 0 <= offset < 0x8000
    imm12 = offset // 8
    return 0xF9400000 | (imm12 << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_str32(rt, rn, offset):
    assert offset % 4 == 0 and 0 <= offset < 0x4000
    imm12 = offset // 4
    return 0xB9000000 | (imm12 << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_ldr32(rt, rn, offset):
    assert offset % 4 == 0 and 0 <= offset < 0x4000
    imm12 = offset // 4
    return 0xB9400000 | (imm12 << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_strb(rt, rn, offset):
    assert 0 <= offset <= 0xFFF
    return 0x39000000 | (offset << 10) | ((rn & 31) << 5) | (rt & 31)

def enc_ldrb(rt, rn, offset):
    assert 0 <= offset <= 0xFFF
    return 0x39400000 | (offset << 10) | ((rn & 31) << 5) | (rt & 31)

def words_to_bytes(words):
    return b''.join(struct.pack('<I', w) for w in words)

def assemble(base_addr: int, ops) -> bytes:
    """Two-pass ARM64 micro-assembler for @label resolution."""
    labels = {}
    pc = base_addr
    for name, _ in ops:
        if name.startswith('@'):
            labels[name[1:]] = pc
        else:
            pc += 4
    words = []
    pc = base_addr
    for name, fn in ops:
        if not name.startswith('@'):
            words.append(fn(pc, labels))
            pc += 4
    return words_to_bytes(words)

# --- Build Better Big Hit Cave at 0x01D12B50 (TNS2.VibrationTest$$UpdateInput) ---
CAVE_BIGHIT = 0x01D12B50
def build_bighit_cave():
    ops = [
        ('mov_w1_w0',   lambda pc, L: enc_mov_reg32(1, 0)),
        ('cbz_fast',    lambda pc, L: enc_cbz(pc, 0, L['done_fast'], is_nz=False, is64=False)),
        ('stp_frame',   lambda pc, L: enc_stp_pre64(29, 30, 31, -0x20)),
        ('str_w1',      lambda pc, L: enc_str32(1, 31, 0x10)),
        ('mov_x0_xzr',  lambda pc, L: enc_mov_reg64(0, 31)),
        ('bl_global',   lambda pc, L: enc_b(pc, 0x01B74930, link=True)),
        ('cbz_1',       lambda pc, L: enc_cbz(pc, 0, L['done_pop'], is_nz=False, is64=True)),
        ('mov_x1_xzr1', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_ensomgr',  lambda pc, L: enc_b(pc, 0x01B79AF0, link=True)),
        ('cbz_2',       lambda pc, L: enc_cbz(pc, 0, L['done_pop'], is_nz=False, is64=True)),
        ('mov_x1_xzr2', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_settings', lambda pc, L: enc_b(pc, 0x01D4B510, link=True)),
        ('cbz_3',       lambda pc, L: enc_cbz(pc, 0, L['done_pop'], is_nz=False, is64=True)),
        ('ldrb_type',   lambda pc, L: enc_ldrb(8, 0, 0x2C)),
        ('sub_online',  lambda pc, L: enc_sub_imm32(8, 8, 6)),
        ('cmp_online',  lambda pc, L: enc_cmp_imm32(8, 3)),
        ('bls_online',  lambda pc, L: enc_b_cond(pc, 9, L['done_pop'])), # 9 = LS
        ('ldr_w1',      lambda pc, L: enc_ldr32(1, 31, 0x10)),
        ('tbz_don',     lambda pc, L: enc_tbz(pc, 1, 4, L['check_katsu'], is_nz=False)),
        ('bic_don',     lambda pc, L: enc_clear_bit32(1, 1, 4)), # and w1, w1, #0xffffffef
        ('orr_don',     lambda pc, L: 0x32000021),                 # orr w1, w1, #1
        ('@check_katsu', None),
        ('tbz_katsu',   lambda pc, L: enc_tbz(pc, 1, 5, L['done_ret'], is_nz=False)),
        ('bic_katsu',   lambda pc, L: enc_clear_bit32(1, 1, 5)), # and w1, w1, #0xffffffdf
        ('orr_katsu',   lambda pc, L: 0x321F0021),                 # orr w1, w1, #2
        ('b_ret',       lambda pc, L: enc_b(pc, L['done_ret'], link=False)),
        ('@done_pop',   None),
        ('ldr_w1_pop',  lambda pc, L: enc_ldr32(1, 31, 0x10)),
        ('@done_ret',   None),
        ('ldp_frame',   lambda pc, L: enc_ldp_post64(29, 30, 31, 0x20)),
        ('@done_fast',  None),
        ('ret',         lambda pc, L: 0xD65F03C0),
    ]
    return assemble(CAVE_BIGHIT, ops)

FMOV_S0_WZR_WORD = 0x1E2703E0
FMOV_S0_WZR = struct.pack('<I', FMOV_S0_WZR_WORD)
FMOV_S1_WZR = struct.pack('<I', 0x1E2703E1)
FMOV_S8_WZR = struct.pack('<I', 0x1E2703E8)
RET_INSN = struct.pack('<I', 0xD65F03C0)
NOP = b'\x1f\x20\x03\xd5'
RET_TRUE = bytes.fromhex('20008052C0035FD6') # mov w0, #1; ret

# --- Build MainMenu Auto-Jump Caves at 0x01D12C00 & 0x01D12D40 ---
CAVE_TITLE_SONGSELECT = 0x01D12C00
CAVE_TITLE_TRAINING = 0x01D12D40

def build_mainmenu_autojump_cave(cave_addr: int, is_songselect: bool) -> bytes:
    ops = [
        ('stp_frame',   lambda pc, L: enc_stp_pre64(29, 30, 31, -0x30)),
        ('stp_save',    lambda pc, L: enc_stp_off64(19, 20, 31, 0x10)),
        ('str_x21',     lambda pc, L: enc_str64(21, 31, 0x20)),
        # Preserve original call: TNS2.MonoBehaviourBase$$OnUpdate(x0=this, x1=null)
        ('bl_orig',     lambda pc, L: enc_b(pc, 0x019E4490, link=True)),
        # x19 = Global.Instance
        ('mov_x0_xzr1', lambda pc, L: enc_mov_reg64(0, 31)),
        ('bl_global',   lambda pc, L: enc_b(pc, 0x01B74930, link=True)),
        ('cbz_glob',    lambda pc, L: enc_cbz(pc, 0, L['done'], is_nz=False, is64=True)),
        ('mov_x19_x0',  lambda pc, L: enc_mov_reg64(19, 0)),
        # x20 = TransitionMgr; guard against already transitioning or queued reserve
        ('mov_x1_xzr1', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_tmgr',     lambda pc, L: enc_b(pc, 0x01B79670, link=True)),
        ('cbz_tmgr',    lambda pc, L: enc_cbz(pc, 0, L['done'], is_nz=False, is64=True)),
        ('mov_x20_x0',  lambda pc, L: enc_mov_reg64(20, 0)),
        ('ldr_tstate',  lambda pc, L: enc_ldr32(8, 20, 0x20)),
        ('cbnz_tstate', lambda pc, L: enc_cbz(pc, 8, L['done'], is_nz=True, is64=False)),
        ('ldr_tlist',   lambda pc, L: enc_ldr64(8, 20, 0x18)),
        ('cbz_tlist',   lambda pc, L: enc_cbz(pc, 8, L['done'], is_nz=False, is64=True)),
        ('ldr_tcnt',    lambda pc, L: enc_ldr32(8, 8, 0x18)),
        ('cbnz_tcnt',   lambda pc, L: enc_cbz(pc, 8, L['done'], is_nz=True, is64=False)),
        # Only auto-jump when entering MainMenu from Title (3) or FuriFuriExplanation (67)
        ('mov_x0_x19',  lambda pc, L: enc_mov_reg64(0, 19)),
        ('mov_x1_xzr2', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_smgr',     lambda pc, L: enc_b(pc, 0x01B791F0, link=True)),
        ('cbz_smgr',    lambda pc, L: enc_cbz(pc, 0, L['done'], is_nz=False, is64=True)),
        ('ldr_prev',    lambda pc, L: enc_ldr64(21, 0, 0x20)), # SceneControllerManager.prevSceneName_
        ('cbz_prev',    lambda pc, L: enc_cbz(pc, 21, L['done'], is_nz=False, is64=True)),
        ('mov_title',   lambda pc, L: enc_movz32(0, 3)),        # SceneDefine.Types.Title = 3
        ('mov_x1_xzr3', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_name1',    lambda pc, L: enc_b(pc, 0x01F26640, link=True)),
        ('mov_x1_n1',   lambda pc, L: enc_mov_reg64(1, 0)),
        ('mov_x0_p1',   lambda pc, L: enc_mov_reg64(0, 21)),
        ('mov_x2_xzr1', lambda pc, L: enc_mov_reg64(2, 31)),
        ('bl_eq1',      lambda pc, L: enc_b(pc, 0x02B4C7F0, link=True)),
        ('tbnz_title',  lambda pc, L: enc_tbz(pc, 0, 0, L['do_jump'], is_nz=True)),
        ('mov_furi',    lambda pc, L: enc_movz32(0, 67)),       # SceneDefine.Types.FuriFuriExplanation = 67
        ('mov_x1_xzr4', lambda pc, L: enc_mov_reg64(1, 31)),
        ('bl_name2',    lambda pc, L: enc_b(pc, 0x01F26640, link=True)),
        ('mov_x1_n2',   lambda pc, L: enc_mov_reg64(1, 0)),
        ('mov_x0_p2',   lambda pc, L: enc_mov_reg64(0, 21)),
        ('mov_x2_xzr2', lambda pc, L: enc_mov_reg64(2, 31)),
        ('bl_eq2',      lambda pc, L: enc_b(pc, 0x02B4C7F0, link=True)),
        ('tbz_furi',    lambda pc, L: enc_tbz(pc, 0, 0, L['done'], is_nz=False)),
        ('@do_jump',    None),
        # EntranceFocusAccessor.RegistConnectedInfo(null, playerNum=1, connectedNum=1, null)
        ('mov_x0_xzr2', lambda pc, L: enc_mov_reg64(0, 31)),
        ('mov_w1_1',    lambda pc, L: enc_movz32(1, 1)),
        ('mov_w2_1',    lambda pc, L: enc_movz32(2, 1)),
        ('mov_x3_xzr1', lambda pc, L: enc_mov_reg64(3, 31)),
        ('bl_reg',      lambda pc, L: enc_b(pc, 0x01CFD010, link=True)),
    ]
    if is_songselect:
        ops.extend([
            ('mov_x0_x19b', lambda pc, L: enc_mov_reg64(0, 19)),
            ('mov_x1_xzr5', lambda pc, L: enc_mov_reg64(1, 31)),
            ('bl_edmgr',    lambda pc, L: enc_b(pc, 0x01B79AF0, link=True)),
            ('cbz_edmgr',   lambda pc, L: enc_cbz(pc, 0, L['done'], is_nz=False, is64=True)),
            ('mov_x1_xzr6', lambda pc, L: enc_mov_reg64(1, 31)),
            ('bl_settings', lambda pc, L: enc_b(pc, 0x01D4B510, link=True)),
            ('cbz_settings', lambda pc, L: enc_cbz(pc, 0, L['done'], is_nz=False, is64=True)),
            ('strb_etype',  lambda pc, L: enc_strb(31, 0, 0x2C)), # EnsoType.Normal = 0
            ('mov_x0_xzr3', lambda pc, L: enc_mov_reg64(0, 31)),
            ('bl_initsong', lambda pc, L: enc_b(pc, 0x020D7040, link=True)), # EnsoResultBase$$InitializeSongSelect
            ('mov_w0_0',    lambda pc, L: enc_movz32(0, 0)),
            ('mov_x1_xzr7', lambda pc, L: enc_mov_reg64(1, 31)),
            ('bl_getss',    lambda pc, L: enc_b(pc, 0x01F27030, link=True)), # SceneDefine$$GetEnsoSongSelectName(0)
        ])
    else:
        ops.extend([
            ('mov_w0_113',  lambda pc, L: enc_movz32(0, 113)), # SceneDefine.Types.TrainingEntrance = 113
            ('mov_x1_xzr5', lambda pc, L: enc_mov_reg64(1, 31)),
            ('bl_gettr',    lambda pc, L: enc_b(pc, 0x01F26640, link=True)), # SceneDefine$$ToSceneName(113)
        ])
    ops.extend([
        ('mov_x1_tgt',  lambda pc, L: enc_mov_reg64(1, 0)),
        ('mov_x0_x20',  lambda pc, L: enc_mov_reg64(0, 20)),
        ('fmov_s0_0',   lambda pc, L: FMOV_S0_WZR_WORD),
        ('mov_w2_103',  lambda pc, L: enc_movz32(2, 0x103)),
        ('mov_x3_xzr2', lambda pc, L: enc_mov_reg64(3, 31)),
        ('bl_chgmenu',  lambda pc, L: enc_b(pc, 0x01E8BFC0, link=True)), # TransitionManager$$ChangeMenuScene
        ('@done',       None),
        ('ldr_x21',     lambda pc, L: enc_ldr64(21, 31, 0x20)),
        ('ldp_save',    lambda pc, L: enc_ldp_off64(19, 20, 31, 0x10)),
        ('ldp_frame',   lambda pc, L: enc_ldp_post64(29, 30, 31, 0x30)),
        ('ret',         lambda pc, L: 0xD65F03C0),
    ])

    return assemble(cave_addr, ops)

bighit_cave = build_bighit_cave()
songselect_cave = build_mainmenu_autojump_cave(CAVE_TITLE_SONGSELECT, True)
training_cave = build_mainmenu_autojump_cave(CAVE_TITLE_TRAINING, False)

assert CAVE_BIGHIT + len(bighit_cave) <= CAVE_TITLE_SONGSELECT
assert CAVE_TITLE_SONGSELECT + len(songselect_cave) <= CAVE_TITLE_TRAINING
assert CAVE_TITLE_TRAINING + len(training_cave) <= 0x01D131A0

patches = {
    'musicpass': [
        (0x034E08F0, RET_TRUE),
        (0x034E0AA0, RET_TRUE),
        (0x034E0D10, RET_TRUE),
    ],
    'bighit': [
        (CAVE_BIGHIT, bighit_cave),
        (0x01B2D480, struct.pack('<I', enc_b(0x01B2D480, CAVE_BIGHIT, link=True))),
    ],
    'skipboot': [
        # TNS2.Timer.UpdateTimeOrInput: skip Bandai Namco Logo / CRI Logo / TVModeWarning immediately (1-shot via updateState_=0 at 0x01A2D8C0)
        (0x01A2D7EC, struct.pack('<I', enc_b(0x01A2D7EC, 0x01A2D8B8, link=False))),
        (0x01A2D8F8, FMOV_S0_WZR),
        # TNS2.BootMoviePlayer: mute movie audio, clear movieController_ (1-shot guard) & skip immediately with 0s fade
        (0x01A79514, FMOV_S0_WZR),
        (0x01A79664, struct.pack('<II', enc_str64(31, 19, 0x70), enc_b(0x01A79668, 0x01A79694, link=False))),
        (0x01A79734, FMOV_S0_WZR),
        # TNS2.FuriFuriExplanation: 1-shot guard (state=0) -> LoadMainScene (SetFlag(0,1) + Save(0) + MainMenu) with 0s fade
        (0x0207CBDC, struct.pack('<III',
            enc_cbz(0x0207CBDC, 8, 0x0207CC20, is_nz=False, is64=False),
            enc_str32(31, 19, 0xB8),
            enc_b(0x0207CBE4, 0x0207CC44, link=False),
        )),
        (0x0207D184, FMOV_S0_WZR),
    ],
    'skipreward': [
        (0x01DB8F30, RET_TRUE), # UserInformation.CrownPoint -> true
        (0x01DB9170, RET_TRUE), # UserInformation.CoinAndExp -> true
        (0x01DB8820, RET_TRUE), # UserInformation.Reward     -> true
    ],
    'title_songselect': [
        (CAVE_TITLE_SONGSELECT, songselect_cave),
        (0x01B39274, struct.pack('<I', enc_b(0x01B39274, CAVE_TITLE_SONGSELECT, link=True))),
    ],
    'title_training': [
        (CAVE_TITLE_TRAINING, training_cave),
        (0x01B39274, struct.pack('<I', enc_b(0x01B39274, CAVE_TITLE_TRAINING, link=True))),
    ],
    'fastload': [
        # TNS2.SongSelectBase$$OnLoadPreview: skip network & subscription preview DL check
        (0x03536E20, RET_INSN),
        # TNS2.SubscriptionRightsVerification$$Update: result_=1, state_=0, return true immediately
        (0x034E0EB0, words_to_bytes([
            enc_movz32(8, 1),
            enc_str32(8, 0, 0x1C),
            enc_str32(31, 0, 0x18),
            enc_movz32(0, 1),
            0xD65F03C0,
        ])),
        # TNS2.TransitionManager$$ChangeSceneInternal: force fadeSec (s8) = 0.0f
        (0x01E8AF90, FMOV_S8_WZR),
        # TNS2.KumoTransition$$TransitionUpdate: force waitSec (s1) = 0.0f
        (0x02239B98, FMOV_S1_WZR),
        # TNS2.EnsoTransition$$UpdateAnimTransition: skip loading/furifuri anim wait (state 1 -> 2)
        (0x01CF998C, struct.pack('<I', enc_movz32(8, 2))),
        # TNS2.EnsoGameManager$$ProcWaitPreparing: WaitStartupFrame 30 -> 1 frame
        (0x02287BB0, struct.pack('<I', enc_movz32(8, 1))),
        # TNS2.EnsoGameManager$$ProcWaitConfig: WaitConfigFrame 5 -> 1 frame
        (0x02287EFC, struct.pack('<I', enc_movz32(8, 1))),
        # TNS2.EnsoGameManager$$ProcToExec: wait frame check 5 -> 1 frame
        (0x022856F4, struct.pack('<I', enc_cmp_imm32(8, 1))),
        # TNS2.EnsoGameManager$$ProcEndWait: FixWaitCount 90 (0x5a) -> 30 (0x1e) frames
        (0x02288D90, struct.pack('<I', enc_cmp_imm32(8, 0x1e))),
        # TNS2.EnsoResultBase.<WaitStartSeconds>d__54$$MoveNext: WaitForSeconds(0.0f)
        (0x01921AD0, FMOV_S0_WZR),
        # TNS2.Global$$StartFullGarbageCollection: skip 2nd GC.Collect() tail call (keep UnloadUnusedAssets + 1st GC.Collect + WaitForPendingFinalizers)
        (0x01B77530, RET_INSN),
        # TNS2.EnsoGame.EnsoGameManager$$Start: skip redundant FullGC right after scene switch
        (0x02284A7C, NOP),
        # TNS2.EnsoGame.EnsoGameManager$$OnFinalize: skip redundant FullGC right before scene switch
        (0x0228671C, NOP),
        # TNS2.EnsoGame.EnsoGameManager$$OnFinalize: keep perf config 0x00020004 instead of dropping to 0x00020003
        (0x0228680C, struct.pack('<I', enc_movz32(1, 4))),
        # TNS2.CourseSelectNormal$$OnWait: skip voice playback wait (state 1 -> immediate ready)
        (0x01D6F450, struct.pack('<I', enc_b_cond(0x01D6F450, 0, 0x01D6F45C))),
        # TNS2.CourseSelectMulti$$OnWait: skip voice playback wait (state 1 -> immediate ready)
        (0x01D6DDE4, struct.pack('<I', enc_b_cond(0x01D6DDE4, 0, 0x01D6DDF0))),
        # TNS2.EnsoGame.EnsoGameManager$$ProcEndWait: shorten post-song fixed wait 360 (0x168) -> 90 (0x5a) frames
        (0x02288E78, struct.pack('<I', enc_cmp_imm32(9, 0x5A))),
        # TNS2.EnsoResult.EnsoSingleResult$$OnProcess: skip character intro anim wait before score process
        (0x01CEC67C, NOP),
        # TNS2.EnsoResult.EnsoDoubleResult$$OnProcess: skip character intro anim wait before score process
        (0x01D55C68, NOP),
    ],
    'fix_2p_drum_pan': [
        # TNS2.NativeAudioOutController$$ApplyTwoPlayerSettings: panStereo = 0.0f for 1P & 2P
        (0x01D73158, FMOV_S0_WZR),
        (0x01D731D0, FMOV_S0_WZR),
    ],
    'show_all_songs': [
        # TNS2.SongSelectSort$$FilterAvailable: always return true so all cache/TJA songs appear in All Songs & standard genre tabs regardless of existing save data
        (0x034CF230, RET_TRUE),
    ],
}

# --- Generate .pchtxt ---
def fmt_entries(items):
    return '\n'.join(f'{va:08X} {data.hex().upper()}' for va, data in items)

pchtxt = f"""@nsobid-{NSOBID_SHORT}
@flag print_values
@flag offset_shift 0x100

// Taiko no Tatsujin: Rhythm Festival v6.2.0-JP (0100BCA0135A0000)
// shimix / TnTRFMod port patch pack (By shimi)

// Music Pass Subscription Songs Unlock (Existing v6.2.0-JP Patch)
@enabled
{fmt_entries(patches['musicpass'])}
@stop

// #1 Better Big Hit Patch (Offline Only: Single Don/Katsu -> Big Don/Katsu)
@enabled
{fmt_entries(patches['bighit'])}
@stop

// #2 Skip Boot Screen / Bandai Namco Logo / CRI Logo / Warnings / BootMoviePlayer / FuriFuriExplanation
@enabled
{fmt_entries(patches['skipboot'])}
@stop

// #3 Skip Result CrownPoint / CoinAndExp / Reward Dialogs
@enabled
{fmt_entries(patches['skipreward'])}
@stop

// #4a Title -> SongSelect (SongSelectNormal) [Default Enabled]
// NOTE: Only ONE of #4a or #4b should be @enabled at a time!
@enabled
{fmt_entries(patches['title_songselect'])}
@stop

// #4b Title -> TrainingEntrance [Disabled by default; swap @enabled/@disabled with #4a in IPSwitch if desired]
@disabled
{fmt_entries(patches['title_training'])}
@stop

// #5 Fast Load Patch (Skip Network/Preview/Sub Checks, 0s Fade/Transition Waits, Dedup FullGC, Keep Perf Config 0x20004, Skip Course Voice/Result Chara Waits, Shorten Enso Waits)
@enabled
{fmt_entries(patches['fastload'])}
@stop

// #6 2P Drum Sound Center Pan Fix (Disable 1P=-30/2P=+30 Hard-Pan so 2P Drum SE plays on both L/R channels)
@enabled
{fmt_entries(patches['fix_2p_drum_pan'])}
@stop

// #7 Show All Songs in All Songs & Standard Genre Lists (Bypass SaveData AvailableSong Filter)
@enabled
{fmt_entries(patches['show_all_songs'])}
@stop
"""

os.makedirs(os.path.dirname(PCHTXT_PATH), exist_ok=True)
with open(PCHTXT_PATH, 'w', encoding='utf-8', newline='\n') as f:
    f.write(pchtxt)

# --- Generate .ips (IPS32) from @enabled patches ---
enabled_keys = ['musicpass', 'bighit', 'skipboot', 'skipreward', 'title_songselect', 'fastload', 'fix_2p_drum_pan', 'show_all_songs']
ips_records = []
for k in enabled_keys:
    for va, data in patches[k]:
        ips_records.append((va + 0x100, data))

# Sort & check non-overlapping
ips_records.sort(key=lambda r: r[0])
for i in range(len(ips_records) - 1):
    a_off, a_dat = ips_records[i]
    b_off, _ = ips_records[i + 1]
    assert a_off + len(a_dat) <= b_off, f"Overlap at {a_off:#x}..{a_off+len(a_dat):#x} vs {b_off:#x}"

os.makedirs(os.path.dirname(IPS_PATH), exist_ok=True)
with open(IPS_PATH, 'wb') as f:
    f.write(b'IPS32')
    for off, data in ips_records:
        assert 0 < len(data) <= 0xFFFF
        f.write(struct.pack('>IH', off, len(data)))
        f.write(data)
    f.write(b'EEOF')

print('Generated:')
print('  pchtxt:', PCHTXT_PATH, os.path.getsize(PCHTXT_PATH), 'bytes')
print('  ips   :', IPS_PATH, os.path.getsize(IPS_PATH), 'bytes')
