"""Fake Eufy Clean coordinators and maps, shaped like jeppesens/eufy-clean's (api/map_stream.py, api/p2p/mapdata.py)."""

from __future__ import annotations

from types import SimpleNamespace

# Pixel types of a Eufy map
NOTHING, WALL, FLOOR, CARPET = 0, 1, 2, 3
WIDTH, HEIGHT = 22, 12
ORIGIN = (-50, -30)  # cm


def apartment() -> list[list[tuple[int, int]]]:
    """Two rooms side by side (ids 0 and 1, as an S1 Pro numbers them) as (room id, pixel type), rows top-down: walls
    around, a door between them. 60: no room data, 62: a wall."""
    rows = [[(60, NOTHING)] * WIDTH for _ in range(HEIGHT)]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            edge = x in (0, WIDTH - 1) or y in (0, HEIGHT - 1)
            if edge or (x == 11 and not 4 <= y <= 6):
                rows[y][x] = (62, WALL)
            else:
                rows[y][x] = (0 if x < 11 else 1, FLOOR)
    rows[1][1] = (60, NOTHING)  # a corner it never saw: tells the top from the bottom
    return rows


def mask(rows: list[list[tuple[int, int]]], shift: int = 0) -> bytes:
    """A room mask: room id × 4 + pixel type, the bottom row first."""
    return bytes(((room + shift if room < 32 else room) << 2) | kind for row in reversed(rows) for room, kind in row)


def realtime(rows: list[list[tuple[int, int]]]) -> bytes:
    """The robot's own map: four 2-bit pixels a byte, the lowest bits first, the bottom row first."""
    kinds = [kind for row in reversed(rows) for _, kind in row]
    kinds += [0] * (-len(kinds) % 4)
    return bytes(sum(kind << (2 * i) for i, kind in enumerate(kinds[n : n + 4])) for n in range(0, len(kinds), 4))


def map_data(**changes) -> SimpleNamespace:
    """A MapData as the S1 Pro gives it: the room mask alone, 5 cm a pixel."""
    data = SimpleNamespace(
        raw_pixels=b"",
        width=WIDTH,
        height=HEIGHT,
        origin_x=ORIGIN[0],
        origin_y=ORIGIN[1],
        resolution=5,
        room_pixels=mask(apartment()),
        room_outline_width=WIDTH,
        room_outline_height=HEIGHT,
        room_outline_origin_x=ORIGIN[0],
        room_outline_origin_y=ORIGIN[1],
        room_names={0: "Living Room", 1: "Kitchen"},
        virtual_walls=[((0, 0), (0, 20))],
        forbidden_zones=[[(0, 0), (10, 0), (10, 10), (0, 10)]],
        ban_mop_zones=[],
    )
    for name, value in changes.items():
        setattr(data, name, value)
    return data


def pose(x: int, y: int, theta: int = 0) -> SimpleNamespace:
    return SimpleNamespace(x=x, y=y, theta=theta)


class FakeEufyCoordinator:
    """What Vacuum Map reads from a Eufy Clean coordinator, followed over MQTT."""

    def __init__(self, device_id: str = "eufy1", **changes) -> None:
        self.device_id = device_id
        self.device_model = "T2351"
        self.connection_type = "mqtt"
        self.receives_map = True
        self.data = SimpleNamespace(activity="cleaning", charging=False, rooms=[])
        self.p2p = None
        self._map_data = map_data()
        self._robot_pixel = (12, 9)
        self._robot_trail = [(8, 4), (12, 4), (12, 9)]
        self._dock_pixel = (2, 2)
        self.listeners: list = []
        for name, value in changes.items():
            setattr(self, name, value)

    def async_add_listener(self, listener):
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    def notify(self) -> None:
        for listener in list(self.listeners):
            listener()


def local_state(**changes) -> SimpleNamespace:
    """The state of the local connection (P2PMap)."""
    state = SimpleNamespace(
        has_map=True,
        pose=pose(10, 15, 157),
        dock=pose(-40, -20),
        # (x, y, flags): swept, then swept and mopped, then the way home, then a new line
        path=[(0, 0, 0x10), (10, 0, 0), (10, 15, 2), (20, 15, 2), (30, 15, 4), (0, 5, 0x10), (5, 5, 0)],
        obstacles=[SimpleNamespace(object_type="PET_WASTE", points=((5, 5), (6, 6)))],
    )
    for name, value in changes.items():
        setattr(state, name, value)
    return state
