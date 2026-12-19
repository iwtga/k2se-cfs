"""Extract CFS request/reply pairs from Creality's klippy.log.

Creality's serial_485 module logs every exchange on the CFS bus:

* request:  ``data_send: <addr len status func data>`` and/or
            ``retries = N, cmd = <addr len status func data>`` (no head, no CRC)
* reply:    ``cmd_485_send_data_with_response params: <full wire frame>``
* timeout:  ``Error: no response``

Requests and replies interleave (the auto-addressing loop runs alongside the box
module), so a reply is matched to the oldest pending request with the same
address and function, not simply to the previous line.
"""
import re
from dataclasses import dataclass
from typing import Iterable, Iterator, List, Optional

from cfs.frame import Frame, FrameError, parse_frame, parse_request_line

_LINE = re.compile(r"^\[\w+\] (?P<time>\S+ \S+) \[\w+\] \[[^\]]+\] (?P<msg>.*)$")
_REQUEST = re.compile(r"^(?:data_send: |retries = \d+, cmd = )(?P<hex>(?:0x[0-9a-fA-F]+ ?)+)$")
_REPLY = re.compile(r"^cmd_485_send_data_with_response params: (?P<hex>(?:0x[0-9a-fA-F]+ ?)+)$")
_NO_REPLY = "Error: no response"
# Lines that describe bus traffic itself rather than what the firmware is doing.
_NOISE = re.compile(r"^(msg: |Serial_485: got|b'buf_len|Stats |response is not null|0x[0-9A-F]{2} )")


@dataclass
class Exchange:
    time: str
    request: Frame
    reply: Optional[Frame] = None
    reply_error: Optional[str] = None
    context: Optional[str] = None


def scan_lines(lines: Iterable[str]) -> Iterator[Exchange]:
    pending: List[Exchange] = []
    context = None

    for line in lines:
        m = _LINE.match(line.rstrip("\n"))
        if not m:
            continue
        time, msg = m.group("time"), m.group("msg").strip()

        req = _REQUEST.match(msg)
        if req:
            try:
                frame = parse_request_line(req.group("hex"))
            except FrameError:
                continue
            # The same request is logged once as data_send and again per retry.
            if not any(p.request == frame for p in pending):
                pending.append(Exchange(time=time, request=frame, context=context))
            continue

        rep = _REPLY.match(msg)
        if rep:
            raw = bytes(int(tok, 16) for tok in rep.group("hex").split())
            try:
                reply, error = parse_frame(raw), None
            except FrameError as exc:
                reply, error = None, str(exc)
            match = _oldest_pending(pending, raw)
            if match is not None:
                pending.remove(match)
                match.reply, match.reply_error = reply, error
                yield match
            continue

        if msg == _NO_REPLY:
            if pending:
                yield pending.pop(0)
            continue

        if not _NOISE.match(msg):
            context = msg

    yield from pending


def _oldest_pending(pending: List[Exchange], raw: bytes) -> Optional[Exchange]:
    if len(raw) < 5:
        return None
    addr, func = raw[1], raw[4]
    for exchange in pending:
        if exchange.request.addr == addr and exchange.request.func == func:
            return exchange
    return None
