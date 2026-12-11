# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""World definition models.

A World describes the game-independent geography and containers
that a story module can place clues into. The quest engine works
against this abstraction; the PZ adapter maps it onto real in-game
coordinates and containers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ContainerType(str, Enum):
    """What kind of container a clue can be placed in."""

    SHELF = "shelf"
    DESK = "desk"
    CABINET = "cabinet"
    DRAWER = "drawer"
    MAILBOX = "mailbox"
    TRASH = "trash"
    CORPSE = "corpse"
    VEHICLE = "vehicle"
    FLOOR = "floor"
    SAFE = "safe"
    CUSTOM = "custom"


@dataclass
class ItemSlot:
    """A specific slot within a container that can hold an item.

    In PZ terms this maps to a particular item type that gets
    addItem'd to the container's inventory.
    """

    slot_id: str
    label: str  # human-readable, e.g. "crumpled note"
    item_type: str = "Base.Notebook"  # PZ item type for the adapter
    max_pages: int = 1  # for readable items


@dataclass
class Container:
    """A searchable container at a location.

    Each container has a type and a set of item slots where
    clues can be placed.
    """

    container_id: str
    label: str  # e.g. "kitchen counter", "filing cabinet"
    container_type: ContainerType = ContainerType.CUSTOM
    slots: list[ItemSlot] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)  # for story module filtering


@dataclass
class Location:
    """A distinct place in the world where the player can go.

    Locations have an ID, a human-readable name, optional coordinates
    (absolute X, Y for PZ), and a set of containers.
    """

    location_id: str
    name: str
    description: str = ""

    # PZ absolute coordinates (cell * 300 + relative)
    # None means the adapter must resolve them from a map lookup.
    x: Optional[int] = None
    y: Optional[int] = None
    level: int = 0  # z-level, 0 = ground floor

    containers: list[Container] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)  # e.g. ["residential", "abandoned"]
    connected_to: list[str] = field(default_factory=list)  # location_ids for adjacency

    def get_container(self, container_id: str) -> Optional[Container]:
        """Find a container by ID."""
        for c in self.containers:
            if c.container_id == container_id:
                return c
        return None


@dataclass
class World:
    """The complete world definition that story modules generate quests in.

    A World is game-independent: it describes locations, containers,
    and their relationships. The PZ adapter maps this onto the actual
    game map.
    """

    world_id: str
    name: str
    description: str = ""
    locations: list[Location] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def get_location(self, location_id: str) -> Optional[Location]:
        """Find a location by ID."""
        for loc in self.locations:
            if loc.location_id == location_id:
                return loc
        return None

    def locations_with_tag(self, tag: str) -> list[Location]:
        """Get all locations matching a tag."""
        return [loc for loc in self.locations if tag in loc.tags]

    def validate(self) -> list[str]:
        """Check world definition for problems. Returns list of error strings."""
        errors = []

        # Check for duplicate location IDs
        loc_ids = [loc.location_id for loc in self.locations]
        dupes = [lid for lid in loc_ids if loc_ids.count(lid) > 1]
        if dupes:
            errors.append(f"Duplicate location IDs: {set(dupes)}")

        # Check connected_to references exist
        for loc in self.locations:
            for ref in loc.connected_to:
                if ref not in loc_ids:
                    errors.append(
                        f"Location '{loc.location_id}' references "
                        f"non-existent connection '{ref}'"
                    )

        # Check for duplicate container IDs within each location
        for loc in self.locations:
            cids = [c.container_id for c in loc.containers]
            cdupes = [cid for cid in cids if cids.count(cid) > 1]
            if cdupes:
                errors.append(
                    f"Duplicate container IDs in '{loc.location_id}': {set(cdupes)}"
                )

        return errors
