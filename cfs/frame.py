"""Creality CFS RS-485 frame format, as used by K1-family firmware (K2 SE 2.3.6.77).

Wire format (both directions):

    F7 | addr | len | status | func | data... | crc8

* ``len`` counts status + func + data + crc, i.e. ``len(data) + 3``.
* ``status`` is 0xFF in host requests and 0x00 in a successful reply.
* ``crc8`` is CRC-8, poly 0x07, init 0x00, over ``len, status, func, data``.

Source: Creality's own ``klippy/extras/auto_addr_wrapper.py`` (shipped as plain
Python), cross-checked against frames logged in ``klippy.log``.
"""
from dataclasses import dataclass

HEAD = 0xF7
_POLY = 0x07


class FrameError(ValueError):
    pass


@dataclass(frozen=True)
class Frame:
    addr: int
    status: int
    func: int
    data: bytes


def crc8(payload: bytes) -> int:
    crc = 0
    for byte in payload:
        crc ^= byte
        for _ in range(8):
            crc = ((crc << 1) ^ _POLY) if crc & 0x80 else (crc << 1)
            crc &= 0xFF
    return crc


def parse_frame(raw: bytes) -> Frame:
    """Parse a complete wire frame, head and CRC included."""
    if len(raw) < 6:
        raise FrameError(f"frame too short: {raw.hex(' ')}")
    if raw[0] != HEAD:
        raise FrameError(f"bad head 0x{raw[0]:02X}")
    if raw[2] != len(raw) - 3:
        raise FrameError(f"length byte {raw[2]} does not match frame size {len(raw)}")
    expected = crc8(raw[2:-1])
    if raw[-1] != expected:
        raise FrameError(f"bad crc 0x{raw[-1]:02X}, expected 0x{expected:02X}")
    return Frame(addr=raw[1], status=raw[3], func=raw[4], data=bytes(raw[5:-1]))


def parse_request_line(hex_bytes: str) -> Frame:
    """Parse a request as Creality's serial_485 logs it: ``addr len status func data``
    (no head, no CRC), e.g. ``"0x1 0x5 0xff 0xd 0xf 0x1"``."""
    raw = bytes(int(tok, 16) for tok in hex_bytes.split())
    if len(raw) < 4:
        raise FrameError(f"request too short: {hex_bytes}")
    if raw[1] != len(raw) - 1:
        raise FrameError(f"length byte {raw[1]} does not match request size {len(raw)}")
    return Frame(addr=raw[0], status=raw[2], func=raw[3], data=bytes(raw[4:]))
