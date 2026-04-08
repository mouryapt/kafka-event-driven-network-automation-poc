"""
topology_model.py — Neo4j graph model for network topology, inventory, and service modelling.

Defines the node/relationship schema and provides CRUD operations for:
  - Network devices (routers, switches, servers)
  - Interfaces and physical connections
  - Services hosted on devices
  - Service dependencies

For local POC, uses an in-memory graph representation (networkx).
In production, replace with neo4j-driver calls.
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


# ─── Domain Types ──────────────────────────────────────────────────────────────

class DeviceType(Enum):
    ROUTER = "ROUTER"
    SWITCH = "SWITCH"
    SERVER = "SERVER"
    FIREWALL = "FIREWALL"


class ServiceTier(Enum):
    GOLD = "GOLD"       # 99.99% SLA
    SILVER = "SILVER"   # 99.9% SLA
    BRONZE = "BRONZE"   # 99% SLA


@dataclass
class Device:
    id: str
    hostname: str
    device_type: DeviceType
    vendor: str
    site: str
    ip_address: str
    is_active: bool = True


@dataclass
class Interface:
    id: str
    device_id: str
    name: str           # e.g. "GigabitEthernet0/0"
    bandwidth_mbps: int
    protocol: str       # e.g. "BGP", "OSPF", "STATIC"


@dataclass
class Service:
    id: str
    name: str
    service_type: str
    sla_tier: ServiceTier
    host_device_id: str


@dataclass
class Connection:
    from_device_id: str
    to_device_id: str
    via_interface_id: str
    bandwidth_mbps: int
    latency_ms: float


@dataclass
class ServiceDependency:
    upstream_service_id: str
    downstream_service_id: str


# ─── In-Memory Graph (networkx replacement for local POC) ─────────────────────

class NetworkTopologyGraph:
    """
    In-memory network topology graph.

    Models devices as nodes and connections as edges.
    Provides topology traversal, impact analysis, and inventory queries.

    In production: backed by Neo4j via neo4j-driver.
    """

    def __init__(self):
        self._devices: dict[str, Device] = {}
        self._interfaces: dict[str, Interface] = {}
        self._services: dict[str, Service] = {}
        self._connections: list[Connection] = []
        self._service_deps: list[ServiceDependency] = []

    # ── Device CRUD ──────────────────────────────────────────────────────────

    def add_device(self, device: Device) -> None:
        self._devices[device.id] = device

    def get_device(self, device_id: str) -> Optional[Device]:
        return self._devices.get(device_id)

    def get_all_devices(self) -> list[Device]:
        return list(self._devices.values())

    def get_devices_by_site(self, site: str) -> list[Device]:
        return [d for d in self._devices.values() if d.site == site]

    def get_devices_by_type(self, device_type: DeviceType) -> list[Device]:
        return [d for d in self._devices.values() if d.device_type == device_type]

    # ── Interface & Connection ────────────────────────────────────────────────

    def add_interface(self, interface: Interface) -> None:
        self._interfaces[interface.id] = interface

    def add_connection(self, connection: Connection) -> None:
        self._connections.append(connection)

    def get_neighbours(self, device_id: str) -> list[str]:
        """Return IDs of devices directly connected to this device."""
        neighbours = []
        for conn in self._connections:
            if conn.from_device_id == device_id:
                neighbours.append(conn.to_device_id)
            elif conn.to_device_id == device_id:
                neighbours.append(conn.from_device_id)
        return list(set(neighbours))

    # ── Service & Dependency ──────────────────────────────────────────────────

    def add_service(self, service: Service) -> None:
        self._services[service.id] = service

    def add_service_dependency(self, dep: ServiceDependency) -> None:
        self._service_deps.append(dep)

    def get_services_on_device(self, device_id: str) -> list[Service]:
        return [s for s in self._services.values() if s.host_device_id == device_id]

    # ── Impact Analysis ───────────────────────────────────────────────────────

    def get_impact_radius(self, device_id: str) -> dict:
        """
        Calculate the blast radius if this device fails.
        Returns: affected devices (1-hop neighbours) and impacted services.
        """
        affected_devices = self.get_neighbours(device_id)
        impacted_services = []

        # Services on the failed device
        direct_services = self.get_services_on_device(device_id)
        impacted_services.extend(direct_services)

        # Services on connected devices that depend on this device's services
        for affected_id in affected_devices:
            neighbour_services = self.get_services_on_device(affected_id)
            for svc in neighbour_services:
                # Check if any of its deps are hosted on the failing device
                for dep in self._service_deps:
                    if dep.upstream_service_id == svc.id:
                        upstream = self._services.get(dep.downstream_service_id)
                        if upstream and upstream.host_device_id == device_id:
                            impacted_services.append(svc)

        return {
            "failed_device": device_id,
            "affected_devices": affected_devices,
            "impacted_services": [s.id for s in impacted_services],
            "gold_sla_impacted": any(
                s.sla_tier == ServiceTier.GOLD for s in impacted_services
            ),
        }

    # ── Inventory Queries ─────────────────────────────────────────────────────

    def get_topology_summary(self) -> dict:
        return {
            "total_devices": len(self._devices),
            "total_connections": len(self._connections),
            "total_services": len(self._services),
            "active_devices": sum(1 for d in self._devices.values() if d.is_active),
            "sites": list(set(d.site for d in self._devices.values())),
            "gold_services": sum(
                1 for s in self._services.values() if s.sla_tier == ServiceTier.GOLD
            ),
        }
