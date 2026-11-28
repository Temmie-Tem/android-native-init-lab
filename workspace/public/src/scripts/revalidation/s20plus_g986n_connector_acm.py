"""S20+ candidate ACM lookup through a direct host Type-C connector (H0)."""
from dataclasses import dataclass
from functools import partial
import hashlib
import json
from pathlib import Path
import re



def port_digest(node_name):
    return hashlib.sha256(("usb:" + node_name).encode()).hexdigest()


PORT = re.compile(r"usb([1-9][0-9]*)-port([1-9][0-9]*)")


@dataclass(frozen=True)
class Route:
    node: Path               # USB device alias, absent between enumerations
    port: Path               # persistent root-hub port
    inode: int
    version: str

    @classmethod
    def resolve(cls, link, usb, connector):
        bus, number = PORT.fullmatch(link.name).groups()
        hub = (usb / ("usb" + bus)).resolve(strict=True)
        port = (hub / f"{bus}-0:1.0" / link.name).resolve(strict=True)
        if link.resolve(strict=True) != port or (port / "connector").resolve(strict=True) != connector:
            raise ValueError("inconsistent Type-C connector links")
        version = (hub / "version").read_text().strip()
        return cls(usb / f"{bus}-{number}", port, port.stat().st_ino, version)

    def vacant(self):
        # A partial enumeration is occupied even before its USB alias exists.
        if (self.port / "state").read_text().strip() != "not attached":
            return False
        for entry in (self.node, self.port / "device"):
            try:
                entry.lstat()
            except FileNotFoundError:
                continue
            return False
        return True


@dataclass(frozen=True)
class Connector:
    topology: str
    path: Path
    inode: int
    superspeed: Route
    usb2: Route

    @classmethod
    def bind(cls, topology, usb, typec):
        # Derive the port name from the trusted Android/Download topology,
        # without requiring the phone to be present on either logical bus.
        matches = []
        for alias in typec.iterdir():
            if not re.fullmatch(r"port[0-9]+", alias.name):
                continue
            for link in alias.iterdir():
                match = PORT.fullmatch(link.name)
                if match and port_digest("-".join(match.groups())) == topology:
                    matches.append(alias.resolve(strict=True))
        if len(matches) != 1:
            raise ValueError("ambiguous or missing original connector")
        connector, = matches
        routes = [Route.resolve(link, usb, connector) for link in connector.iterdir()
                  if PORT.fullmatch(link.name)]
        if len(routes) != 2:
            raise ValueError("expected one USB2 and one SuperSpeed root port")
        fast, slow = sorted(routes, key=lambda r: r.version, reverse=True)
        if (not re.fullmatch(r"3\.\d{2}", fast.version) or slow.version != "2.00"
                or port_digest(fast.node.name) != topology):
            raise ValueError("original route is not the SuperSpeed side of the pair")
        return cls(topology, connector, connector.stat().st_ino, fast, slow)

    def lookup(self, topology, serial, *, usb, typec, tty, lookup_acm):
        if topology != self.topology or self != Connector.bind(topology, usb, typec):
            raise ValueError("connector identity changed")
        if not self.superspeed.vacant():
            return None
        node = self.usb2.node
        try:
            device = node.resolve(strict=True)
            upstream = (device / "port").resolve(strict=True)
            attached = (self.usb2.port / "device").resolve(strict=True)
            speed = (device / "speed").read_text().strip()
        except FileNotFoundError:
            # Enumeration can publish the USB node before its port/tty links.
            return None
        if (device != self.usb2.port.parent.parent / node.name or upstream != self.usb2.port
                or attached != device or speed != "480"):
            return None
        chosen = lookup_acm(port_digest(node.name), serial, usb, tty)
        if chosen is None:
            return None
        endpoint, generation = chosen
        # Both the host opener and the receiver independently compute this
        # bracket, including the connector and the existing tty generation.
        stamp = [topology, str(self.path), self.inode, self.superspeed.inode, self.usb2.inode, generation]
        return endpoint, hashlib.sha256(json.dumps(stamp, separators=(",", ":")).encode()).hexdigest()


def bind_receiver(observer, topology, *, usb=Path("/sys/bus/usb/devices"),
                  typec=Path("/sys/class/typec"), tty=Path("/sys/class/tty")):
    """Install in a prospective receiver instance, before sampling or opening."""
    connector = Connector.bind(topology, usb, typec)
    observer.lookup = partial(connector.lookup, usb=usb, typec=typec, tty=tty, lookup_acm=observer.lookup)
    return connector
