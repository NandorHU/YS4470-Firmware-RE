"""beta.6 vs beta.7 in the beta.6 harness: everything except the tone events must be identical."""
import json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'vprofiles')]
import build_bandtones as bb
import test_vprofiles as tv
from test_vprofiles import bv, trace, ROOT


class VM(tv.VM):
    tone = None                                  # beta.7 own_tone state: exactly five words
    def memory(self, u, access, a, size, v, data):
        if self.tone and size == 4 and a % 4 == 0 and self.tone <= a < self.tone + 20: return
        super().memory(u, access, a, size, v, data)


def main():
    tv.VM = VM
    original = (ROOT / 'original-firmware/V3.8/f1c100s.bin').read_bytes()
    e2 = bv.reproduce(original)[0]['profiles-E2']
    b6, r6 = bv.build(e2); b7, r7 = bb.build(e2)
    init = trace.restore_globals(original); trace.NAMES = tv.NAMES
    kinds, differ, runs = Counter(), [], 0

    def pair(label, p, switch=None, ticks=300, **kw):
        nonlocal runs
        rows = []
        for img, rec in ((b6, r6), (b7, r7)):
            VM.tone = int(rec['symbols']['own_tone'], 16) if img is b7 else None
            m = tv.machine(img, rec, init, p, **kw)
            row = m.run(ticks, switch=switch) if switch else m.run(ticks)
            tv.no_overlap(row); rows.append((m, row))
        (ma, ra), (mb, rb) = rows
        quiet = [[x for x in tv.timeline(r) if x[1] != 'sound_control'] for r in (ra, rb)]
        assert quiet[0] == quiet[1], (label, next(((a, b) for a, b in zip(*quiet) if a != b), 'length'))
        assert ma.wire == mb.wire and ra['counts']['accepted'] == rb['counts']['accepted'], label
        kinds.update(x[1] for x in quiet[0]); runs += 1
        if ma.tone_on() != mb.tone_on(): differ.append(dict(case=label, beta6=ma.tone_on(), beta7=mb.tone_on()))
        return mb

    for p in range(5):
        for s in ('stable-low', 'open-contact', 'contact-open', 'short-contact', 'late', 'missing', 'wrong-header', 'truncated'):
            m = pair(f'{tv.NAMES[p]}/{s}', p, scenario=s, reply_delay=35 if s == 'late' else 1)
            if p in (2, 4): assert m.setup_payloads() == ['580a', '680a', '5900'], (p, s, m.setup_payloads())
    for a, b in ((1, 2), (2, 1), (2, 0), (4, 3), (1, 3), (3, 4), (0, 1), (2, 4), (4, 2)):
        pair(f'switch {tv.NAMES[a]}->{tv.NAMES[b]}', a, switch=(200, b), ticks=400, scenario='stable-low')
    waves = dict(short=tv.exp_wave(2000, 0, .5), short_linear=tv.lin_wave(2000, 0, 400), diode=tv.exp_wave(2000, 600, .5),
                 led=tv.exp_wave(2200, 1800, .5), schottky=tv.exp_wave(2000, 250, .5))
    for name, w in waves.items():
        for p in (1, 2, 3, 4): pair(f'{tv.NAMES[p]}/{name}', p, ticks=420, wave=w)
    blocked = 0
    for p in (1, 2, 3, 4):
        for addr, value in [(trace.CTRL, 1), (trace.CTRL + 1, 2), (trace.FSM + 0x34, 1), (trace.PROFILE + 1, 0),
                            (trace.UI, 4), (trace.UI + 7, 13), (trace.CTRL + 8, 13)]:
            m = tv.machine(b7, r7, init, p); m.u.mem_write(addr, bytes([value]))
            m.call(0x8001110c, 'auto_guard'); assert not m.tx and not m.queue; blocked += 1
    out = dict(beta6=tv.sha(b6), beta7=tv.sha(b7), paired_runs=runs, guard_cases=blocked, compared_events=dict(kinds),
               tone_start_differences=differ)
    (HERE / 'regression.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    print('PASS', out['beta7'], runs, blocked, dict(kinds)); print(len(differ))
    for d in differ: print(d)


if __name__ == '__main__': main()
