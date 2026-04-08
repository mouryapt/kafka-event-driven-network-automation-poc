"""
test_topology_model.py — Unit tests for the network topology graph model.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from graph.topology_model import (
    NetworkTopologyGraph, Device, Interface, Service, Connection,
    ServiceDependency, DeviceType, ServiceTier
)


def make_device(id="D001", hostname="router-01", site="LON-DC1",
                device_type=DeviceType.ROUTER) -> Device:
    return Device(id=id, hostname=hostname, device_type=device_type,
                  vendor="Cisco", site=site, ip_address="10.0.0.1")


def make_service(id="SVC001", host_device_id="D001",
                 tier=ServiceTier.GOLD) -> Service:
    return Service(id=id, name=f"Service {id}", service_type="BGP_ROUTING",
                   sla_tier=tier, host_device_id=host_device_id)


class TestDeviceOperations:

    def test_add_and_get_device(self):
        g = NetworkTopologyGraph()
        d = make_device()
        g.add_device(d)
        assert g.get_device("D001") == d

    def test_get_nonexistent_device_returns_none(self):
        g = NetworkTopologyGraph()
        assert g.get_device("MISSING") is None

    def test_get_all_devices(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        g.add_device(make_device("D002"))
        assert len(g.get_all_devices()) == 2

    def test_filter_by_site(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001", site="LON-DC1"))
        g.add_device(make_device("D002", site="MAN-DC1"))
        g.add_device(make_device("D003", site="LON-DC1"))
        assert len(g.get_devices_by_site("LON-DC1")) == 2
        assert len(g.get_devices_by_site("MAN-DC1")) == 1

    def test_filter_by_type(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001", device_type=DeviceType.ROUTER))
        g.add_device(make_device("D002", device_type=DeviceType.SWITCH))
        g.add_device(make_device("D003", device_type=DeviceType.ROUTER))
        routers = g.get_devices_by_type(DeviceType.ROUTER)
        assert len(routers) == 2

    def test_empty_graph_returns_empty_list(self):
        g = NetworkTopologyGraph()
        assert g.get_all_devices() == []


class TestConnections:

    def test_add_connection_and_get_neighbours(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        g.add_device(make_device("D002"))
        conn = Connection(from_device_id="D001", to_device_id="D002",
                          via_interface_id="IF001", bandwidth_mbps=10000, latency_ms=1.5)
        g.add_connection(conn)
        assert "D002" in g.get_neighbours("D001")
        assert "D001" in g.get_neighbours("D002")  # bidirectional

    def test_no_connections_returns_empty_neighbours(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        assert g.get_neighbours("D001") == []

    def test_multiple_neighbours(self):
        g = NetworkTopologyGraph()
        for i in range(1, 5):
            g.add_device(make_device(f"D{i:03d}"))
        for i in range(2, 5):
            g.add_connection(Connection(
                from_device_id="D001", to_device_id=f"D{i:03d}",
                via_interface_id=f"IF{i:03d}", bandwidth_mbps=1000, latency_ms=2.0
            ))
        assert len(g.get_neighbours("D001")) == 3


class TestServiceOperations:

    def test_add_and_retrieve_service(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        svc = make_service("SVC001", "D001", ServiceTier.GOLD)
        g.add_service(svc)
        services = g.get_services_on_device("D001")
        assert len(services) == 1
        assert services[0].id == "SVC001"

    def test_no_services_on_device(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        assert g.get_services_on_device("D001") == []

    def test_multiple_services_per_device(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        for i in range(3):
            g.add_service(make_service(f"SVC{i:03d}", "D001"))
        assert len(g.get_services_on_device("D001")) == 3


class TestImpactAnalysis:

    def _build_test_graph(self) -> NetworkTopologyGraph:
        g = NetworkTopologyGraph()
        for i in range(1, 4):
            g.add_device(make_device(f"D{i:03d}", site="LON-DC1"))
        g.add_connection(Connection("D001", "D002", "IF001", 10000, 1.5))
        g.add_connection(Connection("D001", "D003", "IF002", 10000, 1.5))
        g.add_service(make_service("SVC001", "D001", ServiceTier.GOLD))
        g.add_service(make_service("SVC002", "D002", ServiceTier.SILVER))
        return g

    def test_impact_radius_returns_affected_devices(self):
        g = self._build_test_graph()
        result = g.get_impact_radius("D001")
        assert set(result["affected_devices"]) == {"D002", "D003"}

    def test_impact_radius_includes_failed_device_id(self):
        g = self._build_test_graph()
        result = g.get_impact_radius("D001")
        assert result["failed_device"] == "D001"

    def test_gold_sla_impacted_when_gold_service_on_failed_device(self):
        g = self._build_test_graph()
        result = g.get_impact_radius("D001")
        # D001 hosts SVC001 (GOLD tier)
        assert result["gold_sla_impacted"] is True

    def test_gold_sla_not_impacted_when_no_gold_on_failed_device(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        g.add_service(make_service("SVC001", "D001", ServiceTier.BRONZE))
        result = g.get_impact_radius("D001")
        assert result["gold_sla_impacted"] is False

    def test_isolated_device_has_no_affected_devices(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        result = g.get_impact_radius("D001")
        assert result["affected_devices"] == []


class TestTopologySummary:

    def test_summary_counts(self):
        g = NetworkTopologyGraph()
        g.add_device(make_device("D001"))
        g.add_device(make_device("D002"))
        g.add_connection(Connection("D001", "D002", "IF001", 1000, 1.0))
        g.add_service(make_service("SVC001", "D001", ServiceTier.GOLD))
        summary = g.get_topology_summary()
        assert summary["total_devices"] == 2
        assert summary["total_connections"] == 1
        assert summary["total_services"] == 1
        assert summary["gold_services"] == 1

    def test_empty_graph_summary(self):
        g = NetworkTopologyGraph()
        summary = g.get_topology_summary()
        assert summary["total_devices"] == 0
        assert summary["total_connections"] == 0
