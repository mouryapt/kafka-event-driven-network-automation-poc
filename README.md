# Kafka Event-Driven Network Automation POC

Event-driven microservices platform for network automation — Apache Kafka event streaming, graph database topology modelling, GraphQL API layer, Argo workflow orchestration, and Python network device automation.

Built to demonstrate the Technical Architect capabilities required for the **X4 Technology** role.

## Architecture

```
Network Devices / OSS Sources
        │
        ▼
┌─────────────────────────────────────────┐
│  KAFKA EVENT STREAMING LAYER            │
│  Topics: device.events, topology.changes│  ← Producer/Consumer microservices
│  Schema Registry: Avro schemas          │
└─────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────┐
│  GRAPH DATABASE (Neo4j)                 │
│  Nodes: Device, Interface, Service      │  ← Network topology & inventory model
│  Relationships: CONNECTED_TO, HOSTS     │
└─────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────┐
│  GRAPHQL API LAYER                      │
│  Schema: topology, services, events     │  ← Unified API for OSS/BSS consumers
│  Resolvers: Neo4j + Kafka query         │
└─────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────┐
│  ARGO WORKFLOWS ORCHESTRATION           │
│  Workflows: device-onboard, audit, sync │  ← Automated network operations
└─────────────────────────────────────────┘
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Event Streaming | Apache Kafka |
| Topology Store | Neo4j (Graph Database) |
| API Layer | GraphQL (Strawberry Python) |
| Orchestration | Argo Workflows |
| Automation | Python |
| Infrastructure | Kubernetes, Terraform |

## Project Structure

```
├── kafka/
│   ├── producer.py                # Network event producer (device.events topic)
│   └── consumer.py                # Topology update consumer
├── graph/
│   ├── topology_model.py          # Neo4j graph model: devices, interfaces, services
│   └── cypher_queries.py          # Reusable Cypher queries for topology traversal
├── api/
│   └── schema.py                  # GraphQL schema + resolvers (Strawberry)
├── argo/
│   └── device_onboard_workflow.yaml  # Argo Workflow DAG for device onboarding
├── tests/
│   ├── test_topology_model.py     # Unit tests for graph topology model
│   └── test_kafka_producer.py     # Unit tests for Kafka event schema validation
└── README.md
```

## Key Design Decisions

### Kafka Topic Design
- `device.events` — raw device state change events (link up/down, config changes)
- `topology.changes` — processed topology delta events consumed by graph updater
- `service.alerts` — derived service impact events for OSS notification layer
- Avro schema registry for type-safe, versioned event contracts

### Graph Database Schema
```
(Device {id, hostname, type, vendor, site})
  -[:CONNECTED_TO {interface, bandwidth, protocol}]->
(Device)
  -[:HOSTS]->
(Service {id, name, type, sla_tier})
  -[:DEPENDS_ON]->
(Service)
```

### GraphQL API Design
- Schema-first: type definitions define the contract, resolvers are implementation
- Federated: topology queries resolve from Neo4j, event queries resolve from Kafka consumer cache
- Single entry point for OSS/BSS consumers — no direct database access from clients

### Argo Workflow Pattern
- DAG-based: tasks with explicit dependencies, retry policies, timeout guards
- GitOps: workflow templates versioned in Git, synced via Argo CD
- Parameterised: device_id, site, vendor passed as workflow inputs for reuse

## Author

Mourya Padmanabhuni — Technical Architect
[GitHub](https://github.com/mouryapt) | [LinkedIn](https://www.linkedin.com/in/mourya-padmanabhuni/)
