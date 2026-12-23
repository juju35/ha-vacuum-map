"""Fake Narwal, Valetudo and Ecovacs robots, shaped like what their integrations give, on one small home: two rooms side
by side with their walls, a door between them."""

from __future__ import annotations

import base64
import io
import json
import struct
import zlib
from types import SimpleNamespace

from PIL import Image

WIDTH, HEIGHT = 22, 12
OUT, WALL = 0, -1


def home() -> list[list[int]]:
    """Rows top-down: 0 outside, -1 wall, 1 and 2 the rooms. The top left corner is not known: it tells the top from the
    bottom."""
    rows = [[1 if x < 11 else 2 for x in range(WIDTH)] for _ in range(HEIGHT)]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            if x in (0, WIDTH - 1) or y in (0, HEIGHT - 1) or (x == 11 and not 4 <= y <= 6):
                rows[y][x] = WALL
    rows[1][1] = OUT
    return rows


# --- Narwal


def varint(value: int) -> bytes:
    out = b""
    while value > 127:
        out += bytes([value & 127 | 128])
        value >>= 7
    return out + bytes([value])


def narwal_pixels(rows: list[list[int]]) -> bytes:
    """Room × 256 + type (0x10: a wall of the room), the bottom row first, in a zlib-packed protobuf field."""
    code = {OUT: 0, WALL: (1 << 8) | 0x10, 1: (1 << 8) | 1, 2: (2 << 8) | 1}
    body = b"".join(varint(code[value]) for row in reversed(rows) for value in row)
    return zlib.compress(b"\x0a" + varint(len(body)) + body)


def narwal_state(**changes) -> SimpleNamespace:
    points = [(-90, -50), (-80, -50), (-80, -45), (-70, -45)]
    map_data = SimpleNamespace(
        compressed_map=narwal_pixels(home()),
        width=WIDTH,
        height=HEIGHT,
        resolution=50,
        origin_x=-100,
        origin_y=-55,
        dock_x=2.0,
        dock_y=2.0,
        rooms=[SimpleNamespace(room_id=1, display_name="Living room"), SimpleNamespace(room_id=2, display_name="")],
        obstacles=[SimpleNamespace(type_id=2, center_x=-95.0, center_y=-50.0, display_name="Double Bed")],
    )
    display = SimpleNamespace(
        robot_x=-85.0,
        robot_y=-50.0,
        robot_heading=90.0,
        trajectory_signature=(1, 2, 3),
        trajectory_breaks=(2,),
        trajectory_points=lambda: list(points),
    )
    for name, value in changes.items():
        setattr(map_data if hasattr(map_data, name) else display, name, value)
    return SimpleNamespace(map_data=map_data, map_display_data=display)


class FakeNarwalCoordinator:
    def __init__(self) -> None:
        self.client = SimpleNamespace(state=narwal_state())
        self.listeners: list = []

    def async_add_listener(self, listener):
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    def notify(self) -> None:
        for listener in list(self.listeners):
            listener()


# --- Valetudo


def valetudo_map(**changes) -> dict:
    """The home at 5 cm a pixel, its top left corner at pixel (400, 300)."""

    def runs(label: int) -> list[int]:
        return [
            v
            for y, row in enumerate(home())
            for x, value in enumerate(row)
            if value == label
            for v in (400 + x, 300 + y, 1)
        ]

    def entity(kind: str, *points: float, **meta) -> dict:
        placed = [round((v + (300 if i % 2 else 400)) * 5) for i, v in enumerate(points)]
        return {"__class": "MapEntity", "type": kind, "points": placed, "metaData": meta}

    data = {
        "__class": "ValetudoMap",
        "metaData": {"version": 2},
        "size": {"x": 5120, "y": 5120},
        "pixelSize": 5,
        "layers": [
            {"type": "wall", "metaData": {}, "compressedPixels": runs(WALL)},
            {"type": "segment", "metaData": {"segmentId": "16", "name": "Living room"}, "compressedPixels": runs(1)},
            {"type": "segment", "metaData": {"segmentId": "17"}, "compressedPixels": runs(2)},
        ],
        "entities": [
            entity("charger_location", 2, 9, angle=0),
            entity("robot_position", 15, 5, angle=0),
            entity("path", 2, 9, 8, 9, 8, 5),
            entity("predicted_path", 8, 5, 20, 5),
            entity("virtual_wall", 12, 2, 18, 2),
            entity("no_go_area", 2, 2, 4, 2, 4, 4, 2, 4),
            entity("no_mop_area", 5, 2, 7, 2, 7, 4, 5, 4),
            entity("obstacle", 6, 6, label="Shoes 87%"),
        ],
    }
    data.update(changes)
    return data


