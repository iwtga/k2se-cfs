# CFS on a Creality K2 SE: stock firmware observations (CFS fw 1.4.2)

Data from one K2 SE + one CFS, stock firmware, rooted from the touchscreen only.
Nothing was written to the printer. Source: 33,831 request/reply pairs extracted from
`klippy.log` (Aug–Dec 2026) with the decoder in this repo, plus Creality's own Klipper
extras as shipped on the printer. All frames passed the CRC and length checks.
Serials and MCU unique ids are redacted.

**Confidence:** *confirmed* = the firmware's own source or log names it, or it holds on
every frame; *strong* = consistent across many samples, but inferred; *observed* = seen,
meaning not settled.

## 1. Platform: the K2 SE is a K1-family machine

| | |
|---|---|
| Printer firmware | 2.3.6.77 |
| CFS firmware | 1.4.2 (from `0x14`, ASCII `142` + serial) |
| Mainboard | `hw_version: CR4CU220812S11` (same board family as the K1C in tomaspakosta/k1c-cfs-klipper) |
| SoC / OS | Ingenic X2000 (XBurst2, mipsel), Buildroot 2020.02.1, Linux 4.4.94 |
| CFS link | `[serial_485 serial485]` `serial: /dev/ttyS5`, `baud: 230400`: plain RS-485, **not CAN** |

**Confirmed:** a K1-platform machine talks to the CFS over RS-485 with the same frame
format and the same function codes as the Hi captures (`0x03`, `0x04`, `0x05`, `0x08`,
`0x0A`, `0x0D`, `0x0E`, `0x0F`, `0x10`, `0x11`, `0x14`, `0xA0`–`0xA3`). This contradicts
the claim that K1-family firmware is a CAN build with remapped codes.

Creality ships the CFS logic as `box_wrapper` and `box_cfs_nano` (Cython, mipsel),
`serial_485_wrapper` (Cython) and `auto_addr_wrapper.py`, which is **plain Python
source**. The addressing layer, frame format and CRC can be read directly from it.

## 2. Frame and CRC: confirmed

`F7 | addr | len | status | func | data | crc8`, with `len = len(data) + 3` and CRC-8 (poly
0x07, init 0) over `len..data`. This matches all three existing docs and holds on 33,831
frames from fw 1.4.2. Request status is `0xFF` for box commands and `0x00` for addressing
(`0xA0`–`0xA3`).

## 3. Function codes: evidence from fw 1.4.2

The firmware log line just before each request names the operation. Points in **bold**
help settle a disagreement between the existing docs.

| func | Request seen | Reply seen | Finding |
|---|---|---|---|
| `0x0A` | (none) | 6 bytes, e.g. `1b 36 00 02 01 00` | **Strong: b0 = temperature °C, b1 = RH %.** Over 14,585 samples b0 ranged 25–29 and b1 46–61, drifting slowly with time of day. The "opaque" values reported from the Hi (`1a20`, `1b26`, `1c24`, `1d21`) read the same way: 26 °C/32 %, 27/38, 28/36, 29/33. **Observed: fw 1.4.2 already returns the 6-byte layout** that was attributed only to 1.5.2. b3 ∈ {0, 2} (0 idle, 2 once a load completes: matches "operation state" with 2 = PRINT). b4 ∈ {0, 1, 2} and equals the slot loaded by the `0x10` sequence (slot A = 1, B = 2), i.e. **active-high** on this unit. b2 ∈ {0, 1, 2}, briefly non-zero around unloads. |
| `0x0F` | `00` / `01` | ACK | **Confirmed: `00` = tighten-up ENABLE, `01` = DISABLE.** Creality logs `communication_tighten_up_enable 1 ENABLE!!!` before every `0F 00` (3/3) and `... DISABLE!!!` before every `0F 01` (2/2). The firmware's G-code for it is `BOX_TIGHTEN_UP_ENABLE`. This agrees with TeskesLab and tomaspakosta, not with "connection motor control". |
| `0x0E` | `01` | 4 bytes | **Confirmed: big-endian float32**, negative, magnitude grows as filament feeds (e.g. `c7 27 da ae` = −42970.7). Firmware name `BOX_MEASURING_WHEEL`. While printing it advances about 130–160 units per 30 s. |
| `0x10` | `<slot> 05 00` (also `04 00`, `00 00`, `06 00`) | 4-byte float or ACK | **Confirmed:** stage `05` is polled every ~2 s and returns the same wheel float as `0x0E` (−497 → −2651 over one load). Firmware logs a countdown `timeout = 90, 88, …` while polling. |
| `0x11` | `<slot> 00`, then `<slot> 01` ~20 s later | ACK | **Strong:** `00` starts and `01` finishes a retract (`box_retrude_material` in the log), in that order. |
| `0x04` | `00 01` / `<slot> 00` | ACK | **Strong:** `00 01` is sent before a load while the box is in pre-loading mode 2, and `<slot> 00` after load stage 8. Matches "[0][1] feed/idle, [slot][0] per-slot print". |
| `0x0D` | `0f 01` | ACK | **Observed:** sent once on connect, right after the `0x14` version read. Matches the connect-time `[0x0F][0x01]` seen on the Hi. |
| `0x08` | `00` / `01` | `0f` / `00` | **Strong: bank `00` (material) is an active-high presence mask.** With all four slots loaded it returned `0x0F` 17 out of 17 times. This agrees with tomaspakosta's K1C result. Bank `01` returned `0x00`. |
| `0x03` | `0f` | `64 64 64 64` | **Strong: remaining % from the RFID cache, never decremented on this firmware.** It returned 100 for all four slots 1,453 out of 1,453 times. The host's `tn_data.json` also holds `remain_len: "100"` for each slot after 1 day 16 hours of printing. All four spools are RFID-tagged Hyper PLA. |
| `0x05` | (none) | `00` | Observed: only `00` seen. |
| `0x14` | (none) | 22 bytes ASCII | **Confirmed:** `142` + 19-char serial. The printer's About screen shows the CFS serial on its "SN" line as well. |

