# k2se-cfs

Tools and notes for the Creality CFS (multi-material filament box) on K1-family printers,
starting with the K2 SE (which is a K1-platform machine, despite its name).

## `cfs`: CFS traffic from klippy.log, no hardware needed

Creality's firmware logs every RS-485 request and reply between the printer and the CFS.
`cfs` pairs them, checks each frame's CRC, decodes the fields that are understood and
**redacts serials, MCU unique ids and MAC addresses**, so the output can be shared.

```sh
# on the printer (root login is enabled from the touchscreen: Settings → System → Root account)
scp root@<printer-ip>:/usr/data/printer_data/logs/klippy.log* logs/

# here (Python 3.8+, standard library only)
python3 -m cfs logs/klippy.log* > cfs-summary.md
python3 -m cfs --jsonl exchanges.jsonl logs/klippy.log*   # every exchange, one JSON per line
```

Read the output before you post it anywhere. Redaction covers the identifiers known so far.

Spool RFID records cached on the printer (`/usr/data/creality/userdata/box/tn_data.json`)
can be decoded with `cfs.rfid.parse_tag_record`.

Tests: `python3 -m unittest discover -s tests -t .`

License: MIT.

## Findings

[`docs/findings-k2se-cfs-1.4.2.md`](docs/findings-k2se-cfs-1.4.2.md): the K2 SE talks to the
CFS over RS-485 with the same codes as the Hi, plus decodes for the `0x0A` temperature
and humidity, the `0x0F` tighten-up polarity, the wheel float, the `0x08` presence mask and the
40-character spool RFID record.

[`docs/cfs-firmware-and-api-map.md`](docs/cfs-firmware-and-api-map.md): cross-checks those
log-decoded function codes against the symbol names inside Creality's own control module
(`box_cfs_nano.so`), names each one, maps the CFS into its two ARM Cortex-M firmware
components (main board `MF003` + CFS Nano), and documents the local `wifi-server` IPC. No
vendor binaries are redistributed — only the interface facts recovered from them.

## Related projects

- [TeskesLab/CrealityCFS](https://github.com/TeskesLab/CrealityCFS): static analysis of CFS fw 1.1.3 / 1.5.2
- [gitstonelabs/creality-cfs-klipper](https://github.com/gitstonelabs/creality-cfs-klipper): Klipper module, Hi captures
- [tomaspakosta/k1c-cfs-klipper](https://github.com/tomaspakosta/k1c-cfs-klipper): K1C protocol client
