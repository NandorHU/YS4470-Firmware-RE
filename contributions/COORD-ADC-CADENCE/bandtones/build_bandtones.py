"""beta.7 = beta.6 (v2/v4) + value-band pitches + main current / mAh corrections. V3.8 only, no device I/O."""
import argparse, json, struct, sys
from pathlib import Path
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / 'vprofiles')]
import build_vprofiles as bv

BASE, BITMAP, BITMAP_END, sha = bv.BASE, bv.BITMAP, bv.BITMAP_END, bv.sha
BETA6_SHA = 'da35f4968038801ddfe5d3528fb45d59df644ee80350a940e8c76a9e8d264c01'
# Upper band edges and pitches. Units: ohm (resistance mode) / mV (diode test).
LIMITS = (50, 100, 300, 1000, 10000, 100000)
VOLUME = 3              # power-on diode volume step (0..10 = 0..100 %)
FREQS = (2640, 1980, 1485, 1100, 825, 620, 465)
SETTLE = 60             # ticks (nominally ms) a band must hold before a one-shot beep
ENTRY = dict(freq=40, resist=44, retune=48, cal=52, default=56)
NAMES = ('own_auto', 'own_post_apply', 'own_reconfig', 'own_case2', 'own_classify', 'own_cycle', 'own_label', 'own_names',
         'own_hist', 'own_state', 'own_cmd68', 'name_v1', 'own_freq', 'own_resist', 'own_retune', 'own_cal', 'own_tone',
         'own_limits', 'own_freqs', 'own_resist_ret', 'own_band_update', 'own_default', 'volume_state')
ALLOWED = {0x80060CB4, 0x80060CA4, 0x80006E4C, 0x80004DB4, 0x80004F20, 0x8000299C, 0x80024CA4, 0x8003A718}


def pack_optimal(raw):
    """Same stream format as pack_lz (1..127 literals; 128..255 = copy 3..130 + u16 distance; 0 end), shortest parse."""
    n, index, best = len(raw), {}, [(0, 0)] * len(raw)
    for i in range(n - 2):
        k = raw[i:i + 3]
        for j in reversed(index.get(k, ())):
            m = 3
            while m < min(130, n - i) and raw[j + m] == raw[i + m]:
                m += 1
            if m > best[i][0]:
                best[i] = (m, i - j)
                if m == 130:
                    break
        index.setdefault(k, []).append(i)
    cost, step = [0] * (n + 1), [None] * n
    for i in range(n - 1, -1, -1):
        c, s = min((1 + k + cost[i + k], ('l', k)) for k in range(1, min(127, n - i) + 1))
        for m in range(3, best[i][0] + 1):
            if 3 + cost[i + m] < c:
                c, s = 3 + cost[i + m], ('m', m)
        cost[i], step[i] = c, s
    out, i = bytearray(), 0
    while i < n:
        kind, k = step[i]
        if kind == 'l':
            out.append(k); out += raw[i:i + k]
        else:
            out += bytes((128 | (k - 3),)) + struct.pack('<H', best[i][1])
        i += k
    return bytes(out) + b'\0'


def unpack(data):
    out, i = bytearray(), 0
    while data[i]:
        c = data[i]; i += 1
        if c < 128:
            out += data[i:i + c]; i += c
        else:
            d, = struct.unpack_from('<H', data, i); i += 2
            for _ in range(c - 125):
                out.append(out[-d])
    assert i == len(data) - 1
    return bytes(out)


def once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old)
    return text.replace(old, new, 1)


