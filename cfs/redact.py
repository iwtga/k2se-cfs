"""Remove per-unit identifiers from CFS frames before they are shared.

* 0x14 (version + serial): ASCII ``<3-digit version><19-char serial>``; the serial is
  masked, the version kept.
* 0xA0..0xA3 (addressing): carry the CFS MCU's 12-byte unique id; it is zeroed.
  0xA0 requests start with the target address, replies with ``dev_type, mode``.
"""
import re
from dataclasses import replace

from cfs.frame import Frame

_VERSION_SN = 0x14
_ADDRESSING = range(0xA0, 0xA4)
_UNIID_LEN = 12


def redact(frame: Frame) -> Frame:
    data = frame.data
    if frame.func == _VERSION_SN and len(data) > 3:
        return replace(frame, data=data[:3] + b"X" * (len(data) - 3))
    if frame.func in _ADDRESSING and len(data) >= _UNIID_LEN:
        keep = len(data) - _UNIID_LEN
        return replace(frame, data=data[:keep] + b"\x00" * _UNIID_LEN)
    return frame


_TEXT_RULES = [
    (re.compile(r"(?i)\b(sn|serial)(\s*[:=]\s*)\S+"), r"\1\2<redacted>"),
    (re.compile(r"(?i)\b(uniids?)\b.*$"), r"\1 <redacted>"),
    (re.compile(r"\b[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b"), "<redacted-mac>"),
]


def redact_text(line: str) -> str:
    """Mask serials, unique ids and MAC addresses in a free-text log line."""
    for pattern, replacement in _TEXT_RULES:
        line = pattern.sub(replacement, line)
    return line
