import unittest

from cfs.__main__ import summarise
from cfs.frame import Frame
from cfs.logscan import Exchange


class SummariseTest(unittest.TestCase):
    def test_same_function_on_different_addresses_gets_separate_rows(self):
        # At boot the K2 SE probes address 0x11 with func 0x02; the CFS itself is 0x01.
        exchanges = [
            Exchange("t", Frame(0x11, 0xFF, 0x02, b"")),
            Exchange("t", Frame(0x01, 0xFF, 0x02, b"\x0f"), reply=Frame(0x01, 0, 0x02, b"A:none;")),
        ]
        rows = [r for r in summarise(exchanges).splitlines() if r.startswith("| 0x")]
        self.assertEqual(
            [r.split(" | ")[0:2] for r in rows],
            [["| 0x01 CFS box", "0x02 GET_RFID"], ["| 0x11 CFS Nano (RFID)?", "0x02 GET_RFID"]],
        )


if __name__ == "__main__":
    unittest.main()
