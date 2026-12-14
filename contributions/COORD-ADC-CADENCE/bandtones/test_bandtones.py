"""beta.7 checks on ARM926 emulation: main-current/mAh path, calibration target, band pitches, resistance beeps, PWM.
UART timing and conversions are synthetic. No device I/O; nothing here is a physical time or accuracy claim.

    python contributions/COORD-ADC-CADENCE/bandtones/test_bandtones.py
"""
import json, random, struct, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / 'vprofiles')]
import build_bandtones as bb
import test_vprofiles as tv
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, arm_const as A

trace, volume_test, bv = tv.trace, tv.volume_test, bb.bv
BASE = bb.BASE
OBJ, GUI, DEV, HOLD = 0x805AC714, 0x805ABEC0, 0x805AAE8A, 0x805AB934
f2u = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
u2f = lambda u: struct.unpack('<f', struct.pack('<I', u))[0]
rf = lambda x: u2f(f2u(x))
REGS = [getattr(A, f'UC_ARM_REG_R{i}') for i in range(13)]


# ---------------------------------------------------------------- main meter
class Emu:
    def __init__(self, img):
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_ARM); u.ctl_set_cpu_model(A.UC_CPU_ARM_926)
        u.mem_map(0x7FFF0000, 0x2100000); u.mem_write(BASE, img[:0x805AAFE0 - BASE])
        self.stubs = {}; u.hook_add(UC_HOOK_CODE, self.code)
    def code(self, u, a, size, _):
        if a == trace.END: u.emu_stop(); return
        fn = self.stubs.get(a)
        if fn:
            r = fn(self)
            if r == 'stop': u.emu_stop(); return
            if r is not None: u.reg_write(REGS[0], r)
            u.reg_write(A.UC_ARM_REG_PC, u.reg_read(A.UC_ARM_REG_LR))
    def r(self, n): return self.u.reg_read(REGS[n])
    def w(self, a, v): self.u.mem_write(a, struct.pack('<I', v & 0xFFFFFFFF))
    def rd(self, a): return struct.unpack('<I', self.u.mem_read(a, 4))[0]
    def run(self, a, stubs=None, **regs):
        self.stubs = stubs or {}
        for i, q in enumerate(REGS): self.u.reg_write(q, 0xA5A50000 + i)
        for k, v in regs.items(): self.u.reg_write(REGS[int(k[1:])], v)
        self.u.reg_write(A.UC_ARM_REG_CPSR, 0x13); self.u.reg_write(A.UC_ARM_REG_SP, trace.SP)
        self.u.reg_write(A.UC_ARM_REG_LR, trace.END)
        self.u.emu_start(a, 0, count=200000)

    def sample(self, v, i):
        def rd(e): e.w(e.r(0), v); e.w(e.r(1), i)
        self.run(0x80005A8C, {0x800066E8: rd})
        assert self.u.reg_read(A.UC_ARM_REG_SP) == trace.SP and self.r(4) == 0xA5A50004
    def display(self): self.run(0x8005CBA4, {0x8005E460: lambda e: 'stop'})
    def second(self): self.run(0x80002804)
    def gui(self, flag, off, rng): self.w(GUI, flag << 8); self.w(GUI + 16, off); self.w(GUI + 12, rng)


def expect(v, i, flag, off, rng):
    i = 0.0 if i < u2f(0x399D4952) else i
    if rng == 3: i = rf(i * u2f(0x40933333))
    if flag == 1:
        i = rf(i + off)
        if i < u2f(0x3951B717): i = 0.0
    return f2u(0.0 if v < u2f(0x3DCCCCCD) else v), f2u(i)


