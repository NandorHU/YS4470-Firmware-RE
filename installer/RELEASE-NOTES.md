# YS-4470 Windows installer 2.0.0-beta.7

Based on beta.6 (v2/v4). Owner hardware report 2026-12-14: works well on a real YS-4470 (qualitative; current accuracy was not measured against a reference).

- Tone pitch by value band in the diode test and in resistance mode: below 50 / 100 / 300 / 1000 / 10k / 100k / above
  (mV or ohm) = 2640 / 1980 / 1485 / 1100 / 825 / 620 / 465 Hz, with 1/16 hysteresis.
  Diode: held tone below 100 mV, one beep above, now also at 700 mV and more. Resistance: one beep per contact or new band.
- Defaults: Highspeed on when the diode test is entered, Beta Diode v2, diode volume 30 %.
- Main current: the range-3 factor (4.6) and the zero offset are applied once per sample, before the value is stored.
  The display callback no longer rewrites the shared value. mAh, display and scope screen use the same current.
- The range calibration register is always written to the main meter (0x82).

Application SHA-256 4bbe238926b32bd2fc0e73218b720ba00745e7280f7a8c1f68b0f8a6cf7b9fc2.
Installing beta.6 or the automatic backup restores previous firmware.
Safety chain unchanged: family check, two matching backups, application sectors only, full readback.
Validation: contributions/COORD-ADC-CADENCE/bandtones/validation.json (ARM926 emulation, synthetic timing).
