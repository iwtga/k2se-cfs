import unittest

from cfs.frame import Frame
from cfs.redact import redact, redact_text

UNIID = bytes.fromhex("0123456789abcdef01234567")


class RedactTest(unittest.TestCase):
    def test_version_reply_keeps_version_drops_serial(self):
        reply = Frame(1, 0, 0x14, b"142" + b"10000000000A000TEST")
        self.assertEqual(redact(reply).data, b"142" + b"X" * 19)

    def test_addressing_reply_drops_unique_id_keeps_type_and_mode(self):
        reply = Frame(1, 0, 0xA2, bytes([0x01, 0x00]) + UNIID)
        self.assertEqual(redact(reply).data, bytes([0x01, 0x00]) + b"\x00" * 12)

    def test_set_address_request_drops_unique_id_keeps_target(self):
        request = Frame(0xFE, 0, 0xA0, bytes([0x01]) + UNIID)
        self.assertEqual(redact(request).data, bytes([0x01]) + b"\x00" * 12)

    def test_other_frames_unchanged(self):
        frame = Frame(1, 0, 0x0A, bytes([0x19, 0x3D, 0, 0, 0, 0]))
        self.assertIs(redact(frame), frame)


class RedactTextTest(unittest.TestCase):
    def test_serial_in_log_line(self):
        self.assertEqual(redact_text("version: 1.4.2, sn: 10000000000A000TEST"),
                         "version: 1.4.2, sn: <redacted>")

    def test_unique_id_in_log_line(self):
        self.assertEqual(redact_text("received addr 1 uniid [94, 23, 59]"),
                         "received addr 1 uniid <redacted>")

    def test_mac_address(self):
        self.assertEqual(redact_text("mac 02:00:00:AA:BB:CC up"), "mac <redacted-mac> up")

    def test_plain_line_unchanged(self):
        self.assertEqual(redact_text("HEART_PROCESS CFS index=0"), "HEART_PROCESS CFS index=0")


if __name__ == "__main__":
    unittest.main()