def valetudo_png(data: dict) -> bytes:
    """The placeholder picture that carries the map."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\x00"))
        + chunk(b"zTXt", b"ValetudoMap\x00\x00" + zlib.compress(json.dumps(data).encode()))
        + chunk(b"IEND", b"")
    )


# --- Ecovacs


class RoomsEvent(SimpleNamespace):
    """deebot_client.events.RoomsEvent."""


class MapInfoEvent(SimpleNamespace):
    """deebot_client.events.map.MapInfoEvent."""


class CachedMapInfoEvent(SimpleNamespace):
    """deebot_client.events.map.CachedMapInfoEvent."""


def ecovacs_png() -> str:
    """The pixels as the library draws them: an indexed picture."""
    image = Image.new("P", (WIDTH, HEIGHT))
    image.putpalette([0] * 768)
    image.putdata([{OUT: 0, WALL: 2, 1: 1, 2: 7}[value] for row in home() for value in row])
    out = io.BytesIO()
    image.save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def ecovacs_svg(picture: bool = True, robot: tuple[float, float] = (5, -1), turned: bool = False) -> str:
    """The library's SVG, its top left corner at (-10, -6): the path in tenths of 50 mm × 2, y up."""
    image = f'<image height="12" href="data:image/png;base64,{ecovacs_png()}" width="22" x="-10" y="-6"/>'
    # Without a picture, the map turned by 90° clockwise: (x, y) becomes (-y, x)
    zone = "M4-8v2h-2v-2z" if turned else "M-8-4h2v2h-2z"
    x, y = (-robot[1], robot[0]) if turned else robot
    return (
        '<svg viewBox="-10 -6 22 12" xmlns="http://www.w3.org/2000/svg">'
        f"{image if picture else ''}"
        '<defs><g id="d"><circle r="5"/></g><g id="c"><path d="M4-6.4C4-4.2 0 0 0 0z" fill="#ffe605"/></g></defs>'
        f'<g class="w s2"><path class="v" d="M2-4h6"/><path class="m" d="{zone}"/></g>'
        '<path d="M-40-15h30v20m5 5l10-5" fill="none" transform="scale(0.2-0.2)"/>'
        f'<use href="#d" x="{x}" y="{y}"/><use href="#c" x="-8" y="3"/>'
        "<style>.w path{stroke-dasharray: 4}</style></svg>"
    )


def ecovacs_info() -> bytes:
    """A `MapInfoEvent`, decompressed: the home and its two rooms, in mm, y up."""
    left, right = "-500,300;50,300;50,-300;-500,-300", "50,300;600,300;600,-300;50,-300"
    home_outline = "0;-500,300,1;600,300,1;600,-300,1;-500,-300,1"
    return json.dumps([["1", home_outline], ["2", f"5;{left};", f"8;{right};"], ["6", ""]]).encode()


class FakeDeebot:
    """What Vacuum Map reads of a deebot-client device."""

    def __init__(self, did: str = "bot1") -> None:
        self.device_info = {"did": did}
        self.svg: str | None = ecovacs_svg()
        self.last: dict[type, object] = {
            RoomsEvent: RoomsEvent(
                rooms=[
                    SimpleNamespace(id=5, name="Living room", coordinates="-500,300;50,300;50,-300;-500,-300"),
                    SimpleNamespace(id=8, name="Kitchen", coordinates="50,300;600,300;600,-300;50,-300"),
                ]
            )
        }
        self.map = SimpleNamespace(get_svg_map=lambda: self.svg)
        self.events = SimpleNamespace(get_last_event=self.last.get)
