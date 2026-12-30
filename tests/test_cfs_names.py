import unittest

from cfs.names import addr_class, func_name


class FuncNameTests(unittest.TestCase):
    def test_known_box_command(self):
        self.assertEqual(func_name(0x0F), "TIGHTEN_UP_ENABLE")
        self.assertEqual(func_name(0x14), "GET_VERSION_SN")
        self.assertEqual(func_name(0x02), "GET_RFID")

    def test_addressing_layer(self):
        self.assertEqual(func_name(0xA1), "GET_SLAVE_INFO")
        self.assertEqual(func_name(0xA3), "GET_ADDR_TABLE")

    def test_unknown_func_is_empty(self):
        self.assertEqual(func_name(0x77), "")


class AddrClassTests(unittest.TestCase):
    def test_box_range(self):
        self.assertEqual(addr_class(0x01), "CFS box")
        self.assertEqual(addr_class(0x04), "CFS box")

    def test_broadcast(self):
        self.assertEqual(addr_class(0xFE), "broadcast: boxes")
        self.assertEqual(addr_class(0xFF), "broadcast: all")

    def test_motor_ranges(self):
        self.assertEqual(addr_class(0x82), "closed-loop motor")
        self.assertEqual(addr_class(0x91), "belt-tension motor")

    def test_unknown_addr_is_empty(self):
        self.assertEqual(addr_class(0x55), "")


if __name__ == "__main__":
    unittest.main()