def assemble(e2):
    """bv.assemble with the shorter parse, the extra source and the extra entry branches."""
    volume = bv.volume
    _, receipt = volume.build(e2)
    source = (volume.HERE / 'volume_overlay.s').read_text(encoding='utf-8')
    raw = e2[BITMAP - BASE:BITMAP_END - BASE]
    packed = pack_optimal(raw)
    assert unpack(packed) == raw
    own_src = (HERE.parent / 'ownprotocol/build_ownprotocol.py').read_text(encoding='utf-8')
    arm = own_src[own_src.index("'''decode_run:") + 3:own_src.index("''' + source[end:]")]
    source = source[:source.index('decode_run:')] + arm + source[source.index('decode_done:'):]
    # The volume buttons re-issue a sounding tone: keep its pitch.
    source = once(source, '    ldr r1, =1321\n', '    ldr r1, =own_tone\n    ldr r1, [r1, #12]\n')
    source = once(source, 'volume_state:\n.word 6,', f'volume_state:\n.word {VOLUME},')
    table, = struct.unpack_from('<I', e2, 0x800609D8 - BASE)
    labels = struct.unpack_from('<4I', e2, table - BASE)
    constants = '\n'.join(f'.equ {n}_LABEL, {a}' for n, a in zip(('BASE', 'DIRECT', 'AUTO', 'READY'), labels))
    extra = (bv.HERE / 'vprofiles.s').read_text(encoding='utf-8-sig')
    extra = once(extra, '    push {r0-r4, lr}\n    bl 0x80010754\n',
                 '    push {r0-r4, lr}\n    bl 0x80010754\n    bl own_sort\n')
    data = ('own_tone:\n.word -1, -1, -1, 1321, 0\nown_limits:\n.word ' + ', '.join(str(10 * x) for x in LIMITS)
            + '\nown_freqs:\n.word ' + ', '.join(map(str, FREQS)) + '\n')
    extra = once(extra, '\n.ltorg\n', '\n' + (HERE / 'bandtones.s').read_text(encoding='utf-8') + '\n.ltorg\n')
    extra = once(extra, 'own_hist:\n', data + 'own_hist:\n')
    entries = ''.join(f'b own_{n}\n' for n in ('auto', 'cycle', 'label', 'case2', 'classify', 'post_apply',
                                              'freq', 'resist', 'retune', 'cal', 'default'))
    source = once(source, 'b get_bitmap\n', 'b get_bitmap\n' + entries)
    source = source.replace('\n.ltorg', '\n' + extra + '\n.ltorg', 1)
    text = f'.equ PACKED_SIZE, {len(packed)}\n.equ SETTLE, {SETTLE}\n{constants}\n{source}'
    ks = Ks(KS_ARCH_ARM, KS_MODE_ARM)
    program = ks.asm(text, BITMAP, as_bytes=True)[0]
    if len(program) + len(packed) > len(raw):
        raise ValueError(f'Overlay exceeds reclaimed region: {len(program)} + {len(packed)} > {len(raw)}')
    tail = '\n.align 2\n.word 0x5eedf00d\n' + ''.join(f'.word {n}\n' for n in NAMES)
    probe = ks.asm(text + tail, BITMAP, as_bytes=True)[0]
    at = probe.rfind(struct.pack('<I', 0x5EEDF00D))
    assert at >= len(program) - 4 and probe[:len(program)] == program, 'symbol probe moved code'
    symbols = dict(zip(NAMES, struct.unpack_from(f'<{len(NAMES)}I', probe, at + 4)))
    assert all(BITMAP <= v < BITMAP + len(program) for v in symbols.values()), symbols
    return program, packed, raw, symbols, receipt


SCALE = 0x8005CBC0      # freed by the removed in-place rewrite of the display callback
STORE = 0x80005AC4      # tail of the main-meter sample routine
SCALE_SRC = '''
    push {{r4, lr}}
    ldr r4, [pc, #{gui}]
    ldr r1, [r4, #12]
    cmp r1, #3
    ldreq r1, [pc, #{factor}]
    bleq 0x80063180
    ldrb r1, [r4, #1]
    cmp r1, #1
    popne {{r4, pc}}
    ldr r1, [r4, #16]
    bl 0x80062d90
    ldr r1, [pc, #{floor}]
    cmp r0, r1
    movlt r0, #0
    pop {{r4, pc}}
'''
STORE_SRC = '''
    ldr r0, [sp, #4]
    ldr ip, [pc, #{imin}]
    cmp ip, r0
    movgt r0, #0
    bl {scale}
    ldr r1, [sp]
    ldr r2, [pc, #{vmin}]
    cmp r1, r2
    movlt r1, #0
    ldr r2, [pc, #{obj}]
    str r1, [r2, #8]
    str r0, [r2, #12]
    add sp, sp, #12
    pop {{pc}}
'''


