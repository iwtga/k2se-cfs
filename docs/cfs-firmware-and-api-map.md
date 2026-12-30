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

## 4. Addressing and transport, confirmed from Creality's own source

Unlike the `.so` logic, `klippy/extras/auto_addr_wrapper.py` ships as **plain Python**, so
these constants are quoted, not inferred. They confirm the wire format that
`findings-k2se-cfs-1.4.2.md` derived from logs:

```
PACK_HEAD = 0xF7        POLY = 0x07        STATUS_OK = 0x00
data_pack: F7 | addr | len(data)+3 | STATUS_OK | cmd | data | crc8   # exactly the decoded frame
MAX_DATA_LEN = 100      MAX_UNIID_LEN = 12      MAX_LOST_CNT = 3      # 3 misses => offline
timeouts: 0.05 / 0.1 / 1.0 s        retries: MAX_GET_TIMES = MAX_SET_TIMES = 2
```

Addressing / keepalive commands (the `0xA_` function range):

| Code | Name (vendor) |
|---|---|
| `0xA0` | `CMD_SET_SLAVE_ADDR` |
| `0xA1` | `CMD_GET_SLAVE_INFO` |
| `0xA2` | `CMD_ONLINE_CHECK` |
| `0xA3` | `CMD_GET_ADDR_TABLE` |
| `0x0B` | `CMD_LOADER_TO_APP` (bootloader → application jump; `MODE_LOADER=1`, `MODE_APP=0`) |

Device classes and their address ranges / broadcast addresses:

| Class | `DEV_TYPE` | Addresses | Broadcast |
|---|---|---|---|
| CFS boxes | `MB = 1` | `0x01`–`0x04` | `0xFE` (`BROADCAST_ADDR_MB`) |
| Closed-loop motors | `CLM = 2` | `0x81`–`0x84` | `0xFD` (`BROADCAST_ADDR_CLM`) |
| Belt-tension motors | `BTM = 3` | `0x91`–`0x92` | `0xFC` (`BROADCAST_ADDR_BTM`) |
| (all) | — | — | `0xFF` (`BROADCAST_ADDR`) |

On this printer only the `MB` table is active (the motor tables are commented out in the
shipped file), which is why only box addresses appear on the bus.

### The `0x11` / `0x02` probe, resolved

Across 34,522 logged exchanges the host repeatedly sends function `0x02` to address `0x11`
(status `0xFF`, never answered). With the firmware map above this is no longer a mystery:
**`0x02` is `GET_RFID`**, and **`0x11` is the CFS Nano's address** — the single-spool RFID
reader whose firmware (`cfs4_154_000`) is shipped but which is absent on a plain CFS. So the
host is polling for a Nano's RFID and getting silence. Addresses `0x02`–`0x04` likewise draw
only addressing timeouts: they are slots for additional daisy-chained CFS units, also absent
here.

## 5. Host command surface (`BOX_*` gcode)

The host exposes 89 `BOX_*` gcode commands (from `auto_addr_wrapper.py` and the wrapper
`.so`s). This is the full operator-facing CFS vocabulary; the RS-485 functions in section 2
are what these compile down to. Notable ones not yet mapped to a function code:
`BOX_LED` / `BOX_SET_LED_STATE`, `BOX_SET_BOX_MODE` / `BOX_MODE`, `BOX_SET_TEMP`,
`BOX_CUT_MATERIAL` / `BOX_FIND_CUT_POS` (the cutter), `BOX_FLUSH` / `BOX_GENERATE_FLUSH_ARRAY`
(purge), `BOX_CHECK_MATERIAL_REFILL`, `BOX_CONFLICT_CHECK`, `BOX_POWER_LOSS_RESTORE`.

<details><summary>All 89 commands</summary>

