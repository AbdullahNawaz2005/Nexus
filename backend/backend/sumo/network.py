"""SUMO network generator – builds XML files and compiles with netconvert."""
from __future__ import annotations

import logging
import subprocess
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import TYPE_CHECKING, List
from xml.sax.saxutils import quoteattr

from backend.core.config import settings
from backend.schemas.models import Direction, TurnType

if TYPE_CHECKING:
    from backend.traffic.generator import VehicleSpawn

logger = logging.getLogger(__name__)

# ── Route mapping (right-hand traffic) ──────────────────────────────────────

_ROUTE_MAP: dict[tuple[Direction, TurnType], tuple[str, str]] = {
    (Direction.NORTH, TurnType.STRAIGHT): ("edge_N_in", "edge_S_out"),
    (Direction.NORTH, TurnType.LEFT):     ("edge_N_in", "edge_E_out"),
    (Direction.NORTH, TurnType.RIGHT):    ("edge_N_in", "edge_W_out"),
    (Direction.SOUTH, TurnType.STRAIGHT): ("edge_S_in", "edge_N_out"),
    (Direction.SOUTH, TurnType.LEFT):     ("edge_S_in", "edge_W_out"),
    (Direction.SOUTH, TurnType.RIGHT):    ("edge_S_in", "edge_E_out"),
    (Direction.EAST,  TurnType.STRAIGHT): ("edge_E_in", "edge_W_out"),
    (Direction.EAST,  TurnType.LEFT):     ("edge_E_in", "edge_S_out"),
    (Direction.EAST,  TurnType.RIGHT):    ("edge_E_in", "edge_N_out"),
    (Direction.WEST,  TurnType.STRAIGHT): ("edge_W_in", "edge_E_out"),
    (Direction.WEST,  TurnType.LEFT):     ("edge_W_in", "edge_N_out"),
    (Direction.WEST,  TurnType.RIGHT):    ("edge_W_in", "edge_S_out"),
}


def _route_name(direction: Direction, turn: TurnType) -> str:
    """Canonical route name, e.g. ``route_north_straight``."""
    return f"route_{direction.value}_{turn.value}"


