import fcntl
import ipaddress
import socket
import struct

SIOCGIFADDR = 0x8915
CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")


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
