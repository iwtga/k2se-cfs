# CFS firmware components and control-API map (K2 SE, fw 2.3.6.77 / CFS 1.4.2)

This document names the CFS RS-485 functions that
[`findings-k2se-cfs-1.4.2.md`](findings-k2se-cfs-1.4.2.md) decoded from logs alone, by
cross-checking them against the symbol names inside Creality's own closed-source control
module. It also maps the CFS hardware into its firmware components.

**Method.** All names below come from read-only inspection (`strings`, `readelf`, `file`)
of three on-printer binaries. The binaries themselves are Creality's copyright and are **not**
redistributed here — only the function/field names and version metadata recovered from them,
which are facts about an interface. Nothing in this file contains a serial number, MAC,
Wi-Fi credential, or firmware image.

Binaries inspected (SHA-256 of the copies pulled from this printer, for provenance; the
images are not published):

| Path on printer | Role | SHA-256 |
|---|---|---|
| `…/klippy/extras/box_cfs_nano.cpython-38-mipsel-linux-gnu.so` | Klipper extra: the CFS control logic (Cython, stripped) | `322352e9…d18ea29` |
| `/usr/share/klipper/fw/cfs/cfs0_050_G32-cfs0_000_142.bin` | Main CFS board MCU firmware | `e40c9971…0e086439` |
| `/usr/share/klipper/fw/cfs_nano/cfs4_015_G31-cfs4_154_000.bin` | CFS Nano board MCU firmware | `4071812a…513b1d0f` |

## 1. Firmware component map

The CFS is **not** one processor. The host (Klipper on the X2000) talks over RS-485 to one or
more ARM Cortex-M boards, each running its own firmware:

| Component | MCU family | Internal version | Build date | Notes |
|---|---|---|---|---|
| **Main CFS board** (`cfs0…`) | ARM Cortex-M, flash @ `0x08000000`, initial SP `0x20006ee8` | `cfs0_000_142` (= "CFS 1.4.2"), product string `MF003 V%d.%d.%d` | **Apr 16 2026** | Carries the RFID/secure element. Firmware probes for a `fm15l013` secure encryption chip (a Fudan Microelectronics NFC/security part) and logs `hardware version: secure encryption chip fm15l013` vs `No secure encryption chip`. Drives the feeder and hub motors: strings `feeder reverse detooth slot_id:%d`, `hub reverse update [dir:%s, speed:%d]`. |
| **CFS Nano board** (`cfs4…`) | ARM Cortex-M, flash @ `0x08000000`, initial SP `0x200067c8` | `cfs4_154_000` | **Jul 21 2026** | Boots with `[I/MAIN] cfs nano start...`. Exposes a **CAN-bus** console (`canbus <get_sn> --get version&sn`), distinct from the main board's RS-485 link. Smaller image (85 KiB vs 171 KiB). |

This explains the two code dialects in the control module (section 2): every verb exists both
as `communication_<x>` and `communication_<x>_cfs_nano`, i.e. one path per board generation.

The `142` that `findings-…-1.4.2.md` recovered from the `0x14` reply is confirmed here as the
main board's firmware version `cfs0_000_142`.

## 2. RS-485 function codes → Creality's own names

Each row pairs a function code decoded from logs (left) with the matching verb in
`box_cfs_nano.so` (right). "Confirmed" = the vendor name unambiguously describes the decoded
behaviour; "Likely" = strong but not one-to-one.

| func | Decoded behaviour (logs) | Vendor verb in `box_cfs_nano.so` | Match |
|---|---|---|---|
| `0x14` | `142` + 19-char serial | `communication_get_version_sn` | Confirmed |
| RFID record | 40-char spool record | `communication_get_rfid` | Confirmed |
| `0x0A` | b0 = temp °C, b1 = RH % | `dry_and_humidity` (+ `key_dry_and_humidity_err`) | Confirmed |
| `0x0F` | `00` enable / `01` disable | `communication_tighten_up_enable` | Confirmed (matches G-code `BOX_TIGHTEN_UP_ENABLE`) |
| `0x0E` / `0x10` | big-endian float32 wheel counter | `communication_measuring_wheel` | Confirmed (matches `BOX_MEASURING_WHEEL`) |
| `0x11` | `<slot> 00` start, `<slot> 01` finish retract | `communication_retrude_process` / `box_retrude_material` | Confirmed |
| `0x08` | active-high presence mask (`0x0F` = 4 slots) | `communication_get_box_state` / `communication_get_filament_sensor_state` | Confirmed |
| `0x03` | remaining %, pinned at 100 | `communication_get_remain_len` | Confirmed |
| `0x04` | pre-load / per-slot feed stages | `communication_set_pre_loading` / `communication_extrude_process` / `box_extrude_material` | Likely |
| set mode | — | `communication_set_box_mode` (+ `box_mode_map`, `get_box_mode`, `is_box_idle_mode`) | New |
| LED | (not seen in logs) | `communication_set_box_led` (+ `led_color_map`, `led_mode_map`) | New |

The module also confirms the transport: an error template
`{"code":"key%s31","msg":"serial_485 communication timeout"}` names the link **serial_485**.
Retry/timeout behaviour is visible as `cmd_timeout`, `cmd_send_data_with_response`,
`auto_retry_filament_sensor`, `auto_retry_extruder_gear`.

### Newly surfaced capabilities (not exercised in the captured logs)

- **Box LED control** — `communication_set_box_led`, with `led_color` / `led_color_map` and
  `led_mode` / `led_mode_map`. The CFS can be told colour + mode; worth a follow-up capture to
  recover the function code and the enum values.
- **Box mode** — `communication_set_box_mode` with a `box_mode_map`; `_cmd_set_box_mode_print_when_nozzle_clear`
  shows one named mode ("print when nozzle clear").
- **Material temperature by type** — `get_material_target_temp_by_type`, `flush_temp`,
  `quickly_wait_heating`: the host derives purge/flush temperatures per material.
- **Conflict check** — `box_conflict_check` / `cmd_box_conflict_check` (two spools of the same
  material/colour across slots).

## 3. `wifi-server` IPC command set (bonus, from `/usr/bin/wifi-server`)

The touchscreen UI does not call `wpa_cli` directly; it talks to a local daemon,
`wifi-server`, over a length-prefixed message protocol (`Message/ServerMessage.c`,
`Message/wifiServerWpa_Ingenic.c`). Observed request types:

| Request | Meaning |
|---|---|
| `Wifi Scan Network List Req` | scan for APs |
| `Wifi Connect Network ssid=%s pass=%s` | join a network |
| `Wifi Connect Save Network ssid=%s` | persist the chosen network |
| `Wifi Disconnect Network Req` | leave the network |
| `Wifi Get Device Wifi Info Req` (cmd `108`) | poll SSID / IP / signal, every ~30 s |

State is reported as `wifi connect state = %d`, `wifi server state = %d`, and
`wifi connect response; last = %d, cur = %d`.

> **Privacy note for owners:** `wifi-server` logs the join line **including the plaintext
> Wi-Fi password** to `/usr/data/creality/userdata/log/wifi-server.log`. Scrub that file
> before sharing any log bundle with Creality support or anyone else.

## 4. Why this matters for the open-source stack

The independent log decode and the vendor's own symbol names agree on every function that
appears in both. That means a clean-room CFS driver (e.g. for mainline Klipper, or a
Moonraker component) can use these names with confidence, and has concrete next targets —
the LED and box-mode function codes and their enum maps — without touching Creality's binary.
