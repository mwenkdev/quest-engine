# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Tests for core data models."""

import json
import pytest

from engine.models.world import World, Location, Container, ItemSlot, ContainerType
from engine.models.quest import (
    QuestGraph,
    ClueNode,
    LocationNode,
    GateNode,
    EndingNode,
    Dependency,
)
from engine.models.story import (
    StoryModule,
    StoryBeat,
    ClueSpec,
    Character,
    ClueCategory,
    CharacterRole,
)
from engine.models.campaign import Campaign, CampaignMetadata, PlacedClue


# --- World tests ---


def _make_world() -> World:
    """Build a small test world: three locations with containers."""
    return World(
        world_id="test-world",
        name="Test Town",
        locations=[
            Location(
                location_id="house",
                name="Abandoned House",
                x=10500,
                y=9300,
                tags=["residential", "abandoned"],
                containers=[
                    Container(
                        container_id="desk",
                        label="Old desk",
                        container_type=ContainerType.DESK,
                        slots=[ItemSlot(slot_id="note", label="crumpled note")],
                        tags=["furniture"],
                    ),
                ],
                connected_to=["road"],
            ),
            Location(
                location_id="road",
                name="Country Road",
                tags=["outdoor"],
                containers=[
                    Container(
                        container_id="mailbox",
                        label="Rusted mailbox",
                        container_type=ContainerType.MAILBOX,
                    ),
                ],
                connected_to=["house", "church"],
            ),
            Location(
                location_id="church",
                name="Old Church",
                tags=["public", "religious"],
                containers=[
                    Container(
                        container_id="cabinet",
                        label="Vestry cabinet",
                        container_type=ContainerType.CABINET,
                    ),
                ],
                connected_to=["road"],
            ),
        ],
    )


def test_world_lookup():
    w = _make_world()
    assert w.get_location("house") is not None
    assert w.get_location("nonexistent") is None


def test_world_tags():
    w = _make_world()
    abandoned = w.locations_with_tag("abandoned")
    assert len(abandoned) == 1
    assert abandoned[0].location_id == "house"


def test_world_validates_clean():
    w = _make_world()
    assert w.validate() == []


def test_world_validates_bad_reference():
    w = _make_world()
    w.locations[0].connected_to.append("nowhere")
    errors = w.validate()
    assert any("non-existent" in e for e in errors)


def test_world_validates_duplicate_ids():
    w = _make_world()
    w.locations.append(Location(location_id="house", name="Duplicate"))
    errors = w.validate()
    assert any("Duplicate location" in e for e in errors)


def test_container_lookup():
    w = _make_world()
    loc = w.get_location("house")
    assert loc.get_container("desk") is not None
    assert loc.get_container("nope") is None


# --- QuestGraph tests ---


def _make_graph() -> QuestGraph:
    """Build a minimal valid quest graph."""
    return QuestGraph(
        quest_id="test-quest",
        seed=42,
        title="Test Mystery",
        nodes=[
            LocationNode(
                node_id="start",
                label="Starting location",
                location_id="house",
                is_start=True,
            ),
            ClueNode(
                node_id="clue1",
                label="First clue",
                location_id="house",
                container_id="desk",
                clue_type="diary_entry",
                points_to="road",
                dependencies=[Dependency(node_id="start")],
            ),
            ClueNode(
                node_id="clue2",
                label="Second clue",
                location_id="road",
                container_id="mailbox",
                clue_type="letter",
                points_to="church",
                dependencies=[Dependency(node_id="start")],
            ),
            GateNode(
                node_id="gate1",
                label="Need both clues",
                required_count=2,
                dependencies=[
                    Dependency(node_id="clue1"),
                    Dependency(node_id="clue2"),
                ],
            ),
            LocationNode(
                node_id="dest",
                label="Final destination",
                location_id="church",
                is_destination=True,
                dependencies=[Dependency(node_id="gate1")],
            ),
            EndingNode(
                node_id="ending",
                label="Resolution",
                ending_type="resolution",
                summary="The mystery is solved.",
                dependencies=[Dependency(node_id="dest")],
            ),
        ],
    )


def test_graph_validates_clean():
    g = _make_graph()
    assert g.validate() == []


def test_graph_node_lookup():
    g = _make_graph()
    assert g.get_node("clue1") is not None
    assert g.get_node("nope") is None


def test_graph_clue_nodes():
    g = _make_graph()
    clues = g.clue_nodes
    assert len(clues) == 2


def test_graph_start_and_ending():
    g = _make_graph()
    assert g.start_node is not None
    assert g.start_node.node_id == "start"
    assert len(g.ending_nodes) == 1


