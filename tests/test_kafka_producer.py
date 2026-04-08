"""
test_kafka_producer.py — Unit tests for Kafka event schema validation and producer.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from network_events.producer import (
    NetworkEvent, NetworkEventFactory, NetworkEventProducer, EventType
)


class TestNetworkEventValidation:

    def test_valid_event_passes(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        is_valid, errors = NetworkEvent.validate(event)
        assert is_valid
        assert errors == []

    def test_missing_event_id_fails(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        event.event_id = ""
        is_valid, errors = NetworkEvent.validate(event)
        assert not is_valid
        assert any("event_id" in e for e in errors)

    def test_invalid_event_type_fails(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        event.event_type = "INVALID_TYPE"
        is_valid, errors = NetworkEvent.validate(event)
        assert not is_valid
        assert any("event_type" in e for e in errors)

    def test_missing_device_id_fails(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        event.device_id = ""
        is_valid, errors = NetworkEvent.validate(event)
        assert not is_valid

    def test_missing_site_fails(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        event.site = ""
        is_valid, errors = NetworkEvent.validate(event)
        assert not is_valid


class TestNetworkEventFactory:

    def test_link_up_event_type(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 10000)
        assert event.event_type == EventType.LINK_UP.value

    def test_link_down_event_type(self):
        event = NetworkEventFactory.link_down("D001", "LON-DC1", "GE0/0")
        assert event.event_type == EventType.LINK_DOWN.value

    def test_device_registered_event_type(self):
        event = NetworkEventFactory.device_registered("D001", "LON-DC1", "router-01", "Cisco", "ROUTER")
        assert event.event_type == EventType.DEVICE_REGISTERED.value

    def test_event_has_unique_id(self):
        e1 = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 1000)
        e2 = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 1000)
        assert e1.event_id != e2.event_id

    def test_event_has_timestamp(self):
        event = NetworkEventFactory.link_up("D001", "LON-DC1", "GE0/0", 1000)
        assert event.timestamp and len(event.timestamp) > 0

    def test_link_down_payload_includes_reason(self):
        event = NetworkEventFactory.link_down("D001", "LON", "GE0/0", reason="HARDWARE_FAILURE")
        assert event.payload["reason"] == "HARDWARE_FAILURE"

    def test_link_down_default_reason(self):
        event = NetworkEventFactory.link_down("D001", "LON", "GE0/0")
        assert event.payload["reason"] == "UNKNOWN"

    def test_event_to_json_is_valid(self):
        import json
        event = NetworkEventFactory.config_changed("D001", "LON", "admin", "CHG-001")
        json_str = event.to_json()
        parsed = json.loads(json_str)
        assert parsed["device_id"] == "D001"
        assert parsed["event_type"] == EventType.CONFIG_CHANGED.value


class TestNetworkEventProducer:

    def test_publish_valid_event(self):
        producer = NetworkEventProducer()
        event = NetworkEventFactory.link_up("D001", "LON", "GE0/0", 10000)
        result = producer.publish(event)
        assert result is True

    def test_published_count_increments(self):
        producer = NetworkEventProducer()
        for _ in range(5):
            event = NetworkEventFactory.link_up("D001", "LON", "GE0/0", 1000)
            producer.publish(event)
        assert producer.published_count() == 5

    def test_publish_invalid_event_raises(self):
        producer = NetworkEventProducer()
        event = NetworkEventFactory.link_up("D001", "LON", "GE0/0", 1000)
        event.event_type = "BAD_TYPE"
        with pytest.raises(ValueError):
            producer.publish(event)

    def test_flush_returns_count(self):
        producer = NetworkEventProducer()
        for _ in range(3):
            producer.publish(NetworkEventFactory.link_up("D001", "LON", "GE0/0", 1000))
        assert producer.flush() == 3

    def test_get_published_returns_all(self):
        producer = NetworkEventProducer()
        e1 = NetworkEventFactory.link_up("D001", "LON", "GE0/0", 1000)
        e2 = NetworkEventFactory.link_down("D002", "MAN", "GE0/1")
        producer.publish(e1)
        producer.publish(e2)
        published = producer.get_published()
        assert len(published) == 2
        assert published[0].event_id == e1.event_id