def meter(old, new):
    rnd, n = random.Random(7), 0
    a, b = Emu(new), Emu(old)
    cases = [(5.0, 1.0, f, o, r) for f, o in ((0, 0.0), (1, -0.05)) for r in range(5)]
    cases += [(rnd.uniform(0, 41), rnd.choice((rnd.uniform(0, 8), rnd.uniform(0, 0.12), rnd.uniform(0, 0.0006))),
               rnd.randrange(2), -rnd.uniform(0, 0.1), rnd.randrange(5)) for _ in range(400)]
    for v, i, f, o, r in cases:
        v, i, o = rf(v), rf(i), rf(o)
        want = expect(v, i, f, o, r)
        a.w(HOLD, 0); a.gui(f, f2u(o), r); a.sample(f2u(v), f2u(i))
        got = []
        for _ in range(3):                       # repeated callbacks without a new sample change nothing
            got.append((a.rd(OBJ + 8), a.rd(OBJ + 12))); a.display()
        assert got == [want] * 3, (v, i, f, o, r, got, want)
        if r != 3 and f == 0:                    # ordinary ranges: bit-identical to the old firmware
            b.w(HOLD, 0); b.gui(f, f2u(o), r); b.sample(f2u(v), f2u(i)); b.display()
            assert (b.rd(OBJ + 8), b.rd(OBJ + 12)) == want
        n += 1

    def hour(img, rng, after_sample, raw, flag=0, off=0.0):
        e = Emu(img); e.gui(flag, f2u(off), rng)
        for _ in range(3600):
            if after_sample: e.display(); e.sample(f2u(5.0), f2u(raw))
            else: e.sample(f2u(5.0), f2u(raw)); e.display()
            e.second()
        return u2f(e.rd(OBJ + 16))
    raw3 = 1.0 / 4.6
    mah = dict(old_range3_sample_last=hour(old, 3, 1, raw3), old_range3_display_last=hour(old, 3, 0, raw3),
               new_range3_sample_last=hour(new, 3, 1, raw3), new_range3_display_last=hour(new, 3, 0, raw3),
               new_range0=hour(new, 0, 1, 1.0), new_zeroed_50mA=hour(new, 0, 1, 1.05, 1, -0.05))
    assert all(abs(x - 1000) < 0.5 for k, x in mah.items() if k.startswith('new')), mah
    assert abs(mah['old_range3_sample_last'] - 1000 / 4.6) < 0.5

    # Zero buttons, then a range change: the offset is in real amperes.
    for handler, pre in ((0x8000D3C4, 0), (0x8005A4CC, 1)):
        e = Emu(new); e.gui(0, 0, 3); e.sample(f2u(5.0), f2u(0.01))
        stop = {0x80033A5C: lambda e: 0, 0x80034B04: lambda e: 0, 0x8003752C: lambda e: pre, 0x80006E4C: lambda e: 'stop'}
        e.run(handler, stop)
        e.sample(f2u(5.0), f2u(0.01)); e.display(); assert e.rd(OBJ + 12) == 0
        e.w(GUI + 12, 0); e.sample(f2u(5.0), f2u(1.046)); e.display()
        assert abs(u2f(e.rd(OBJ + 12)) - 1.0) < 1e-5

    # Scope screen: the sampled trace now carries the range factor.
    scope = {}
    for name, img in (('old', old), ('new', new)):
        e = Emu(img); e.gui(0, 0, 3); e.sample(f2u(5.0), f2u(raw3)); e.w(0x805ABF34 + 4, 5)
        e.run(0x8005D564, {0x8005D5B8: lambda e: 'stop'}); scope[name] = e.rd(0x80D47068 + 20)
    assert scope['old'] == 217 and scope['new'] in (999, 1000), scope   # truncated to mA

    # Calibration register: always the main meter (0x82), whichever device was addressed last.
    target = {}
    for name, img in (('old', old), ('new', new)):
        target[name] = []
        for entry in (0x80004FB0, 0x80004FBC):
            for dev in (0x80, 0x82):
                e = Emu(img); e.u.mem_write(DEV, bytes([dev])); w = []
                e.run(entry, {0x800051B0: lambda e: w.append((e.u.mem_read(0x805ABBA9, 1)[0], e.r(0) & 255,
                                                              bytes(e.u.mem_read(e.r(2), 2)).hex())) or 0})
                target[name] += w
    assert target['new'] == [(0x82, 5, '022e')] * 2 + [(0x82, 5, '0a00')] * 2, target
    assert target['old'][0][0] == 0x80
    return dict(cases=n, mAh_after_one_hour_at_1A=mah, scope_mA_at_1A=scope, calibration_target=target)


