"""
producer.py — Network event producer for the device.events Kafka topic.

Simulates network device state change events (link up/down, config changes,
device registration) and publishes them as Avro-schema-validated JSON messages.

In production: connects to real Kafka brokers via kafka-python or confluent-kafka.
For local POC: validates event schemas and simulates publish.
"""

import json
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


# ─── Event Schema (Avro-equivalent in Python dataclasses) ────────────────────

class EventType(Enum):
    DEVICE_REGISTERED   = "DEVICE_REGISTERED"
    LINK_UP             = "LINK_UP"
    LINK_DOWN           = "LINK_DOWN"
    CONFIG_CHANGED      = "CONFIG_CHANGED"
    SERVICE_DEGRADED    = "SERVICE_DEGRADED"
    SERVICE_RESTORED    = "SERVICE_RESTORED"


@dataclass
class NetworkEvent:
    """Schema for device.events Kafka topic messages."""
    event_id: str
    event_type: str
    device_id: str
    timestamp: str
    site: str
    payload: dict
    schema_version: str = "1.0"
    source_system: str = "network-automation-poc"

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def validate(cls, event: "NetworkEvent") -> tuple[bool, list[str]]:
        """Validate event against schema rules."""
        errors = []
        if not event.event_id:
            errors.append("event_id is required")
        if event.event_type not in [e.value for e in EventType]:
            errors.append(f"Invalid event_type: {event.event_type}")
        if not event.device_id:
            errors.append("device_id is required")
        if not event.timestamp:
            errors.append("timestamp is required")
        if not event.site:
            errors.append("site is required")
        return len(errors) == 0, errors


# ─── Event Factory ────────────────────────────────────────────────────────────

class NetworkEventFactory:
    """Creates validated NetworkEvent objects for common network event types."""

    @staticmethod
    def link_up(device_id: str, site: str, interface: str, bandwidth_mbps: int) -> NetworkEvent:
        return NetworkEvent(
            event_id=str(uuid.uuid4()),
            event_type=EventType.LINK_UP.value,
            device_id=device_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            site=site,
            payload={
                "interface": interface,
                "bandwidth_mbps": bandwidth_mbps,
                "previous_state": "DOWN",
            },
        )

    @staticmethod
    def link_down(device_id: str, site: str, interface: str, reason: Optional[str] = None) -> NetworkEvent:
        return NetworkEvent(
            event_id=str(uuid.uuid4()),
            event_type=EventType.LINK_DOWN.value,
            device_id=device_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            site=site,
            payload={
                "interface": interface,
                "reason": reason or "UNKNOWN",
                "previous_state": "UP",
            },
        )

    @staticmethod
    def device_registered(device_id: str, site: str, hostname: str,
                          vendor: str, device_type: str) -> NetworkEvent:
        return NetworkEvent(
            event_id=str(uuid.uuid4()),
            event_type=EventType.DEVICE_REGISTERED.value,
            device_id=device_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            site=site,
            payload={
                "hostname": hostname,
                "vendor": vendor,
                "device_type": device_type,
            },
        )

    @staticmethod
    def config_changed(device_id: str, site: str, changed_by: str,
                       change_ref: str) -> NetworkEvent:
        return NetworkEvent(
            event_id=str(uuid.uuid4()),
            event_type=EventType.CONFIG_CHANGED.value,
            device_id=device_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            site=site,
            payload={
                "changed_by": changed_by,
                "change_reference": change_ref,
                "config_diff_lines": 12,
            },
        )


# ─── Simulated Producer ────────────────────────────────────────────────────────

class NetworkEventProducer:
    """
    Kafka producer for the device.events topic.

    In production: uses confluent-kafka Producer with schema registry.
    For POC: validates and logs events to a local buffer.
    """

    TOPIC = "device.events"

    def __init__(self):
        self._published: list[NetworkEvent] = []

    def publish(self, event: NetworkEvent) -> bool:
        is_valid, errors = NetworkEvent.validate(event)
        if not is_valid:
            raise ValueError(f"Schema validation failed: {errors}")
        self._published.append(event)
        return True

    def published_count(self) -> int:
        return len(self._published)

    def get_published(self) -> list[NetworkEvent]:
        return list(self._published)

    def flush(self) -> int:
        """Simulate Kafka flush — returns number of messages delivered."""
        count = len(self._published)
        return count
