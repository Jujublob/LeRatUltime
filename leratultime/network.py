import ctypes
import fcntl
import ipaddress
import socket
import struct

SIOCGIFCONF = 0x8912
SIOCGIFADDR = 0x8915
CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")
IFREQ_SIZE = 40 if struct.calcsize("P") == 8 else 32


def interface_ipv4(interface: str) -> str:
    try:
        encoded = interface.encode("ascii")
    except UnicodeEncodeError as error:
        raise ValueError("Nom d’interface invalide") from error
    if not encoded or len(encoded) > 15:
        raise ValueError("Nom d’interface invalide")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        request = struct.pack("256s", encoded)
        try:
            result = fcntl.ioctl(sock.fileno(), SIOCGIFADDR, request)
        except OSError as error:
            raise RuntimeError(f"Impossible de lire l’IP de {interface} : {error}") from error
        return socket.inet_ntoa(result[20:24])
    finally:
        sock.close()


def _parse_ifconf(data: bytes) -> list[tuple[str, str]]:
    addresses = []
    for offset in range(0, len(data) - IFREQ_SIZE + 1, IFREQ_SIZE):
        entry = data[offset : offset + IFREQ_SIZE]
        name = entry[:16].split(b"\0", 1)[0].decode("ascii", errors="ignore")
        if not name:
            continue
        addresses.append((name, socket.inet_ntoa(entry[20:24])))
    return addresses


def local_ipv4_addresses() -> list[tuple[str, str]]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        buffer = ctypes.create_string_buffer(IFREQ_SIZE * 32)
        request = struct.pack("iP", len(buffer), ctypes.addressof(buffer))
        try:
            result = fcntl.ioctl(sock.fileno(), SIOCGIFCONF, request)
        except OSError as error:
            raise RuntimeError(f"Impossible de lister les interfaces réseau : {error}") from error
        length = min(struct.unpack("i", result[:4])[0], len(buffer))
        return _parse_ifconf(buffer.raw[:length])
    finally:
        sock.close()


def is_allowed_ws_host(host: str) -> bool:
    if host in {"localhost", "::1"}:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    if address.is_unspecified:
        return False
    if address.is_loopback:
        return True
    if address.version == 4 and (address.is_private or address in CGNAT_NETWORK):
        return True
    return False


def detect_local_ipv4() -> str:
    addresses = local_ipv4_addresses()
    candidates = []
    for interface, host in addresses:
        address = ipaddress.ip_address(host)
        if address.is_loopback or address.is_unspecified or not is_allowed_ws_host(host):
            continue
        priority = 0 if address in CGNAT_NETWORK else 1
        candidates.append((priority, interface, host))
    if not candidates:
        visible = ", ".join(f"{interface}={host}" for interface, host in addresses) or "aucune"
        raise RuntimeError(f"Aucune IP locale privée trouvée. Interfaces visibles : {visible}")
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2]
