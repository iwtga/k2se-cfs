"""Summarise CFS RS-485 traffic recorded in Creality's klippy.log.

    python3 -m cfs klippy.log klippy.log.2026-* > cfs-summary.md
    python3 -m cfs --jsonl exchanges.jsonl klippy.log

Serials, MCU unique ids and MAC addresses are redacted in all output, so the
summary can be attached to an upstream issue as-is (still read it first).
"""
import argparse
import collections
import json
import struct
import sys
from typing import Dict, List, Tuple

from cfs.logscan import Exchange, scan_lines
from cfs.names import addr_class, func_name
from cfs.redact import redact, redact_text

TOP = 5


def describe(exchange: Exchange) -> str:
    """Decode the reply fields whose meaning is confirmed; empty if not known."""
    reply = exchange.reply
    if reply is None:
        return ""
    data = reply.data
    if reply.func == 0x0A and len(data) >= 2:
        return f"{struct.unpack('b', data[:1])[0]} °C, {data[1]} %RH"
    if reply.func in (0x0E, 0x10) and len(data) == 4:
        return f"wheel {struct.unpack('>f', data)[0]:.1f}"
    if reply.func == 0x14 and len(data) >= 3:
        return f"CFS firmware {'.'.join(data[:3].decode('ascii', 'replace'))}"
    return ""


def _top(counter: collections.Counter) -> str:
    return "<br>".join(f"`{k or '(empty)'}` ×{v}" for k, v in counter.most_common(TOP))


def summarise(exchanges: List[Exchange]) -> str:
    # Group by address too: the bus carries other devices (e.g. a probe of 0x11 at boot).
    groups: Dict[Tuple[int, int], List[Exchange]] = collections.defaultdict(list)
    for exchange in exchanges:
        groups[(exchange.request.addr, exchange.request.func)].append(exchange)

    rows = ["| addr | func | requests | replied | bad frames | request data | reply data | decoded | firmware log context |",
            "|---|---|---|---|---|---|---|---|---|"]
    for addr, func in sorted(groups):
        group = groups[(addr, func)]
        replied = [e for e in group if e.reply]
        requests = collections.Counter(redact(e.request).data.hex(" ") for e in group)
        replies = collections.Counter(redact(e.reply).data.hex(" ") for e in replied)
        decoded = collections.Counter(d for d in map(describe, replied) if d)
        context = collections.Counter(redact_text(e.context or "")[:60] for e in group)
        addr_cell = f"0x{addr:02X} {cls}" if (cls := addr_class(addr)) else f"0x{addr:02X}"
        func_cell = f"0x{func:02X} {name}" if (name := func_name(func)) else f"0x{func:02X}"
        rows.append(f"| {addr_cell} | {func_cell} | {len(group)} | {len(replied)} | "
                    f"{sum(1 for e in group if e.reply_error)} | {_top(requests)} | {_top(replies)} | "
                    f"{_top(decoded)} | {_top(context)} |")
    return f"{len(exchanges)} exchanges\n\n" + "\n".join(rows) + "\n"


def to_json(exchange: Exchange) -> dict:
    request = redact(exchange.request)
    reply = redact(exchange.reply) if exchange.reply else None
    return {
        "time": exchange.time,
        "addr": request.addr,
        "func": request.func,
        "request": request.data.hex(" "),
        "reply_status": reply.status if reply else None,
        "reply": reply.data.hex(" ") if reply else None,
        "reply_error": exchange.reply_error,
        "decoded": describe(exchange) or None,
        "context": redact_text(exchange.context) if exchange.context else None,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("logs", nargs="+", help="klippy.log files from a Creality printer")
    parser.add_argument("--jsonl", help="also write every exchange, redacted, to this file")
    args = parser.parse_args(argv)

    exchanges: List[Exchange] = []
    for path in args.logs:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                exchanges.extend(scan_lines(fh))
        except OSError as exc:
            print(f"cannot read {path}: {exc.strerror}", file=sys.stderr)
            return 1

    if not exchanges:
        print("No CFS traffic found. Is this a klippy.log from a printer with a CFS attached?",
              file=sys.stderr)
        return 1

    if args.jsonl:
        with open(args.jsonl, "w", encoding="utf-8") as out:
            for exchange in exchanges:
                out.write(json.dumps(to_json(exchange)) + "\n")
    sys.stdout.write(summarise(exchanges))
    return 0


if __name__ == "__main__":
    sys.exit(main())
