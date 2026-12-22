import socket
import unittest
from unittest.mock import patch

from leratultime.network import detect_local_ipv4, interface_ipv4, is_allowed_ws_host


class NetworkTests(unittest.TestCase):
    @patch("leratultime.network.fcntl.ioctl")
    @patch("leratultime.network.socket.socket")
    def test_interface_ipv4_reads_address(self, socket_mock, ioctl_mock):
        sock = socket_mock.return_value
        sock.fileno.return_value = 3
        ioctl_mock.return_value = b"\x00" * 20 + socket.inet_aton("100.115.92.2") + b"\x00" * 236

        self.assertEqual(interface_ipv4("arc0"), "100.115.92.2")
        ioctl_mock.assert_called_once()
        sock.close.assert_called_once()

    @patch("leratultime.network.fcntl.ioctl")
    @patch("leratultime.network.socket.socket")
    def test_interface_ipv4_reports_error(self, socket_mock, ioctl_mock):
        ioctl_mock.side_effect = OSError("Permission denied")

        with self.assertRaisesRegex(RuntimeError, "arc0"):
            interface_ipv4("arc0")

    @patch("leratultime.network.local_ipv4_addresses")
    def test_detect_local_ipv4_without_arc0(self, addresses_mock):
        addresses_mock.return_value = [
            ("lo", "127.0.0.1"),
            ("wlan0", "192.168.1.20"),
        ]

        self.assertEqual(detect_local_ipv4(), "192.168.1.20")

    @patch("leratultime.network.local_ipv4_addresses")
    def test_detect_local_ipv4_prefers_cgnat(self, addresses_mock):
        addresses_mock.return_value = [
            ("lo", "127.0.0.1"),
            ("wlan0", "192.168.1.20"),
            ("arc0", "100.115.92.2"),
        ]

        self.assertEqual(detect_local_ipv4(), "100.115.92.2")

    @patch("leratultime.network.local_ipv4_addresses")
    def test_detect_local_ipv4_reports_no_private_address(self, addresses_mock):
        addresses_mock.return_value = [("lo", "127.0.0.1")]

        with self.assertRaisesRegex(RuntimeError, "Aucune IP locale"):
            detect_local_ipv4()

    def test_allowed_ws_hosts(self):
        allowed = [
            "127.0.0.1",
            "localhost",
            "::1",
            "192.168.1.20",
            "10.0.0.8",
            "172.16.0.8",
            "100.115.92.2",
        ]
        for host in allowed:
            with self.subTest(host=host):
                self.assertTrue(is_allowed_ws_host(host))

    def test_rejected_ws_hosts(self):
        rejected = ["0.0.0.0", "8.8.8.8", "example.com", "172.32.0.1"]
        for host in rejected:
            with self.subTest(host=host):
                self.assertFalse(is_allowed_ws_host(host))


if __name__ == "__main__":
    unittest.main()
