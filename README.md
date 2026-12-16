**This project has ended.** My YS-4470 failed while I was measuring DC voltage. I suspect the 64-pin measurement controller failed. The SDIC SD7501, SDIC SD7502 and HYCON HY12P65-L064 are possible candidates. I couldn’t confirm the original part or find a preprogrammed replacement. A blank chip would still need compatible firmware and calibration, so I’ve decided to stop development.

> [!WARNING]
> **We strongly recommend using a compatible galvanic USB isolator whenever you connect the YS-4470 to a PC.** This reduces the risk of ground loops through USB, though other connections can still create a shared ground.

<p align="center">
  <img src="assets/ys4470-banner.svg" alt="YS-4470 — Hear the difference." width="1200">
</p>

<p align="center">
  <a href="https://github.com/NandorHU/YS4470-Firmware-RE/releases/tag/installer-v2.0.0-beta.7"><img alt="Current release: beta.7" src="https://img.shields.io/badge/release-2.0.0--beta.7-4de3bd?style=flat-square"></a>
  <img alt="Windows: standalone installer" src="https://img.shields.io/badge/Windows-standalone_EXE-75baff?style=flat-square">
  <img alt="Hardware: owner tested" src="https://img.shields.io/badge/hardware-owner--tested-4de3bd?style=flat-square">
</p>

<p align="center">
  <a href="#tone-guide">Tone guide</a> · <a href="#install">Quick start</a> · <a href="#how-the-speed-up-works">How it works</a> · <a href="#validation-and-remaining-work">Validation</a> · <a href="#magyarul">Magyarul</a>
</p>

# YS-4470 firmware improvements

**Beta.7 lets you hear the difference between readings.** Lower values produce higher tones in both diode and resistance modes. This release also fixes how the meter applies current corrections when calculating mAh.

