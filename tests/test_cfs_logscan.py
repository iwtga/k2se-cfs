import unittest

from cfs.logscan import scan_lines

# Real klippy.log excerpt (K2 SE, CFS fw 1.4.2), trimmed.
LOG = r"""
[INFO] 2026-08-18 03:49:27,900 [root] [reactor:invoke:48] GET_BOX_STATE slot_rfid_scrap: 0
[INFO] 2026-08-18 03:49:27,905 [root] [reactor:invoke:48] data_send: 0x1 0x4 0xff 0x3 0xf
[INFO] 2026-08-18 03:49:27,913 [root] [reactor:_check_timers:158] retries = 4, cmd = 0x1 0x4 0xff 0x3 0xf
[ERROR] 2026-08-18 03:49:27,917 [root] [__init__:logging_callback:280] b'buf_len = 0x0'
[INFO] 2026-08-18 03:49:27,922 [root] [reactor:invoke:48] cmd_485_send_data_with_response params: 0xf7 0x1 0x7 0x0 0x3 0x64 0x64 0x64 0x64 0x4c
[INFO] 2026-08-18 03:49:27,923 [root] [reactor:invoke:48] msg: 0xf7 0x1 0x7 0x0 0x3 0x64 0x64 0x64 0x64 0x4c
[INFO] 2026-12-19 16:38:39,678 [root] [reactor:_check_timers:158] retries = 0, cmd = 0x1 0x3 0xff 0xa
[INFO] 2026-12-19 16:38:39,686 [root] [reactor:invoke:48] cmd_485_send_data_with_response params: 0xf7 0x1 0x9 0x0 0xa 0x19 0x3d 0x0 0x0 0x0 0x0 0xb1
[INFO] 2026-12-19 16:38:40,000 [root] [reactor:_check_timers:158] retries = 0, cmd = 0x1 0x3 0xff 0x10
[INFO] 2026-12-19 16:38:41,000 [root] [reactor:invoke:48] Error: no response
""".strip().splitlines()


class ScanLinesTest(unittest.TestCase):
    def setUp(self):
        self.pairs = list(scan_lines(LOG))

    def test_pairs_each_request_with_its_reply(self):
        self.assertEqual([(p.request.func, p.reply and p.reply.func) for p in self.pairs],
                         [(0x03, 0x03), (0x0A, 0x0A), (0x10, None)])

    def test_retry_line_for_the_same_request_is_not_a_second_request(self):
        self.assertEqual(len(self.pairs), 3)

    def test_keeps_the_nearest_descriptive_line_as_context(self):
        self.assertEqual(self.pairs[0].context, "GET_BOX_STATE slot_rfid_scrap: 0")

    def test_reply_is_crc_checked(self):
        self.assertEqual(self.pairs[1].reply.data, bytes([0x19, 0x3D, 0, 0, 0, 0]))

    def test_records_timestamp(self):
        self.assertEqual(self.pairs[1].time, "2026-12-19 16:38:39,678")


if __name__ == "__main__":
    unittest.main()
