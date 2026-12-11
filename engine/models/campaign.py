# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Campaign package models.

A Campaign is the final export artifact: a JSON bundle containing
everything the PZ adapter needs to place clues in-game and track
quest progression. It's the bridge between the Python engine and
the Lua mod.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


@dataclass
class PlacedClue:
    """A clue with all placement and content information resolved.

    This is what the PZ adapter reads: it knows exactly where to
    place the item, what text it contains, and what quest state
    finding it should trigger.
    """

    clue_id: str
    node_id: str  # back-reference to QuestGraph node

    # Placement
    location_id: str
    container_id: str
    item_type: str  # PZ item type, e.g. "Base.Notebook"

    # Content
    title: str
    content: str  # the readable text, may contain PAGE delimiters
    clue_type: str  # from story module

    # Quest logic
    points_to_location: Optional[str] = None
    unlocks_nodes: list[str] = field(default_factory=list)
    spoiler_level: int = 0

    # PZ coordinates (absolute)
    x: Optional[int] = None
    y: Optional[int] = None
    level: int = 0

    metadata: dict = field(default_factory=dict)


@dataclass
class CampaignMetadata:
    """Metadata about the generated campaign."""

    campaign_id: str
    seed: int
    story_module_id: str
    story_module_version: str
    world_id: str
    generated_at: str = ""
    engine_version: str = ""
    title: str = ""
    description: str = ""
    estimated_playtime: str = ""

    def __post_init__(self):
        if not self.generated_at:
            self.generated_at = datetime.utcnow().isoformat()


@dataclass
class QuestObjective:
    """A player-facing objective for the quest log."""

    objective_id: str
    text: str
    node_id: str  # triggers when this quest node is reached
    completed_by_node: str = ""  # marks complete when this node is found
    sort_order: int = 0
    is_optional: bool = False


@dataclass
class MapMarker:
    """A marker to show on the PZ map."""

    marker_id: str
    label: str
    x: int
    y: int
    icon: str = "default"  # PZ map marker symbol
    visible_after_node: str = ""  # show only after this node is found
    metadata: dict = field(default_factory=dict)


@dataclass
class Campaign:
    """A complete campaign package ready for the PZ adapter.

    This is serialized to JSON and placed in the campaigns/ directory.
    The PZ Lua mod reads this file at game load time.
    """

    metadata: CampaignMetadata
    clues: list[PlacedClue] = field(default_factory=list)
    objectives: list[QuestObjective] = field(default_factory=list)
    markers: list[MapMarker] = field(default_factory=list)

    # Solution data — may be encrypted for spoiler protection
    solution: dict = field(default_factory=dict)
    solution_encrypted: bool = False

    # Character info for the quest log
    characters: dict = field(default_factory=dict)  # char_id -> display info

    def get_clue(self, clue_id: str) -> Optional[PlacedClue]:
        """Find a placed clue by ID."""
        for clue in self.clues:
            if clue.clue_id == clue_id:
                return clue
        return None

    def to_dict(self) -> dict:
        """Serialize to a dict suitable for JSON export."""
        return {
            "metadata": {
                "campaign_id": self.metadata.campaign_id,
                "seed": self.metadata.seed,
                "story_module_id": self.metadata.story_module_id,
                "story_module_version": self.metadata.story_module_version,
                "world_id": self.metadata.world_id,
                "generated_at": self.metadata.generated_at,
                "engine_version": self.metadata.engine_version,
                "title": self.metadata.title,
                "description": self.metadata.description,
            },
            "clues": [
                {
                    "clue_id": c.clue_id,
                    "node_id": c.node_id,
                    "location_id": c.location_id,
                    "container_id": c.container_id,
                    "item_type": c.item_type,
                    "title": c.title,
                    "content": c.content,
                    "clue_type": c.clue_type,
                    "points_to_location": c.points_to_location,
                    "unlocks_nodes": c.unlocks_nodes,
                    "spoiler_level": c.spoiler_level,
                    "x": c.x,
                    "y": c.y,
                    "level": c.level,
                }
                for c in self.clues
            ],
            "objectives": [
                {
                    "objective_id": o.objective_id,
                    "text": o.text,
                    "node_id": o.node_id,
                    "completed_by_node": o.completed_by_node,
                    "sort_order": o.sort_order,
                    "is_optional": o.is_optional,
                }
                for o in self.objectives
            ],
            "markers": [
                {
                    "marker_id": m.marker_id,
                    "label": m.label,
                    "x": m.x,
                    "y": m.y,
                    "icon": m.icon,
                    "visible_after_node": m.visible_after_node,
                }
                for m in self.markers
            ],
            "characters": self.characters,
            "solution": self.solution if not self.solution_encrypted else {},
            "solution_encrypted": self.solution_encrypted,
        }

    def to_json(self, indent: int = 2) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)

    def save(self, path: Path) -> None:
        """Write campaign package to a JSON file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json())

    @classmethod
    def from_json(cls, json_str: str) -> Campaign:
        """Deserialize from JSON string."""
        data = json.loads(json_str)
        meta = CampaignMetadata(**data["metadata"])
        clues = [PlacedClue(**c) for c in data.get("clues", [])]
        objectives = [QuestObjective(**o) for o in data.get("objectives", [])]
        markers = [MapMarker(**m) for m in data.get("markers", [])]
        return cls(
            metadata=meta,
            clues=clues,
            objectives=objectives,
            markers=markers,
            characters=data.get("characters", {}),
            solution=data.get("solution", {}),
            solution_encrypted=data.get("solution_encrypted", False),
        )