**[Download beta.7 for Windows x64 (.exe)](https://github.com/NandorHU/YS4470-Firmware-RE/releases/download/installer-v2.0.0-beta.7/YS4470-Installer-2.0.0-beta.7.exe)** · [Release notes, ZIP and checksums](https://github.com/NandorHU/YS4470-Firmware-RE/releases/tag/installer-v2.0.0-beta.7) · [Changelog](CHANGELOG.md)

> **Tested on a real YS-4470 on December 14, 2026.** The project owner reports that beta.7 works well. The earlier speed improvements brought near-instant diode response and sound in hands-on testing. The display may still be settling when you hear the first beep.

## Tone guide

| Mode | What you hear |
|---|---|
| Diode | A continuous tone below 100 mV and a single beep for higher readings, including LEDs. |
| Resistance | One beep on contact and another when the reading settles in a different band. |

For example, a **40 Ω** contact gives a high **2,640 Hz** beep. A **470 Ω** contact gives a lower **1,100 Hz** beep. Diode mode uses the same scale in millivolts.

<details>
<summary>All seven pitch bands</summary>

| Band starts at (mV or Ω) | Pitch |
|---:|---:|
| 0 | 2,640 Hz |
| 50 | 1,980 Hz |
| 100 | 1,485 Hz |
| 300 | 1,100 Hz |
| 1,000 | 825 Hz |
| 10,000 | 620 Hz |
| 100,000 | 465 Hz |

These are nominal thresholds. The firmware uses hysteresis to avoid repeated changes near a boundary. The table describes the tone mapping, not the measurement limits of each mode.

</details>

## Install

1. [Download the standalone Windows installer](https://github.com/NandorHU/YS4470-Firmware-RE/releases/download/installer-v2.0.0-beta.7/YS4470-Installer-2.0.0-beta.7.exe) and run it. The EXE includes the firmware for the **V3.8 E2** family. No separate firmware download or Python setup is needed.
2. Put one compatible YS-4470 in **FEL mode** and connect it with a USB data cable. Use **USB driver setup** only if detection fails.
3. Choose **Install**. The installer checks compatibility, confirms two matching backup reads, writes only guarded application sectors and verifies a full readback.
4. Keep your backup private. To roll back, choose **Restore from an automatic backup** in the installer.

Entering diode mode turns **Highspeed** on. The default profile is **Beta Diode v2** and the starting diode volume is **30%**.

## Current and mAh fix

Beta.7 applies the range-3 correction factor and zero offset once per sample. The main display, mAh counter and scope screen now use the same corrected current. Range calibration writes target the main meter at `0x82`.

[Beta.7 source and emulation tests](https://github.com/NandorHU/YS4470-Firmware-RE/tree/re/2026-12-10-meterfix-bandtones/contributions/COORD-ADC-CADENCE/bandtones) · [Project status](PROJECT-STATUS.md)

## How the speed-up works

Beta.7 builds on the fast diode profiles introduced in beta.6. The firmware requests the next measurement sooner and changes the measuring chip configuration. The F1C100s CPU clock stays unchanged.

| Profile | Behavior |
|---|---|
| v2 (default) | Faster polling, a fixed-range request and additional chip configuration |
| v4 | Adds a short early contact tone while the reading falls, then uses the trend to sustain or stop it |

The [beta.6 implementation](https://github.com/NandorHU/YS4470-Firmware-RE/tree/re/2026-11-20-diode-v2v4/contributions/COORD-ADC-CADENCE/vprofiles) sends `59 00` in place of `5a` and adds `68 0a`, derived from the factory Fast CONT command `68 07`. The fixed-range interpretation comes from observed firmware usage. The exact effect of each command inside the measuring chip remains unconfirmed.

## Validation and remaining work

The owner tested beta.7 on hardware. Current accuracy still needs comparison with a reference instrument. Contact-to-sound and contact-to-stable-display times also need separate measurements. This is an independent firmware project. See the [provenance notice](NOTICE.md) for scope and licensing.

The root 1.0 builder and older patch scripts are historical tools. Keep full-flash backups, calibration data and device logs private.

## Magyarul

**A projekt véget ért.** Egyenfeszültség mérése közben meghibásodott a YS-4470-em. Gyanúm szerint a 64 lábú mérővezérlő ment tönkre. Az SDIC SD7501, az SDIC SD7502 és a HYCON HY12P65-L064 is szóba jöhet. A pontos típust nem sikerült azonosítanom, és előre programozott cserealkatrészt sem találtam. Egy üres chiphez még megfelelő firmware és kalibrálás is kellene, ezért lezártam a fejlesztést.

**A beta.7 valódi YS-4470-en tesztelve jól működik.** A korábbi gyorsításnak köszönhetően a diódamérés reakciója és a hangjelzés közel azonnali. A kijelzett érték az első hang után még változhat.

- **Diódamérés és ellenállásmérés** közben minél kisebb az érték, annál magasabb a hang. Diódamérésnél 100 mV alatt folyamatos hangot hallasz, nagyobb értéknél egy csippanást. Ellenállásmérésnél érintkezéskor és tartós sávváltáskor csippan a műszer.
- **Diódamódba lépéskor** bekapcsol a Highspeed. Az alapbeállítás Beta Diode v2, a kezdő hangerő 30%.
- **Árammérés és mAh-számlálás** közben a főképernyő, a számláló és az oszcilloszkóp ugyanazt a korrigált áramértéket használja. A pontosság referenciaműszeres ellenőrzése még hátravan.

[Töltsd le a Windows-telepítőt](https://github.com/NandorHU/YS4470-Firmware-RE/releases/download/installer-v2.0.0-beta.7/YS4470-Installer-2.0.0-beta.7.exe) a V3.8 E2 firmware-családhoz. Indítsd el az EXE-t, állítsd a műszert **FEL módba**, csatlakoztasd USB-adatkábellel, majd válaszd az **Install** gombot. A firmware már benne van a telepítőben. Őrizd meg az automatikus mentést a visszaállításhoz.
