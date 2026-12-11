# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Core data models for the quest engine."""

from engine.models.world import World, Location, Container, ItemSlot
from engine.models.quest import (
    QuestGraph,
    QuestNode,
    ClueNode,
    LocationNode,
    GateNode,
    EndingNode,
    Dependency,
)
from engine.models.campaign import Campaign, PlacedClue, CampaignMetadata
from engine.models.story import StoryModule, StoryBeat, ClueSpec, Character

__all__ = [
    "World",
    "Location",
    "Container",
    "ItemSlot",
    "QuestGraph",
    "QuestNode",
    "ClueNode",
    "LocationNode",
    "GateNode",
    "EndingNode",
    "Dependency",
    "Campaign",
    "PlacedClue",
    "CampaignMetadata",
    "StoryModule",
    "StoryBeat",
    "ClueSpec",
    "Character",
]