## 4. Bus behaviour and addresses

- **Auto-addressing** (`auto_addr_wrapper.py`): boxes `0x01`–`0x04`, broadcast `0xFE`
  (boxes), `0xFD` (closed-loop motors), `0xFC` (belt-tension motors), `0xFF` (all).
  On this firmware only the box table is active; the motor tables are commented out.
  Unique ids are saved as `#*# [auto_addr] mb_addr_table_uniids` in `printer.cfg`.
- In a steady state the host sends `0xA1 [FE FE]` to `0xFE` about once a second (no reply:
  every box is already addressed) plus `0xA2` online checks. Three missed replies mark a
  box offline. The interval goes to 10 s while printing.
- At boot it sends `0xA3` to `0x01`–`0x04` (only `0x01` exists here).
- **New: the host also sends func `0x02` with no payload to address `0x11`**, at startup
  and at other times (9 separate minutes over 6 days in these logs), with up to 5 retries
  and never a reply. `box_cfs_nano` contains a `CFS_NANO_ADDR_LIST`, so this is probably
  a probe for a different accessory ("CFS nano"?), not an RFID read.
- `0x0A` heartbeat every ~4 s when idle.

## 5. Spool RFID record and the host's cache

The host caches what the CFS reads from each spool's tag in
`/usr/data/creality/userdata/box/tn_data.json`, as `base_data.T<box>.vender[slot]` (sic).
Next to it are `remain_len`, `color_value` and `material_type`. Boxes with no CFS hold `"-1"`.
Each record is 40 ASCII characters, the same size as the "40 raw bytes" TeskesLab documents
for `0x02`:

```
AA825 0276   A2    101001   0FFFFFF 0330    000001 000000
date  vendor batch material color   length  serial reserved
```

- **Confirmed by four real tags** (Creality Hyper PLA, 1 kg): `material` = `101001`.
  `material_database.json` is keyed by the last 5 digits (`01001` = Hyper PLA), and the log
  prints `type: 01001`. `length` = `0330` m. `color` = `0` + RGB, checked against the physical spools
  (`FFFFFF` white, `000000` black, `FCE300` yellow, `6667AB` blue-violet). `vendor` = `0276` on every tag.
- `date`, `batch` and `serial` are labelled by position only. Every tag here has serial `000001`.
- No `0x02` request to the CFS (`0x01`) appears anywhere in 4 months of logs, but the cache is
  filled. So either tags are read on spool insertion through a path serial_485 doesn't log,
  or the read is older than the logs.
- `material_database.json` (20 materials) carries `printerIntName: "F016"`. That looks like the
  K2 SE's internal model code (the Hi is F018; `box.cfg` mentions F008).

Decoder: `cfs/rfid.py`.

## 6. Reproduce it on your own printer (no hardware needed)

```sh
scp root@<printer>:/usr/data/printer_data/logs/klippy.log* .
python3 -m cfs klippy.log* > cfs-summary.md    # redacts serials, unique ids and MACs
```

Reports from other K1-family printers or other CFS firmware versions would settle the
`0x08` polarity and the `0x0A` b4 mask question.
