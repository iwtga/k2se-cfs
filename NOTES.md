# K2 SE + CFS — reverse-engineering notes

`raw/` holds files pulled from the printer. It contains Creality's proprietary binaries
and logs with serials/MAC: **never publish `raw/` upstream**. Share only derived findings,
with serial and MAC redacted.

## Device (verified 2026-12-19 over SSH)

| | |
|---|---|
| Printer firmware | 2.3.6.77 (`system_version.json`), hw_version `CR4CU220812S11` |
| CFS firmware | 1.4.2 |
| SoC | Ingenic X2000 (XBurst2, mipsel), `ingenic,x2000_module_base` — K1-family platform |
| OS | Buildroot 2020.02.1, Linux 4.4.94, ~210 MB RAM (only ~6 MB free: keep load light) |
| Storage | `/usr/data` = mmcblk0p10 6.5 GB; rootfs is squashfs `/rom` + overlay on mmcblk0p9 |
| SSH | dropbear, root / `creality_2023` (enabled from the screen: Settings → System → Root account) |
| Klipper | `/usr/share/klipper` (no git metadata), Python 3.8 venv `/usr/share/klippy-env` |
| Config | `/usr/data/printer_data/config/` — CFS config in `box.cfg` |

UI quirk to check: the About screen's SN line shows the same value as the CFS 1 serial.

## CFS software stack (`/usr/share/klipper/klippy/extras/`)

| File | Form | Role (guess until confirmed) |
|---|---|---|
| `serial_485.py` → `serial_485_wrapper.*.so` | Cython .so | RS-485 transport |
| `auto_addr.py` → `auto_addr_wrapper.py` | **plain Python, 32 KB** | CFS bus auto-addressing: read first |
| `box.py` → `box_wrapper.*.so` | Cython .so, 2.5 MB | `[box]` logic, G-code commands |
| `box_cfs_nano.*.so` | Cython .so, 0.9 MB | CFS protocol variant ("nano"): likely the K1 dialect |
| `filament_rack.py` → `filament_rack_wrapper.*.so` | Cython .so | spool rack |

## Bus

- `[serial_485 serial485]` → `/dev/ttyS5`, **230400 baud**
- `[box] bus: serial485`, `version: 1`, `cr_machine` commented out (0 = F008, 1 = K1SE)

## Host-side interface

- Slicer uses `M8200` with P (prepare) / C (cut) / R (retract) / L I<n> (load) / F (flush) / O (end),
  mapped to `CR_BOX_*` commands.
- Slot naming `T<addr><A-D>`: addr = I/4 + 1, slot = I % 4.
- Other commands seen: `BOX_GET_RFID ADDR NUM`, `BOX_GET_REMAIN_LEN`, `BOX_SET_PRE_LOADING`,
  `BOX_ENABLE_PRE_LOADING`, `BOX_CUT_MATERIAL`, `BOX_RETRUDE_MATERIAL`, `BOX_EXTRUDE_MATERIAL`, ...

## Next

1. Read `auto_addr_wrapper.py`: addressing, frame format, CRC.
2. `strings` / Ghidra on `box_cfs_nano` and `serial_485_wrapper`: command IDs.
3. Compare against TeskesLab/CrealityCFS (documents CFS fw 1.1.3, 1.5.2; we have 1.4.2).
4. Grep `klippy.log` for logged frames, to get captures without any hardware.