# ---------------------------------------------------------------- tones
class VM(tv.VM):
    """Adds the range byte to replies and can run the resistance screen state."""
    sel = 0
    def code(self, u, a, size, _):
        msg = bytes(u.mem_read(u.reg_read(REGS[0]), u.reg_read(REGS[1]))) if a == 0x80005E84 else b''
        if msg in (b'\x60', b'\x5e'):           # normal poll / fast-ohm poll: same 5-byte reply with the echoed header
            self.wire.append((self.now, msg.hex())); self.tx.append(self.now)
            start = self.now + self.reply_delay; r = self.raw(start)
            r, s = r if isinstance(r, tuple) else (r, 0)
            for k, b in enumerate(msg + (r & 0xFFFFFF).to_bytes(3, 'little') + bytes([s])):
                self.pending.append((start + k, self.sequence, b, len(self.tx))); self.sequence += 1
            self.pending.sort(); self.ret(); return
        super().code(u, a, size, _)
    def tones(self):
        return [(e['t'], e['args'][1] if e['args'][2] else 0) for e in self.events if e['kind'] == 'sound_control']


def vm(image, receipt, init, profile, wave, resistance=False):
    first = receipt['symbols'].get('own_tone', receipt['symbols']['own_hist'])
    VM.state = (int(first, 16), int(receipt['symbols']['own_state'], 16) + 4)
    m = VM(image, profile, 1, 'stable-low', init=init); m.wave = wave
    m.wr(trace.TIMER + 8, 0x8005D048)
    if resistance:
        m.u.mem_write(trace.UI, bytes([1])); m.u.mem_write(trace.UI + 7, b'\x0c'); m.wr(trace.CTRL + 8, 12)
    return m


def step(*points):
    def f(t):
        v = points[0][1]
        for at, x in points:
            if t >= at: v = x
        return v
    return f


def band(x): return next((k for k, l in enumerate(bb.LIMITS) if x < l), len(bb.LIMITS))


