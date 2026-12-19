import unittest

from cfs.rfid import TagRecord, parse_tag_record

# Records from tn_data.json on a K2 SE with four Creality Hyper PLA spools (1 kg).
WHITE = "AA8250276A21010010FFFFFF0330000001000000"
PURPLE = "CC0240276A210100106667AB0330000001000000"


class ParseTagRecordTest(unittest.TestCase):
    def test_splits_fields(self):
        self.assertEqual(parse_tag_record(WHITE), TagRecord(
            date="AA825", vendor="0276", batch="A2", material_id="101001",
            color="#FFFFFF", length_m=330, serial="000001", reserved="000000"))

    def test_color_drops_leading_zero(self):
        self.assertEqual(parse_tag_record(PURPLE).color, "#6667AB")

    def test_database_id_drops_leading_digit(self):
        # material_database.json keys Hyper PLA as "01001"; klippy.log prints "type: 01001".
        self.assertEqual(parse_tag_record(WHITE).database_id, "01001")

    def test_empty_slot_marker(self):
        self.assertIsNone(parse_tag_record("-1"))

    def test_rejects_wrong_length(self):
        with self.assertRaisesRegex(ValueError, "40"):
            parse_tag_record(WHITE[:-1])


if __name__ == "__main__":
    unittest.main()
