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