def diode(old, old_rec, new, new_rec, init):
    F, out = bb.FREQS, {}
    # Held values: pitch per band; <100 sustained, otherwise one beep; OL silent.
    for p in (2, 4):
        for mv in (0, 20, 49, 50, 75, 99, 100, 250, 299, 300, 600, 699, 700, 850, 999, 1000, 1800, 3000, 5000):
            m = vm(new, new_rec, init, p, step((0, 6000), (200, mv))); m.run(700)
            t = m.tones(); on = [x for x in t if x[1]]
            assert on and all(x[1] == F[band(mv)] for x in on), (p, mv, t)
            assert (t[-1][1] != 0) == (mv < 100) and len(on) == 1, (p, mv, t)
            out[f'v{p}:{mv}mV'] = t
    # Short behaviour keeps its timing exactly (only the pitch differs).
    for p in (2, 4):
        for w in (step((0, 6000), (200, 0)), step((0, 6000), (200, 0), (400, 6000), (500, 0)), tv.exp_wave(2000, 0, 0.5),
                  tv.exp_wave(2000, 0, 0.7), step((0, 6000), (200, 600), (400, 6000))):
            rows = []
            for img, rec in ((old, old_rec), (new, new_rec)):
                m = vm(img, rec, init, p, w); m.run(700)
                # drop pure re-tunes: an 'on' while already on
                r, state = [], 0
                for t, hz in m.tones():
                    if bool(hz) != bool(state): r.append((t, bool(hz)))
                    state = hz
                rows.append(r)
            assert rows[0][0] == rows[1][0], (p, rows)
            assert rows[0][-1][1] == rows[1][-1][1], (p, rows)
    # A held tone follows the value; small noise around an edge does not warble.
    m = vm(new, new_rec, init, 2, step((0, 6000), (200, 20), (350, 80), (500, 20))); m.run(700)
    assert [x[1] for x in m.tones()] == [F[0], F[1], F[0]], m.tones()
    m = vm(new, new_rec, init, 2, lambda t: 6000 if t < 200 else (49, 51)[(t // 7) % 2]); m.run(900)
    assert len(m.tones()) == 1, m.tones()
    # Part changed without opening the probes: beeps again in the new band.
    m = vm(new, new_rec, init, 2, step((0, 6000), (200, 600), (450, 1800))); m.run(800)
    assert [x[1] for x in m.tones() if x[1]] == [F[3], F[4]], m.tones()
    return out


def resistance(old, old_rec, new, new_rec, init):
    F, out, OL = bb.FREQS, {}, (0x7FFFFF, 0)
    # (raw, range) as displayed: 0 -> x.x ohm, 1 -> x.xxx k, 2 -> xx.xx k, 3 -> xxx.x k, 4 -> x.xxx M, 5 -> xx.xx M
    parts = {'0.0': (0, 0, 0), '10.0': (100, 0, 10), '49.9': (499, 0, 49.9), '50.0': (500, 0, 50), '99.9': (999, 0, 99.9),
             '100.0': (1000, 0, 100), '299.9': (2999, 0, 299.9), '300.0': (3000, 0, 300), '0.470k': (470, 1, 470),
             '0.999k': (999, 1, 999), '1.000k': (1000, 1, 1000), '4.700k': (4700, 1, 4700), '10.00k': (1000, 2, 1e4),
             '47.00k': (4700, 2, 47e3), '100.0k': (1000, 3, 1e5), '470.0k': (4700, 3, 47e4), '1.000M': (1000, 4, 1e6),
             '0.010M': (10, 4, 1e4), '47.00M': (4700, 5, 47e6), '-0.2': (-2, 0, 0)}
    for name, (raw, sel, ohm) in parts.items():
        m = vm(new, new_rec, init, 2, step((0, OL), (200, (raw, sel)), (900, OL), (1000, (raw, sel))), True); m.run(1500)
        t = m.tones(); on = [x for x in t if x[1]]
        assert m.tx and [x[1] for x in on] == [F[band(ohm)]] * 2 and on[0][0] >= 200 and on[1][0] >= 1000, (name, t)
        assert t[-1][1] == 0 and len(t) == 4, (name, t)
        out[name] = t
        m = vm(old, old_rec, init, 2, step((0, OL), (200, (raw, sel))), True); m.run(700); assert not m.tones()
    # Highspeed + manual range (config 0x22): raw / 27.977 ohm.
    for ohm in (10, 48, 60, 250, 900, 4700, 47000, 58900, 59500):
        m = vm(new, new_rec, init, 2, step((0, OL), (200, (round(ohm * 27.977), 0))), True)
        m.u.mem_write(trace.UI + 7, b'\x22'); m.wr(trace.CTRL + 8, 0x22); m.run(900)
        on = [x[1] for x in m.tones() if x[1]]
        assert on == ([F[band(ohm)]] if ohm < 59008 else []), (ohm, on); out[f'fast:{ohm}'] = m.tones()
    # Noise at an edge, a one-reading autorange glitch, sound setting off, other screens: no extra beeps.
    m = vm(new, new_rec, init, 2, lambda t: OL if t < 200 else ((495, 505)[(t // 60) % 2], 0), True); m.run(1500)
    assert len([x for x in m.tones() if x[1]]) == 1, m.tones()
    m = vm(new, new_rec, init, 2, step((0, OL), (200, (100, 0))), True); m.wr(0x805AC770 + 16, 0); m.run(700); assert not m.tones()
    for addr, val in ((trace.TIMER + 8, 0x8005CBA4), (trace.TIMER + 20, 1), (0x805ABEB8, 0), (trace.CTRL + 8, 15)):
        m = vm(new, new_rec, init, 2, step((0, OL), (200, (100, 0))), True)
        m.wr(0x805AC714 + 28, 100); m.wr(addr, val)
        for k in (0, 1, 200): m.wr(0x805ABBC8, 5000 + k); hook(m)
        assert not m.tones(), hex(addr)
    m = vm(new, new_rec, init, 2, step((0, OL)), True); m.wr(0x805AC714 + 28, 100); m.wr(0x805AC714 + 32, 0)
    for t in (5000, 5059): m.wr(0x805ABBC8, t); hook(m); assert not m.tones()
    m.wr(0x805ABBC8, 5060); hook(m); assert [x[1] for x in m.tones()] == [F[0]]
    return out


def hook(m):
    """Run the publication hook 0x80060c70 alone and check that it keeps every register."""
    u, seen = m.u, []
    for i, q in enumerate(REGS): u.reg_write(q, 0x5A000000 + i)
    u.reg_write(A.UC_ARM_REG_CPSR, 0x13); u.reg_write(A.UC_ARM_REG_SP, trace.SP); u.reg_write(A.UC_ARM_REG_LR, trace.END)
    u.emu_start(0x80060C70, 0x80004518, count=20000)
    assert u.reg_read(A.UC_ARM_REG_PC) == 0x80004518 and u.reg_read(A.UC_ARM_REG_SP) == trace.SP
    assert [u.reg_read(q) for q in REGS] == [0x5A000000 + i for i in range(13)]


def pwm(new):
    """Original 0x800060d0 + 0x80042d40 with PWM registers as memory: the programmed frequency."""
    out = {}
    for hz in bb.FREQS + (1321, 2000, 3110):
        e = Emu(new); e.u.mem_map(0x01C20000, 0x10000)
        e.run(0x800060D0, {0x8000302C: lambda e: 0}, r0=0, r1=hz, r2=f2u(5.5), r3=1)
        assert e.u.reg_read(A.UC_ARM_REG_PC) == trace.END
        ctrl, per = e.rd(0x01C21000), e.rd(0x01C21004)
        div = {0: 120, 1: 180, 2: 240, 3: 360, 4: 480, 8: 12000, 9: 24000, 10: 36000, 11: 48000, 12: 72000, 15: 1}[ctrl & 15]
        got = 24e6 / div / ((per >> 16) + 1); duty = (per & 0xFFFF) / ((per >> 16) + 1)
        out[hz] = dict(ctrl=hex(ctrl), period=hex(per), hz=round(got, 1), duty=round(duty, 4))
        assert abs(got / hz - 1) < 0.01 and abs(duty - 0.055) < 0.005, out[hz]
    return out


def defaults(old, new, rec):
    """Both original mode-selection routines with the widget/queue leaves recorded."""
    vol = int(rec['symbols']['volume_state'], 16)
    assert struct.unpack_from('<I', new, vol - BASE)[0] == 3 and new[0x80060A90 - BASE:0x80060A92 - BASE] == b'\2\2'
    app = volume_test.Replay(new, rec['overlay_bytes']); app.byte(volume_test.MODE, 3); app.byte(volume_test.MODE + 7, 14); app.create()
    assert [o['text'] for o in app.objects.values() if str(o.get('text')).endswith('%')] == ['30%']
    res, HSBTN = {}, 0x81000000
    leaves = (0x800028FC, 0x800339BC, 0x80034A50, 0x80034B04, 0x80040B4C, 0x80040B84, 0x80040B78, 0x8005F254, 0x80003D74,
              0x80032038, 0x80006E4C)
    for name, img in (('old', old), ('new', new)):
        for path, start, arg, want in (('button', 4, 0, 3), ('button', 3, 0, 4), ('button', 0, 0, 4), ('selector', 0, 3, 3),
                                       ('selector', 0, 0, 0), ('selector', 0, 1, 1), ('selector', 0, 2, 2), ('selector', 0, 4, 4)):
            for hs in (0, 1):
                e = Emu(img); paint, rec6778 = [], []
                for o in range(0x260, 0x310, 4): e.w(0x805AC098 + o, 0x81100000 + o)
                e.w(0x805AC098 + 0x2E8, HSBTN); e.w(0x805ABEB8, 0x81200000)
                e.u.mem_write(0x805ABEFC, bytes([start, 0, hs]))
                st = {a: (lambda e: 0) for a in leaves}
                st[0x8003A718] = lambda e: paint.append((e.r(0), e.r(1) & 0xFFFF)) or 0
                st[0x80006778] = lambda e: rec6778.append((e.r(0), e.r(1), e.r(2))) or 0
                e.run(0x8000CFD0 if path == 'button' else 0x80044E54, st, r0=arg)
                assert e.u.reg_read(A.UC_ARM_REG_PC) == trace.END and e.u.reg_read(A.UC_ARM_REG_SP) == trace.SP
                ui = bytes(e.u.mem_read(0x805ABEFC, 11)); assert ui[0] == want
                res[name, path, start, arg, hs] = (ui, [x for x in paint if x[0] != HSBTN], rec6778)
                lit = [x[1] for x in paint if x[0] == HSBTN]
                on = name == 'new' and want == 3
                assert ui[2] == (1 if on else hs) and len(lit) == int(on), (name, path, start, arg, hs, ui, lit)
                if on:   # same colour as the factory switch handler uses for 'on'
                    e2 = Emu(img); e2.run(0x80024CA4, r0=0xFA7700); assert lit[0] == e2.r(0) & 0xFFFF
    for k, v in res.items():
        if k[0] == 'new':
            o = res[('old',) + k[1:]]; assert (v[0][:2], v[0][3:], v[1:]) == (o[0][:2], o[0][3:], o[1:]), k
    return dict(volume_percent=30, beta_diode='v2', selection_runs=len(res))


def units(init):
    data = lambda a, n: init[a - 0x805AAAB4:a - 0x805AAAB4 + n]
    return data, struct.unpack('<7I', data(0x805AAE98 + 28 * 0x0C, 28))


def main():
    original = (ROOT / 'original-firmware/V3.8/f1c100s.bin').read_bytes()
    e2 = bv.reproduce(original)[0]['profiles-E2']
    old, old_rec = bv.build(e2); new, rec = bb.build(e2)
    assert bb.build(e2) == (new, rec)
    init = trace.restore_globals(original); trace.NAMES = tv.NAMES
    _, ptr = units(init)
    text = [original[p - BASE:p - BASE + 8].split(b'\0')[0].decode('utf-8') for p in ptr]
    scale = list(original[0x80063817 + 7 * 12 - BASE:0x80063817 + 7 * 13 - BASE])
    report = dict(application_sha256=bb.sha(new), beta6_sha256=bb.sha(old), physical_device_operations=0,
                  physical_time_units_established=False, resistance_units=text, resistance_decimals=scale)
    print('units', text, scale)
    assert scale[:6] == [1, 3, 2, 1, 3, 2]
    report['meter'] = meter(old, new); print('meter ok')
    report['pwm'] = pwm(new); print('pwm ok')
    report['font'] = volume_test.check_font(e2, new, rec); print('font ok')
    # The unchanged volume suite expects 1321 Hz: and 60 %: run it on a build with those two values.
    keep = bb.FREQS, bb.VOLUME; bb.FREQS, bb.VOLUME = (1321,) + keep[0][1:], 6
    try: report['controls'] = volume_test.check_controls(e2, *bb.build(e2)); print('controls ok')
    finally: bb.FREQS, bb.VOLUME = keep
    report['selection'] = tv.check_selection(new, rec); print('selection ok')
    report['defaults'] = defaults(old, new, rec); print('defaults ok')
    report['diode'] = diode(old, old_rec, new, rec, init); print('diode ok')
    report['resistance'] = resistance(old, old_rec, new, rec, init); print('resistance ok')
    (HERE / 'validation.json').write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('PASS', bb.sha(new)); print(json.dumps(report['meter'], indent=1)); print(json.dumps(report['pwm']))


if __name__ == '__main__':
    main()