def build(e2):
    saved = bv.assemble, dict(bv.ENTRY), set(bv.ALLOWED_EXTERNAL)
    try:
        assert sha(bv.build(e2)[0]) == BETA6_SHA, 'beta.6 is not reproduced'
        bv.assemble = assemble
        bv.ENTRY.update(ENTRY); bv.ALLOWED_EXTERNAL |= ALLOWED
        image, receipt = bv.build(e2)
    finally:
        bv.assemble = saved[0]; bv.ENTRY.clear(); bv.ENTRY.update(saved[1])
        bv.ALLOWED_EXTERNAL.clear(); bv.ALLOWED_EXTERNAL.update(saved[2])
    out, br, ks = bytearray(image), bv.volume.branch, Ks(KS_ARCH_ARM, KS_MODE_ARM)

    def replace(addr, old, new):
        o = addr - BASE
        if len(old) != len(new) or bytes(out[o:o + len(old)]) != old:
            raise ValueError(f'Preimage mismatch at {addr:#x}')
        out[o:o + len(old)] = new
        receipt['edits'].append(dict(address=hex(addr), bytes=len(new), before=old.hex() if len(old) <= 8 else sha(old),
                                     after=new.hex() if len(new) <= 8 else sha(new)))

    def word(addr, old, new):
        replace(addr, struct.pack('<I', old), struct.pack('<I', new))

    def lit(at, target, value):
        assert struct.unpack_from('<I', out, target - BASE)[0] == value
        return target - at - 8

    def code(addr, end, digest, src):
        old = bytes(out[addr - BASE:end - BASE])
        assert sha(old) == digest, (hex(addr), sha(old))
        new = ks.asm(src, addr, as_bytes=True)[0]
        assert len(new) <= len(old), (hex(addr), len(new), len(old))
        replace(addr, old, new + struct.pack('<I', 0xE1A00000) * ((len(old) - len(new)) // 4))

    # Sound hooks.
    word(0x80006E80, br(0x80006E80, 0x80060958, True), br(0x80006E80, BITMAP + ENTRY['freq'], True))
    word(0x80060C78, 0x1A00000D, (br(0x80060C78, BITMAP + ENTRY['resist']) & 0x0FFFFFFF) | 0x10000000)
    word(0x80060CA0, 0x1A000003, (br(0x80060CA0, BITMAP + ENTRY['retune']) & 0x0FFFFFFF) | 0x10000000)
    # Diode test starts with Highspeed on (mode button and mode selector).
    for site in (0x8000D0E8, 0x800450E8):
        word(site, br(site, 0x8000299C, True), br(site, BITMAP + ENTRY['default'], True))
    # Calibration register writes always address the main meter.
    word(0x80004FB4, br(0x80004FB4, 0x80004F20), br(0x80004FB4, BITMAP + ENTRY['cal']))
    word(0x80004FC0, br(0x80004FC0, 0x80004F20), br(0x80004FC0, BITMAP + ENTRY['cal']))
    # Range factor and zero offset: once per sample, before the single store.
    word(0x8005CBBC, 0xE3500001, br(0x8005CBBC, 0x8005CBFC))
    code(SCALE, 0x8005CBFC, SCALE_OLD, SCALE_SRC.format(
        gui=lit(SCALE + 4, 0x8005CEB4, 0x805ABEC0), factor=lit(SCALE + 16, 0x8005CEC0, 0x40933333),
        floor=lit(SCALE + 44, 0x8005CEBC, 0x3951B717)))
    code(STORE, 0x80005AFC, STORE_OLD, STORE_SRC.format(
        imin=lit(STORE + 4, 0x80005B04, 0x399D4952), vmin=lit(STORE + 24, 0x80005B08, 0x3DCCCCCD),
        obj=lit(STORE + 36, 0x80005B00, 0x805AC714), scale=SCALE))
    image = bytes(out)
    receipt.update(schema='ys4470.bandtones.v1', beta6_application_sha256=BETA6_SHA, application_sha256=sha(image),
                   band_upper_limits_ohm_or_mV=LIMITS, band_frequencies_hz=FREQS,
                   defaults=dict(beta_diode='v2', diode_volume_percent=10 * VOLUME, highspeed_on_diode_entry=True))
    return image, receipt


SCALE_OLD = '1d8f0723dcaecc381f25045e6857a893a6d1efcdb2bc298c95ac7d84d413a786'
STORE_OLD = '300a5a92aba53485e3b705e5705c16aa834ffa99efef908740cfc8acee0eaf9e'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    original = (ROOT / 'original-firmware/V3.8/f1c100s.bin').read_bytes()
    image, receipt = build(bv.reproduce(original)[0]['profiles-E2'])
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / 'ys4470-e2-beta7-OFFLINE.bin').write_bytes(image)
    (a.out / 'build-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: receipt[k] for k in ('application_sha256', 'overlay_bytes', 'packed_bytes', 'bitmap_bytes',
                                              'external_branch_targets')}, indent=2))


if __name__ == '__main__':
    main()