```
BOX_ADD_TNN BOX_ALL_ADDR BOX_BLOW BOX_CFG BOX_CHECK_MATERIAL_REFILL BOX_CLEAN
BOX_COMMUNICATION_TEST BOX_CONFLICT_CHECK BOX_CREATE_CONNECT BOX_CTRL_CONNECTION_MOTOR_ACTION
BOX_CUSTOM_COMMAND BOX_CUT BOX_CUT_HALL_TEST BOX_CUT_HALL_ZERO BOX_CUT_MATERIAL BOX_CUT_POS
BOX_CUT_STATE BOX_DRY_PRINT_RETRY BOX_ENABLE_AUTO_REFILL BOX_ENABLE_CFS_PRINT
BOX_ENABLE_PRE_LOADING BOX_END BOX_END_OPT BOX_END_OPT_EXTRA BOX_END_PRINT BOX_ERROR_CLEAR
BOX_EXTRUDE BOX_EXTRUDE_MATERIAL BOX_EXTRUDE_PROCESS BOX_EXTRUDER_EXTRUDE
BOX_EXTRUSION_ALL_MATERIALS BOX_FIND_CUT_POS BOX_FLUSH BOX_GENERATE_FLUSH_ARRAY
BOX_GET_ADDR_TABLE BOX_GET_BOX_STATE BOX_GET_BUFFER_STATE BOX_GET_FILAMENT_SENSOR_STATE
BOX_GET_FIVE_WAY_STATE BOX_GET_FLUSH_LEN BOX_GET_FLUSH_VELOCITY_TEST BOX_GET_REMAIN_LEN
BOX_GET_RFID BOX_GET_VERSION_SN BOX_GO_TO_BOX_EXTRUDE_POS BOX_GO_TO_EXTRUDE_POS
BOX_KEEP_Y_SAFE_POS BOX_LED BOX_MATERIAL_CHANGE_FLUSH BOX_MATERIAL_FLUSH BOX_MEASURING_WHEEL
BOX_MODE BOX_MODE_PRINT_WHEN_NOZZLE_CLEAR BOX_MODE_WAIT BOX_MODIFY_TN BOX_MODIFY_TN_DATA
BOX_MODIFY_TN_INNER_DATA BOX_MOVE_TO_CUT BOX_MOVE_TO_SAFE_POS BOX_MOVE_TO_Y_SAFE_POS
BOX_NOZZLE_CLEAN BOX_NUM_POS BOX_POS BOX_POWER_LOSS_RESTORE BOX_PRE_CUT_POS BOX_PRE_OPT
BOX_PRE_OPT_EXTRA BOX_RELEASE_MATERIAL BOX_RESTORE_FAN BOX_RESUME_EXTRUDE BOX_RETRUDE
BOX_RETRUDE_MATERIAL BOX_RETRUDE_MATERIAL_WITH_TNN BOX_RETRUDE_PROCESS BOX_SAVE_EXTRUDE_POS
BOX_SAVE_FAN BOX_SEND_DATA BOX_SET_BOX_MODE BOX_SET_LED_STATE BOX_SET_PRE_LOADING BOX_SET_TEMP
BOX_SHOW_TNN_INNER_DATA BOX_START_PRINT BOX_START_PRINT_EXTRUDE_MATERIAL BOX_STATE
BOX_TIGHTEN_UP_ENABLE BOX_TN_EXTRUDE BOX_TNN_RETRY_PROCESS BOX_UPDATE_SAME_MATERIAL_LIST
```

</details>

The decoder in this repo now labels addresses and function codes from
[`cfs/names.py`](../cfs/names.py), so its summary reads e.g.
`0x01 CFS box | 0x0F TIGHTEN_UP_ENABLE` instead of bare hex.

### Empirical notes on the LED and box-mode commands (K2 SE, fw 2.3.6.77)

Sent live through Moonraker (`/printer/gcode/script`) with the log captured before/after:

- **There is no `BOX_LED` command** — it returns `Unknown command`. The registered name is
  **`BOX_SET_LED_STATE`** (class `MultiColorMeterialBoxWrapper`).
- **`BOX_SET_LED_STATE` emits nothing on the CFS RS-485 bus** on a plain CFS. It returns
  `ok` for every parameter combination tried (`ADDR`, `MODE`, `COLOR`, `STATE`, `LED`, alone
  and combined) but the bus shows only heartbeats afterwards. The host config also defines a
  local `[output_pin LED]`. So on this hardware the box-LED path is a no-op / off-bus; the
  on-wire LED function code is likely reachable only on the CFS Nano
  (`communication_set_box_led_cfs_nano`). **Function code: still uncaptured.**
- **`BOX_SET_BOX_MODE` requires `ADDR`** (`missing ADDR` when omitted; the box is `ADDR=1`).
  It was **not** fired manually here because it changes the CFS operating mode. It runs on its
  own at the start of every print (`cmd: SET_BOX_MODE` in the logs), so its function code is
  best captured passively from a real print rather than by poking.

## 6. Why this matters for the open-source stack

The independent log decode and the vendor's own symbol names agree on every function that
appears in both. That means a clean-room CFS driver (e.g. for mainline Klipper, or a
Moonraker component) can use these names with confidence, and has concrete next targets —
the LED and box-mode function codes and their enum maps — without touching Creality's binary.
