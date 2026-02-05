import unittest
import struct

latest_readings = {1: {"f": None}, 2: {"f": None}, 3: {"f": None}, 4: {"f": None}}

def parse_packet(data):
    if len(data) == 12 and data[0] == 0x02 and data[11] == 0x03:
        status = data[1]
        channel = (status & 0x03) + 1
        
        probe_connected = struct.unpack('>h', data[6:8])[0] != 0
        val = struct.unpack('>h', data[4:6])[0]
        
        if probe_connected and val != 32767:
            latest_readings[channel]["f"] = float(val)
            return True
        else:
            latest_readings[channel]["f"] = None
    return False

class TestThermometerParsing(unittest.TestCase):
    def test_channel_mapping(self):
        # 0x10 -> T1. Packet length must be 12.
        # STX, Status, S1H, S1L, S2H, S2L, S3H, S3L, S4H, S4L, Sum, ETX
        # 02   10      00   00   00   46   01   00   00   00   00   03
        parse_packet(bytes([0x02, 0x10, 0,0, 0,0x46, 0x01,0, 0,0, 0, 0x03]))
        self.assertEqual(latest_readings[1]["f"], 70.0)
        
        # 0x11 -> T2
        parse_packet(bytes([0x02, 0x11, 0,0, 0,0x47, 0x01,0, 0,0, 0, 0x03]))
        self.assertEqual(latest_readings[2]["f"], 71.0)
        
        # 0x13 -> T4. Disconnected (Slot 3=0)
        parse_packet(bytes([0x02, 0x13, 0,0, 0,0, 0,0, 0,0, 0, 0x03]))
        self.assertIsNone(latest_readings[4]["f"])

        # Valid 0 degree reading (Slot 2=0, Slot 3=1)
        parse_packet(bytes([0x02, 0x13, 0,0, 0,0, 0x01,0, 0,0, 0, 0x03]))
        self.assertEqual(latest_readings[4]["f"], 0.0)

if __name__ == "__main__":
    unittest.main()