def test_graph_validates_cycle():
    g = _make_graph()
    # Add a cycle: start depends on ending
    g.get_node("start").dependencies.append(Dependency(node_id="ending"))
    errors = g.validate()
    assert any("cycle" in e.lower() for e in errors)


def test_graph_validates_missing_dep():
    g = _make_graph()
    g.get_node("clue1").dependencies.append(Dependency(node_id="ghost"))
    errors = g.validate()
    assert any("non-existent" in e for e in errors)


def test_graph_validates_no_start():
    g = _make_graph()
    g.start_node.is_start = False
    errors = g.validate()
    assert any("No start" in e for e in errors)


def test_graph_validates_no_ending():
    g = _make_graph()
    g.nodes = [n for n in g.nodes if not isinstance(n, EndingNode)]
    errors = g.validate()
    assert any("No ending" in e for e in errors)


# --- StoryModule tests ---


def _make_module() -> StoryModule:
    return StoryModule(
        module_id="missing-family",
        name="Missing Family Member",
        description="Search for a missing family member across Kentucky.",
        characters=[
            Character(
                character_id="missing",
                role=CharacterRole.MISSING_PERSON,
                name="",
            ),
            Character(
                character_id="narrator",
                role=CharacterRole.NARRATOR,
                name="",
            ),
        ],
        clue_specs=[
            ClueSpec(
                clue_type="diary_entry",
                category=ClueCategory.DIARY,
                description="A page from the missing person's diary",
                can_reference_character=True,
            ),
            ClueSpec(
                clue_type="letter",
                category=ClueCategory.LETTER,
                description="A letter between characters",
                can_point_to_location=True,
            ),
            ClueSpec(
                clue_type="photograph",
                category=ClueCategory.PHOTOGRAPH,
                description="A photograph showing a location",
                can_point_to_location=True,
                required=False,
            ),
        ],
        beats=[
            StoryBeat(
                beat_id="intro",
                label="Introduction",
                description="Player discovers the premise",
                order=0,
                clue_types=["diary_entry"],
                min_clues_to_progress=1,
            ),
            StoryBeat(
                beat_id="investigation",
                label="Investigation",
                description="Follow the trail",
                order=1,
                clue_types=["letter", "photograph"],
                min_clues_to_progress=1,
            ),
        ],
    )


def test_module_validates_clean():
    m = _make_module()
    assert m.validate() == []


def test_module_sorted_beats():
    m = _make_module()
    beats = m.sorted_beats
    assert beats[0].beat_id == "intro"
    assert beats[1].beat_id == "investigation"


def test_module_validates_bad_clue_ref():
    m = _make_module()
    m.beats[0].clue_types.append("nonexistent")
    errors = m.validate()
    assert any("unknown clue type" in e for e in errors)


def test_module_validates_unreferenced_required():
    m = _make_module()
    m.clue_specs.append(
        ClueSpec(
            clue_type="orphan",
            category=ClueCategory.CUSTOM,
            description="Not in any beat",
            required=True,
        )
    )
    errors = m.validate()
    assert any("not referenced in any beat" in e for e in errors)


# --- Campaign tests ---


def test_campaign_roundtrip():
    """Campaign serializes to JSON and back."""
    campaign = Campaign(
        metadata=CampaignMetadata(
            campaign_id="test-campaign",
            seed=42,
            story_module_id="missing-family",
            story_module_version="1.0.0",
            world_id="test-world",
            title="The Missing Daughter",
        ),
        clues=[
            PlacedClue(
                clue_id="c1",
                node_id="clue1",
                location_id="house",
                container_id="desk",
                item_type="Base.Notebook",
                title="Torn Diary Page",
                content="Day 47. I can hear them outside...",
                clue_type="diary_entry",
                points_to_location="road",
                x=10500,
                y=9300,
            ),
        ],
    )

    json_str = campaign.to_json()
    restored = Campaign.from_json(json_str)

    assert restored.metadata.seed == 42
    assert restored.metadata.campaign_id == "test-campaign"
    assert len(restored.clues) == 1
    assert restored.clues[0].title == "Torn Diary Page"
    assert restored.clues[0].x == 10500


def test_campaign_to_dict_structure():
    campaign = Campaign(
        metadata=CampaignMetadata(
            campaign_id="c1",
            seed=1,
            story_module_id="sm",
            story_module_version="1.0",
            world_id="w1",
        ),
    )
    d = campaign.to_dict()
    assert "metadata" in d
    assert "clues" in d
    assert "objectives" in d
    assert "markers" in d
    assert d["metadata"]["seed"] == 1
