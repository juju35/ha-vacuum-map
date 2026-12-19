"""Reading the device info of a Roborock coordinator."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace

from custom_components.vacuum_map.source import _identifiers

IDS = {("roborock", "abc123")}


@dataclass
class _DataclassDeviceInfo:
    """DeviceInfo as Home Assistant 2026.12 makes it: a dataclass, without dict access."""

    identifiers: set[tuple[str, str]] = field(default_factory=set)


def test_identifiers_dict() -> None:
    assert _identifiers(SimpleNamespace(device_info={"identifiers": IDS})) == IDS


def test_identifiers_dataclass() -> None:
    assert _identifiers(SimpleNamespace(device_info=_DataclassDeviceInfo(IDS))) == IDS


def test_identifiers_missing() -> None:
    assert _identifiers(SimpleNamespace()) == set()
    assert _identifiers(SimpleNamespace(device_info={})) == set()
    assert _identifiers(SimpleNamespace(device_info=_DataclassDeviceInfo())) == set()
