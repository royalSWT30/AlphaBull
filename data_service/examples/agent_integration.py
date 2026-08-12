"""Minimal downstream integration example.

Run after starting the service with ``.\run_demo.ps1``.
"""

from client import DataClient, DataServiceError


client = DataClient("http://127.0.0.1:8000")
snapshot = client.company_snapshot("300750.SZ", as_of="2026-08-12T15:00:00+08:00")

print("snapshot_id:", snapshot["snapshot_id"])
print("quality:", snapshot["metadata"])

evidence = client.search_evidence(
    query="经营概况",
    symbol="300750.SZ",
    available_before="2026-08-12T15:00:00+08:00",
)
print("evidence:", evidence["results"])

# Demo fixtures intentionally fail this guard. Formal data must pass it before
# it is sent to an investment-research agent.
try:
    client.require_trusted(snapshot)
except DataServiceError as exc:
    print("formal-analysis guard:", exc)

# Agent frameworks should send only the snapshot and selected evidence to the
# model, then register the resulting structured signal using register_run and
# register_signal.
