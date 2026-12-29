import errno
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import atk_battery as ab

VERSION_OK = bytes([0xAA, 1, 0, 0, 0, 7]) + bytes(58)


def memory_reply(value):
    return bytes([0xAA, 3, 4]) + value.to_bytes(4, "little") + bytes(57)


class FakeHeadset:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.sent = []

    def __call__(self, request):
        self.sent.append(request)
        return self.replies.pop(0)


class ReadBatteryTest(unittest.TestCase):
    def test_reads_percentage(self):
        headset = FakeHeadset(VERSION_OK, memory_reply(0x0100FE5C), memory_reply(73))
        self.assertEqual(ab.read_battery(headset), 73)
        self.assertEqual([len(r) for r in headset.sent], [64, 64, 64])
        self.assertEqual(headset.sent[0][:9].hex(), "aa0100000000000000")
        self.assertEqual(headset.sent[1][:9].hex(), "aa030001040100fe94")
        self.assertEqual(headset.sent[2][:9].hex(), "aa030001040100fe78")

    def test_accepts_firmware_0103(self):
        version = bytes.fromhex("aa0100000103ff2505081134").ljust(64, b"\0")
        headset = FakeHeadset(version, memory_reply(0x0100FE5C), memory_reply(84))
        self.assertEqual(ab.read_battery(headset), 84)

    def test_accepts_limits(self):
        for level in (0, 100):
            headset = FakeHeadset(VERSION_OK, memory_reply(0x0100FE5C), memory_reply(level))
            self.assertEqual(ab.read_battery(headset), level)

    def test_unknown_firmware_stops_before_reading_memory(self):
        headset = FakeHeadset(bytes([0xAA, 1, 0, 0, 0, 8]) + bytes(58))
        with self.assertRaisesRegex(ab.BatteryError, "0008"):
            ab.read_battery(headset)
        self.assertEqual(len(headset.sent), 1)

    def test_no_reply(self):
        with self.assertRaisesRegex(ab.BatteryError, "ligado"):
            ab.read_battery(FakeHeadset(bytes(64)))

    def test_wrong_pointer_stops_before_reading_capacity(self):
        headset = FakeHeadset(VERSION_OK, memory_reply(0x12345678))
        with self.assertRaises(ab.BatteryError):
            ab.read_battery(headset)
        self.assertEqual(len(headset.sent), 2)

    def test_out_of_range_capacity(self):
        headset = FakeHeadset(VERSION_OK, memory_reply(0x0100FE5C), memory_reply(101))
        with self.assertRaises(ab.BatteryError):
            ab.read_battery(headset)


class FindDeviceTest(unittest.TestCase):
    def add(self, root, name, hid_id, descriptor):
        device = Path(root, name, "device")
        device.mkdir(parents=True)
        (device / "uevent").write_text(f"DRIVER=hid-generic\nHID_ID={hid_id}\n")
        (device / "report_descriptor").write_bytes(descriptor)

    def test_picks_the_headset(self):
        with TemporaryDirectory() as root:
            self.add(root, "hidraw0", "0003:00001D57:0000FA60", bytes.fromhex("0622ff0901"))
            self.add(root, "hidraw1", "0003:0000373B:0000107C", bytes.fromhex("050c0901"))
            self.add(root, "hidraw2", "0003:0000373B:0000107C", bytes.fromhex("0622ff0901"))
            self.assertEqual(ab.find_device(Path(root)), Path("/dev/hidraw2"))

    def test_missing_dongle(self):
        with TemporaryDirectory() as root:
            with self.assertRaisesRegex(ab.BatteryError, "Dongle"):
                ab.find_device(Path(root))


class GetLevelTest(unittest.TestCase):
    def test_dongle_refusing_the_command_means_no_headset(self):
        with (
            patch.object(ab, "find_device", return_value="/dev/null"),
            patch.object(ab, "read_battery", side_effect=BrokenPipeError(errno.EPIPE, "Broken pipe")),
            self.assertRaisesRegex(ab.BatteryError, "ligado"),
        ):
            ab.get_level()


if __name__ == "__main__":
    unittest.main()
