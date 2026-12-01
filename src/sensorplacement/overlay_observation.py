"""Cross-platform, instrumented TCP overlay on a documented graph.

This is a LOCAL application-layer network *emulator*, not Mininet, a PCAP
replayer, the historic Internet Topology Zoo network, or physical IDS sensors.
Every packet is a JSON flow-feature record relayed over real localhost TCP
connections. Receipts are measured at relay processes, not inferred from
Scenario.paths. Ground-truth labels are never sent over the transport.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from typing import Any

import networkx as nx


@dataclass(frozen=True)
class ObservedHop:
    flow_id: int
    node: str
    hop: int
    received_bytes: int
    feature_sha256: str


class LocalTCPOverlay:
    def __init__(self, graph: nx.Graph) -> None:
        self.graph = graph
        self._servers: dict[str, asyncio.AbstractServer] = {}
        self.addresses: dict[str, tuple[str, int]] = {}
        self.hops: list[ObservedHop] = []
        self.delivered_ids: set[int] = set()
        self.captured_features: dict[tuple[int, str], dict[str, float]] = {}
        self._active: bool = False

    async def __aenter__(self) -> 'LocalTCPOverlay':
        try:
            for node in sorted(self.graph.nodes, key=str):
                server = await asyncio.start_server(
                    lambda reader, writer, node=node: self._handle(node, reader, writer),
                    host='127.0.0.1', port=0, limit=2_000_000,
                )
                self._servers[node] = server
                self.addresses[node] = server.sockets[0].getsockname()[:2]
            self._active = True
            return self
        except Exception:
            await self.__aexit__(None, None, None)
            raise

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self._active = False
        for server in self._servers.values():
            server.close()
        await asyncio.gather(*(s.wait_closed() for s in self._servers.values()))
        self._servers.clear()

    async def _handle(self, node: str, reader: asyncio.StreamReader,
                      writer: asyncio.StreamWriter) -> None:
        try:
            line = await asyncio.wait_for(reader.readline(), timeout=15)
            if not line or len(line) > 1_900_000:
                raise ValueError('Empty or overlong transport frame')
            frame = json.loads(line)
            route = frame['route']
            pos = int(frame['hop'])
            fid = int(frame['flow_id'])
            if route[pos] != node or pos >= len(route) or pos < 0:
                raise ValueError('Incorrect hop index or route')
            if set(frame) != {'flow_id', 'route', 'hop', 'features'}:
                raise ValueError('Unexpected transport fields (no labels allowed)')
            if pos and not self.graph.has_edge(route[pos-1], node):
                raise ValueError('Graph connectivity violated')
            digest = hashlib.sha256(json.dumps(frame['features'], sort_keys=True,
                           separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
            self.hops.append(ObservedHop(fid, node, pos, len(line), digest))
            self.captured_features[(fid,node)] = dict(frame['features'])
            if pos == len(route) - 1:
                self.delivered_ids.add(fid)
            else:
                nxt = route[pos + 1]
                if not self.graph.has_edge(node, nxt):
                    raise ValueError('Graph connectivity violated')
                frame['hop'] = pos + 1
                endpoint = self.addresses[nxt]
                r, w = await asyncio.open_connection(*endpoint, limit=2_000_000)
                try:
                    w.write((json.dumps(frame, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8'))
                    await w.drain()
                    reply = json.loads(await asyncio.wait_for(r.readline(), timeout=15))
                    if reply.get('status') != 'delivered':
                        raise RuntimeError('Child relay reported failure')
                finally:
                    w.close()
                    await w.wait_closed()
            writer.write(b'{"status":"delivered"}\n')
            await writer.drain()
        except Exception as exc:
            # Faults travel back to the source; they are never silently counted as delivered.
            writer.write((json.dumps({'status': 'error', 'reason': str(exc)}) + '\n').encode())
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    async def send(self, flow_id: int, route: tuple[str, ...],
                   features: dict[str, Any], *, timeout: float = 30) -> None:
        if not self._active or len(route) < 2:
            raise ValueError('Overlay inactive or invalid route')
        if any(not self.graph.has_edge(u, v) for u, v in zip(route, route[1:])):
            raise ValueError('Route has edge absent from source graph')
        if any(str(k).strip().lower() in {'label', 'truth', 'truth_attack', 'attack_label'} for k in features):
            raise ValueError('Ground-truth labels must never cross the emulated transport')
        if any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in features.values()):
            raise ValueError('Only numeric feature telemetry may cross the overlay')
        writer = None
        try:
            reader, writer = await asyncio.open_connection(*self.addresses[route[0]], limit=2_000_000)
            frame = {'flow_id': flow_id, 'route': list(route), 'hop': 0, 'features': features}
            writer.write((json.dumps(frame, separators=(',', ':'), allow_nan=False)+'\n').encode())
            await writer.drain()
            reply = json.loads(await asyncio.wait_for(reader.readline(), timeout=timeout))
            if reply.get('status') != 'delivered':
                raise RuntimeError(f'Relay failed: {reply}')
        finally:
            if writer:
                writer.close()
                await writer.wait_closed()


def verified_visits(graph: nx.Graph, sent_routes: dict[int, tuple[str, ...]],
                    hops: list[ObservedHop], delivered: set[int]) -> dict[int, set[str]]:
    """Verify each sent flow traversed every documented adjacent hop exactly once."""
    grouped: dict[int, list[ObservedHop]] = {}
    for hop in hops:
        if hop.flow_id not in sent_routes or hop.received_bytes < 20:
            raise ValueError('Unexpected flow receipt')
        grouped.setdefault(hop.flow_id, []).append(hop)
    if set(sent_routes) != delivered or set(sent_routes) != set(grouped):
        raise ValueError('Not all submitted flows were delivered and observed')
    out = {}
    for fid, route in sent_routes.items():
        observed = sorted(grouped[fid], key=lambda h: h.hop)
        if len({h.feature_sha256 for h in observed}) != 1:
            raise ValueError(f'Transport feature payload changed across hops for flow {fid}')
        if [h.hop for h in observed] != list(range(len(route))):
            raise ValueError(f'Incomplete or duplicate observed hops for flow {fid}')
        if tuple(h.node for h in observed) != route:
            raise ValueError(f'Unexpected observed route for flow {fid}')
        if any(not graph.has_edge(u, v) for u, v in zip(route, route[1:])):
            raise ValueError(f'Observed route violates physical graph for flow {fid}')
        out[fid] = set(route)
    return out
