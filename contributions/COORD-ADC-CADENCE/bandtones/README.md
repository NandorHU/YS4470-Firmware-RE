# beta.7: value-band tones, diode defaults, main current / mAh correction

`build_bandtones.py --out out/beta7` rebuilds the pinned beta.6 image first, then produces `4bbe238926b32bd2fc0e73218b720ba00745e7280f7a8c1f68b0f8a6cf7b9fc2`.
`test_bandtones.py` writes `validation.json`. Tunables: `LIMITS`, `FREQS`, `SETTLE`, `VOLUME` in the builder.

| Address | Change |
|---|---|
| 0x80006e80 | gate pitch lookup -> own_freq (two diode callers and own_resist; others keep the factory table) |
| 0x80060c78 | non-diode reply -> own_resist (UI mode 1, config 0x0c / 0x22, meter timer active) |
| 0x80060ca0 | "no new tone" -> own_retune (held tone follows the band; new beep after a settled band change) |
| 0x8000d0e8, 0x800450e8 | mode selection -> own_default (Highspeed on for the diode test) |
| 0x80004fb4, 0x80004fc0 | INA calibration writes -> own_cal (select 0x82 first) |
| 0x80005ac4..0x80005afb | sample store: floor, correction, one store per word |
| 0x8005cbbc..0x8005cbfb | display callback no longer rewrites the current; freed words hold the correction |
| bitmap region | shorter LZ parse of the same stream format; volume start value 3 |

The zero offset is now in corrected amperes, so it stays valid across a range change, and it also applies on the scope
screen. The factory factor 4.6 is kept (2560/558 would be 4.588 if the part is an INA226; unproven).
Bands, pitches and 60-tick settling are design choices. Owner hardware report 2026-12-14: works well. Physical loudness, timing and current accuracy were not measured.
