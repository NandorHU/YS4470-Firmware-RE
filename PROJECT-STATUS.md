# YS-4470 — project status

Updated December 14, 2026.

## Current release · [2.0.0-beta.7](https://github.com/NandorHU/YS4470-Firmware-RE/releases/tag/installer-v2.0.0-beta.7)

The project owner tested this build on a physical YS-4470 and reports that it works well. The [Windows installer](https://github.com/NandorHU/YS4470-Firmware-RE/releases/download/installer-v2.0.0-beta.7/YS4470-Installer-2.0.0-beta.7.exe) includes the V3.8 E2 firmware. See the [installation steps](README.md#install) and [tone guide](README.md#tone-guide).

- Seven pitch bands cover diode and resistance feedback. Highspeed turns on when entering diode mode. Defaults are v2 and 30% diode volume.
- The main meter receives the range calibration write. The range-3 factor and zero offset are applied once per sample, before display, mAh accumulation and scope rendering.
- Compare current readings against a reference instrument across range changes and check accumulated mAh over a timed load test. These checks remain open.

[Beta.7 builder and validation files](https://github.com/NandorHU/YS4470-Firmware-RE/tree/re/2026-12-10-meterfix-bandtones/contributions/COORD-ADC-CADENCE/bandtones)

Application SHA-256 (firmware application only)

`4bbe238926b32bd2fc0e73218b720ba00745e7280f7a8c1f68b0f8a6cf7b9fc2`

## Beta.6 speed improvements retained in beta.7

The project owner reported near-instant diode response and sound on hardware.

- ownprotocol-style polling reduces host-side waiting between requests.
- Diode configuration uses `59 00` in place of `5a`, interpreted from firmware usage as a fixed-range request replacing autorange.
- v2/v4 add measuring-chip configuration `68 0a`, derived from factory Fast CONT `68 07`. Its exact internal meaning is not documented. The F1C100s system clock is not increased.
- v4 adds an early contact tone and evaluates subsequent reading trends. Early sound and a stable displayed measurement are different events.
- Beta Diode selects v2 or v4; power-on defaults to v2.

Source and replay evidence: [diode v2/v4 branch](https://github.com/NandorHU/YS4470-Firmware-RE/tree/re/2026-11-20-diode-v2v4). The beta.6 release records ARM926 replays, simulated installation/update/restore and compiled Windows self-tests. Emulation does not establish the measuring chip's analog behavior.

## Remaining work

Measure contact-to-sound and contact-to-stable-display latency, verify diode and LED coverage, check analog accuracy and regress other modes. Isolate each configuration change's contribution. The observed speed-up does not establish new measurement ranges, improved accuracy or maximum hardware speed.

## Historical 1.0 evidence

Version 1.0 was installed and tested; its full 16 MiB readback matched the intended image. `evidence/physical-install-1.0.json` records that older installation. Root build scripts, patch manifests and earlier evidence retain their historical scope and do not describe the new beta's installation requirements.

Earlier investigated addresses include diode validity `0x80003a0c`, sound gate `0x80006e4c`, sound/watchdog state `0x805ac764`, and the earlier continuous-tone watchdog refresh `0x80060928`. Use firmware-specific source and hashes when interpreting them.
