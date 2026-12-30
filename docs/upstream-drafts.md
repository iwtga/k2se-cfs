# Upstream issues

Posted 2026-12-19:
- gitstonelabs/creality-cfs-klipper#10: https://github.com/gitstonelabs/creality-cfs-klipper/issues/10
- TeskesLab/CrealityCFS#1: https://github.com/TeskesLab/CrealityCFS/issues/1

Follow-ups posted 2026-12-31 (firmware-level confirmation from box_cfs_nano.so + plaintext
auto_addr_wrapper.py; resolve 0x11/0x02 as a GET_RFID poll of an absent CFS Nano):
- gitstonelabs#10: https://github.com/gitstonelabs/creality-cfs-klipper/issues/10#issuecomment-8233229887
- TeskesLab#1: https://github.com/TeskesLab/CrealityCFS/issues/1#issuecomment-8233230465

Draft texts below are kept for reference (the posted versions link to this repo).

---

## 1. gitstonelabs/creality-cfs-klipper

**Title:** K2 SE (K1 platform) report: RS-485 with the Hi codes, not CAN; 0x0A b0/b1 = temperature/humidity; 0x0F polarity

Hi, a hardware report from a K2 SE with a CFS, stock firmware (printer 2.3.6.77, CFS 1.4.2).
Your CONTRIBUTING asks for K1/K2 reports and for help decoding GET_BOX_STATE, so here's both.

**Transport.** The K2 SE runs the K1 platform (Ingenic X2000, board `CR4CU220812S11`). Its CFS is on
`/dev/ttyS5` at 230400 over plain RS-485, using the same frame and CRC as your Hi captures and the same
function codes (0x03/04/05/08/0A/0D/0E/0F/10/11/14, A0–A3). I found nothing CAN-like, and
no remapped codes. That conflicts with the README line saying K1/K1C is a CAN build with remapped codes,
and agrees with docs/protocol.md.

**0x0A b0/b1.** These are temperature (°C) and relative humidity (%). Over 14,585 replies b0 stays
25–29 and b1 46–61, drifting slowly. Your observed words read the same way: `1a20` = 26 °C/32 %,
`1b26` = 27/38, `1c24` = 28/36, `1d21` = 29/33. On CFS fw 1.4.2 the reply is already 6 bytes, and b4 equals
the slot the load sequence used (A = 1, B = 2).

**0x0F.** Creality's firmware logs `communication_tighten_up_enable 1 ENABLE!!!` before every `0F 00`
and `DISABLE!!!` before every `0F 01`. The firmware's own G-code name is `BOX_TIGHTEN_UP_ENABLE`, so this
looks like tighten-up enable (00 = enable) rather than connection-motor control. TeskesLab and
tomaspakosta document it the same way.

**0x08 / 0x03.** With all four slots loaded, `0x08 [00]` returned `0x0F` 17 out of 17 times, so it's an active-high
presence mask. `0x03` returned 100 for every slot every time (RFID Hyper PLA). The host cache keeps
`remain_len: "100"` too, even after 40 h of printing, so stock 1.4.2 doesn't seem to count usage down.

**Spool tag record.** The host caches each tag as 40 ASCII characters in `tn_data.json`:
`date(5) vendor(4) batch(2) material(6) color(7) length(4) serial(6) reserved(6)`, e.g.
`AA825 0276 A2 101001 0FFFFFF 0330 000001 000000` = Hyper PLA, white, 330 m. That might help decode the
`0x02` payload.

**How I got this without a sniffer.** Creality's klippy.log records every request and reply on the bus.
I wrote a small stdlib-only tool that pairs them, checks the CRC (33,831 frames, 0 bad) and redacts
serials and unique ids. If it would help, I'm happy to contribute it under `tools/` (it's MIT-licensed, so it can go into your GPL-3.0 repo as-is) so other K1/K2
owners can send you data without any wiring.

Full write-up and summary table attached.

---

## 2. TeskesLab/CrealityCFS

**Title:** Data point: CFS fw 1.4.2 (on a K2 SE): 6-byte 0x0A layout and live log evidence

Static analysis of 1.1.3 and 1.5.2 is documented here, so here's live data from the version in between.

- `0x14` returns `142` + serial (22 bytes ASCII), as you describe.
- `0x0A` returns the **6-byte** layout on 1.4.2 (not the 4-byte 1.1.3 one). b0/b1 behave like
  temperature/humidity (25–29 °C, 46–61 %). b3 ∈ {0, 2}, which fits IDLE/PRINT. b4 ∈ {0, 1, 2} and matches
  the loaded slot as an **active-high** bit (A = 0x01, B = 0x02). Your doc describes the CONNECTIONS mask
  as active-low. Could the 1.4.2 / 1.5.2 polarity differ, or am I reading a different field?
- `0x0F`: Creality's host logs ENABLE before `0F 00` and DISABLE before `0F 01`, which agrees with your
  "0x00 = enable".
- `0x0E` / `0x10` stage 5: big-endian float32, negative and growing as filament feeds.
- `0x08` bank 0 with 4 spools loaded returns `0x0F` (17 out of 17): **active-high** on this unit.
- The host caches tags as 40 ASCII characters (`tn_data.json`), which matches your "40 raw bytes" for `0x02`:
  `date(5) vendor(4) batch(2) material(6) color(7) length(4) serial(6) reserved(6)`.
- The host also probes address `0x11` with func `0x02` (no payload, never answered on this setup).

Evidence comes from 33,831 request/reply pairs in the printer's own klippy.log, all CRC-valid. Write-up attached.

---

## 3. tomaspakosta/k1c-cfs-klipper (optional, project concluded)

Short comment: the K2 SE reports `hw_version: CR4CU220812S11`, the same identifier your K1C's firmware
uses, and its CFS uses the same codes and wire order you validated. Your client would likely work on a
K2 SE too. Mostly useful as a note for future readers.