class NetworkGenerator:
    """Creates a 4-way SUMO intersection and compiles it to .net.xml."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ── private helpers ────────────────────────────────────────────────────

    def _nodes_path(self) -> Path:
        return self.output_dir / "intersection.nod.xml"

    def _edges_path(self) -> Path:
        return self.output_dir / "intersection.edg.xml"

    def _connections_path(self) -> Path:
        return self.output_dir / "intersection.con.xml"

    def _net_path(self) -> Path:
        return self.output_dir / "intersection.net.xml"

    def _routes_path(self) -> Path:
        return self.output_dir / "intersection.rou.xml"

    # ── XML writers ────────────────────────────────────────────────────────

    def _write_nodes(self) -> Path:
        path = self._nodes_path()
        xml = textwrap.dedent("""\
            <?xml version="1.0" encoding="UTF-8"?>
            <nodes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                   xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/nodes_file.xsd">
                <node id="center" x="0.0" y="0.0" type="traffic_light"/>
                <node id="node_N" x="0.0" y="100.0" type="priority"/>
                <node id="node_S" x="0.0" y="-100.0" type="priority"/>
                <node id="node_E" x="100.0" y="0.0" type="priority"/>
                <node id="node_W" x="-100.0" y="0.0" type="priority"/>
            </nodes>
        """)
        path.write_text(xml, encoding="utf-8")
        return path

    def _write_edges(self) -> Path:
        path = self._edges_path()
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<edges xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
            '       xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/edges_file.xsd">',
        ]
        for label, from_node, to_node in [
            ("edge_N_in",  "node_N", "center"),
            ("edge_N_out", "center", "node_N"),
            ("edge_S_in",  "node_S", "center"),
            ("edge_S_out", "center", "node_S"),
            ("edge_E_in",  "node_E", "center"),
            ("edge_E_out", "center", "node_E"),
            ("edge_W_in",  "node_W", "center"),
            ("edge_W_out", "center", "node_W"),
        ]:
            lines.append(
                f'    <edge id="{label}" from="{from_node}" to="{to_node}" '
                f'numLanes="1" speed="11.11" priority="75" spreadType="right"/>'
            )
        lines.append("</edges>")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def _write_connections(self) -> Path:
        path = self._connections_path()
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<connections xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
            '             xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/connections_file.xsd">',
        ]
        for from_e, to_e in _ROUTE_MAP.values():
            lines.append(
                f'    <connection from="{from_e}" to="{to_e}" '
                'fromLane="0" toLane="0"/>'
            )
        lines.append("</connections>")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    # ── netconvert ─────────────────────────────────────────────────────────

    @staticmethod
    def _find_netconvert() -> str:
        """Locate the netconvert binary."""
        return settings.find_sumo_tool("netconvert")

    # ── public API ─────────────────────────────────────────────────────────

    def generate(self) -> Path:
        """Create XML sources and compile the SUMO network.  Returns .net.xml path."""
        nod = self._write_nodes()
        edg = self._write_edges()
        con = self._write_connections()
        net = self._net_path()

        netconvert = self._find_netconvert()
        cmd = [
            netconvert,
            "--node-files", str(nod),
            "--edge-files", str(edg),
            "--connection-files", str(con),
            "--output-file", str(net),
            "--no-turnarounds", "true",
        ]
        logger.info("Running netconvert: %s", " ".join(cmd))
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"netconvert failed (exit {result.returncode}):\n"
                f"stdout: {result.stdout}\nstderr: {result.stderr}"
            )
        logger.info("Network written to %s", net)
        return net

    def ensure_network(self) -> Path:
        """Generate the network only if the .net.xml does not already exist."""
        net = self._net_path()
        if net.exists():
            logger.debug("Network already exists at %s", net)
            return net
        return self.generate()

    # ── route file ─────────────────────────────────────────────────────────

    def write_routes_file(self, spawns: List[VehicleSpawn]) -> Path:
        """Write a SUMO .rou.xml containing routes and vehicle definitions.

        Parameters
        ----------
        spawns:
            Iterable of :class:`VehicleSpawn` (from ``backend.traffic.generator``).

        Returns
        -------
        Path to the written ``.rou.xml``.
        """
        lines: list[str] = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
            '        xsi:noNamespaceSchemaLocation="http://sumo.dlr.de/xsd/routes_file.xsd">',
            "",
            "    <!-- Vehicle type -->",
            '    <vType id="car" length="4.5" minGap="2.0" maxSpeed="11.11" '
            'width="1.8" accel="2.6" decel="4.5" sigma="0" speedFactor="1"/>',
            "",
            "    <!-- Routes for all 12 turning movements -->",
        ]

        # Emit all 12 route elements
        for (direction, turn), (edge_in, edge_out) in _ROUTE_MAP.items():
            rname = _route_name(direction, turn)
            lines.append(
                f'    <route id="{rname}" edges="{edge_in} {edge_out}"/>'
            )

        lines.append("")
        lines.append("    <!-- Vehicles -->")

        # Sort spawns by departure time for valid SUMO input
        net = ET.parse(self.ensure_network())
        gate_by_edge = {
            edge.get("id"): float(edge.find("lane").get("length")) - 0.6
            for edge in net.findall("edge") if edge.get("id").endswith("_in")
        }
        sorted_spawns = sorted(spawns, key=lambda s: s.spawn_time_s)
        for spawn in sorted_spawns:
            rname = _route_name(spawn.approach, spawn.turn)
            inbound, _ = _ROUTE_MAP[spawn.approach, spawn.turn]
            gate = gate_by_edge[inbound]
            lines.append(
                f'    <vehicle id={quoteattr(spawn.vehicle_id)} '
                f'type="car" route="{rname}" '
                f'depart="{spawn.spawn_time_s:.9f}">\n'
                f'        <stop lane="{inbound}_0" startPos="{gate - 0.1:.2f}" '
                f'endPos="{gate:.2f}" duration="1000000"/>\n'
                '    </vehicle>'
            )

        lines.append("</routes>")

        path = self._routes_path()
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        logger.info("Route file written to %s (%d vehicles)", path, len(spawns))
        return path
