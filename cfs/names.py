"""Authoritative names for CFS RS-485 function codes and device addresses.

These are not guesses. The addressing commands (0xA0-0xA3), broadcast addresses
and device classes come verbatim from Creality's own
``klippy/extras/auto_addr_wrapper.py`` (shipped as plain Python). The box-command
names come from the symbol names inside ``box_cfs_nano.so`` and the ``BOX_*``
gcode surface, cross-checked against observed traffic (see
``docs/cfs-firmware-and-api-map.md``). Codes still unconfirmed are marked ``?``.
"""

# Function codes. Low codes are box commands (request status 0xFF); the 0xA0-0xA3
# range is the addressing/keepalive layer (CMD_* in auto_addr_wrapper.py).
FUNC_NAMES = {
    0x02: "GET_RFID",
    0x03: "GET_REMAIN_LEN",
    0x04: "SET_PRE_LOADING",
    0x05: "unknown_05?",
    0x08: "GET_BOX_STATE",
    0x0A: "HEART/DRY_AND_HUMIDITY",
    0x0B: "LOADER_TO_APP",
    0x0D: "unknown_0D?",
    0x0E: "MEASURING_WHEEL",
    0x0F: "TIGHTEN_UP_ENABLE",
    0x10: "EXTRUDE_PROCESS",
    0x11: "RETRUDE_PROCESS",
    0x14: "GET_VERSION_SN",
    0xA0: "SET_SLAVE_ADDR",
    0xA1: "GET_SLAVE_INFO",
    0xA2: "ONLINE_CHECK",
    0xA3: "GET_ADDR_TABLE",
}

# Device address ranges. Boxes/motors from the addr tables in auto_addr_wrapper.py;
# 0x11 is inferred (the CFS Nano single-spool RFID reader, firmware cfs4_154_000,
# probed with GET_RFID but absent on a plain CFS).
_ADDR_RANGES = (
    (0x01, 0x04, "CFS box"),
    (0x11, 0x11, "CFS Nano (RFID)?"),
    (0x81, 0x84, "closed-loop motor"),
    (0x91, 0x92, "belt-tension motor"),
)
_BROADCAST = {
    0xFC: "broadcast: belt-tension motors",
    0xFD: "broadcast: closed-loop motors",
    0xFE: "broadcast: boxes",
    0xFF: "broadcast: all",
}


def func_name(func: int) -> str:
    """Name for a function code, or '' if unknown."""
    return FUNC_NAMES.get(func, "")


def addr_class(addr: int) -> str:
    """Device class for an address, or '' if unknown."""
    if addr in _BROADCAST:
        return _BROADCAST[addr]
    for lo, hi, name in _ADDR_RANGES:
        if lo <= addr <= hi:
            return name
    return ""
