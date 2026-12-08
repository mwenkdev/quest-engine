# Procedural Quest Engine — Engineering Specification

**Version:** 1.0-draft
**Date:** 2026-12-07
**Purpose:** Complete implementation guide for the Procedural Quest Engine and Project Zomboid Build 42 integration. This document is intended to be consumed by an AI coding agent (Claude Code) with no prior context.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Project Structure](#2-project-structure)
3. [Layer 1: Data Models (Canonical)](#3-layer-1-data-models-canonical)
4. [Layer 2: Quest Graph Generator](#4-layer-2-quest-graph-generator)
5. [Layer 3: Story Module System](#5-layer-3-story-module-system)
6. [Layer 4: AI Text Pipeline](#6-layer-4-ai-text-pipeline)
7. [Layer 5: Campaign Exporter](#7-layer-5-campaign-exporter)
8. [Layer 6: Project Zomboid Lua Adapter](#8-layer-6-project-zomboid-lua-adapter)
9. [Campaign JSON Schema](#9-campaign-json-schema)
10. [Spoiler Protection](#10-spoiler-protection)
11. [CLI Interface](#11-cli-interface)
12. [Testing Strategy](#12-testing-strategy)
13. [Known Issues and Open Questions](#13-known-issues-and-open-questions)
14. [Implementation Order](#14-implementation-order)

---

## 1. System Overview

### 1.1 Goal

Build a reusable, seeded procedural narrative engine that generates playable mysteries, with a Project Zomboid Build 42 mod as its first game adapter. The player generates a new adventure without knowing its solution, then discovers the story organically through exploration.

### 1.2 Architecture

```
World definition + StoryModule + random seed
                    │
                    ▼
      ┌──────────────────────────┐
      │  Quest Graph Generator   │  (Python, deterministic)
      │  - Select locations      │
      │  - Place clues per beats │
      │  - Build DAG             │
      │  - Validate solvability  │
      └──────────┬───────────────┘
                 │
                 ▼
      ┌──────────────────────────┐
      │  AI Text Pipeline        │  (Python, offline batch)
      │  - Render clue content   │
      │  - Validate facts        │
      │  - Cache results         │
      └──────────┬───────────────┘
                 │
                 ▼
      ┌──────────────────────────┐
      │  Campaign Exporter       │  (Python → JSON)
      │  - Assemble package      │
      │  - Encrypt solution data │
      │  - Write campaign.json   │
      └──────────┬───────────────┘
                 │
                 ▼
      ┌──────────────────────────┐
      │  PZ Lua Adapter          │  (Lua, in-game)
      │  - Load campaign JSON    │
      │  - Place items at coords │
      │  - Track discovery       │
      │  - Persist via ModData   │
      │  - Show objectives/map   │
      └──────────────────────────┘
```

### 1.3 Key Design Principles

- **Determinism**: Same seed + world + story module + engine version = same quest graph. LLM-generated text is cached, not regenerated.
- **Separation of concerns**: The quest engine knows nothing about PZ. The PZ adapter knows nothing about quest generation. The campaign JSON is the contract between them.
- **LLM as renderer, not authority**: The LLM writes prose to express facts the engine has already decided. It never decides quest structure, clue placement, or solution.
- **Spoiler protection**: The player is also the developer. Solution data is separated and optionally encrypted.

---

## 2. Project Structure

```
quest-engine/
├── pyproject.toml
├── ENGINEERING_SPEC.md          # this file
├── engine/
│   ├── __init__.py              # __version__ = "0.1.0"
│   ├── models/
│   │   ├── __init__.py          # re-exports all model classes
│   │   ├── world.py             # ✅ DONE — World, Location, Container, ItemSlot
│   │   ├── quest.py             # ✅ DONE — QuestGraph, QuestNode, ClueNode, etc.
│   │   ├── story.py             # ✅ DONE — StoryModule, StoryBeat, ClueSpec, Character
│   │   └── campaign.py          # ✅ DONE — Campaign, PlacedClue, CampaignMetadata
│   ├── generators/
│   │   ├── __init__.py          # exists (empty)
│   │   └── quest_generator.py   # TO BUILD — seeded graph generation
│   ├── story_modules/
│   │   ├── __init__.py          # exists (empty)
│   │   ├── base.py              # TO BUILD — abstract base for story modules
│   │   └── missing_family.py    # TO BUILD — "Missing Family Member" module
│   ├── ai_text/
│   │   ├── __init__.py          # exists (empty)
│   │   ├── renderer.py          # TO BUILD — LLM clue text generation
│   │   ├── validator.py         # TO BUILD — fact validation
│   │   └── cache.py             # TO BUILD — text caching
│   ├── exporters/
│   │   ├── __init__.py          # exists (empty)
│   │   └── campaign_exporter.py # TO BUILD — assemble + export campaign JSON
│   ├── crypto/
│   │   ├── __init__.py          # TO BUILD
│   │   └── spoiler.py           # TO BUILD — solution encryption
│   └── tests/
│       ├── __init__.py          # exists (empty)
│       ├── test_models.py       # ✅ DONE — 20 tests, all passing
│       ├── test_generator.py    # TO BUILD
│       ├── test_story_modules.py# TO BUILD
│       ├── test_ai_text.py      # TO BUILD
│       └── test_exporter.py     # TO BUILD
├── worlds/
│   └── kentucky_starter.py      # TO BUILD — 3-location starter world definition
├── campaigns/                   # output directory for generated campaign JSON
├── cli.py                       # TO BUILD — command-line interface
└── pz-mod/
    ├── mod.info                 # ✅ DONE — id=ProceduralQuests, pzversion=42.0
    └── media/
        └── lua/
            ├── shared/
            │   └── PQ_Constants.lua     # ✅ DONE
            ├── server/
            │   ├── PQ_CampaignLoader.lua    # TO BUILD
            │   ├── PQ_ItemPlacer.lua        # TO BUILD
            │   ├── PQ_StateManager.lua      # TO BUILD
            │   └── PQ_ServerCommands.lua    # TO BUILD
            └── client/
                ├── PQ_Discovery.lua         # TO BUILD
                ├── PQ_QuestLog.lua          # TO BUILD
                ├── PQ_MapMarkers.lua        # TO BUILD
                └── PQ_ClientCommands.lua    # TO BUILD
```

---

## 3. Layer 1: Data Models (Canonical)

The data models in `engine/models/` are **already implemented and tested**. They are the canonical data structures. This section documents their contracts for reference by the generator and adapter.

### 3.1 World Model (`engine/models/world.py`)

**Purpose**: Game-independent geography that story modules place clues into.

#### `ContainerType(str, Enum)`
Values: `SHELF`, `DESK`, `CABINET`, `DRAWER`, `MAILBOX`, `TRASH`, `CORPSE`, `VEHICLE`, `FLOOR`, `SAFE`, `CUSTOM`

#### `ItemSlot`
| Field | Type | Default | Description |
|---|---|---|---|
| `slot_id` | `str` | required | Unique within container |
| `label` | `str` | required | Human-readable, e.g. "crumpled note" |
| `item_type` | `str` | `"Base.Notebook"` | PZ item type string for the adapter |
| `max_pages` | `int` | `1` | For readable items, max page count |

#### `Container`
| Field | Type | Default | Description |
|---|---|---|---|
| `container_id` | `str` | required | Unique within location |
| `label` | `str` | required | e.g. "kitchen counter" |
| `container_type` | `ContainerType` | `CUSTOM` | Categorization for filtering |
| `slots` | `list[ItemSlot]` | `[]` | Available item slots |
| `tags` | `list[str]` | `[]` | For story module filtering, e.g. `["personal", "hidden"]` |

#### `Location`
| Field | Type | Default | Description |
|---|---|---|---|
| `location_id` | `str` | required | Globally unique |
| `name` | `str` | required | Human-readable |
| `description` | `str` | `""` | Narrative description |
| `x` | `Optional[int]` | `None` | PZ absolute X coordinate |
| `y` | `Optional[int]` | `None` | PZ absolute Y coordinate |
| `level` | `int` | `0` | Z-level (0 = ground floor) |
| `containers` | `list[Container]` | `[]` | Searchable containers at this location |
| `tags` | `list[str]` | `[]` | e.g. `["residential", "abandoned"]` |
| `connected_to` | `list[str]` | `[]` | Adjacent location IDs |

**Methods**: `get_container(container_id) → Optional[Container]`

#### `World`
| Field | Type | Default | Description |
|---|---|---|---|
| `world_id` | `str` | required | |
| `name` | `str` | required | |
| `description` | `str` | `""` | |
| `locations` | `list[Location]` | `[]` | |
| `metadata` | `dict` | `{}` | Arbitrary key-value pairs |

**Methods**:
- `get_location(location_id) → Optional[Location]`
- `locations_with_tag(tag) → list[Location]`
- `validate() → list[str]` — checks duplicate location IDs, bad `connected_to` refs, duplicate container IDs within locations

#### PZ Coordinate System
PZ Build 42 uses absolute X, Y coordinates. Each map cell is 300×300 tiles. To convert cell-relative coords: `absolute = cell_index * 300 + relative_offset`. Level 0 is ground floor, positive levels go up.

### 3.2 Quest Graph Model (`engine/models/quest.py`)

**Purpose**: DAG representing the logical structure of a mystery.

#### `NodeType(str, Enum)`
Values: `CLUE`, `LOCATION`, `GATE`, `ENDING`

#### `Dependency`
| Field | Type | Default | Description |
|---|---|---|---|
| `node_id` | `str` | required | ID of the node this depends on |
| `required` | `bool` | `True` | Hard dependency (blocks progress) vs soft (enriches story) |

#### `QuestNode` (base)
| Field | Type | Default | Description |
|---|---|---|---|
| `node_id` | `str` | required | Globally unique within graph |
| `node_type` | `NodeType` | required | |
| `label` | `str` | required | Human-readable summary |
| `dependencies` | `list[Dependency]` | `[]` | Incoming edges |
| `metadata` | `dict` | `{}` | |

**Properties**: `required_dependencies`, `optional_dependencies`

#### `ClueNode(QuestNode)`
Additional fields:
| Field | Type | Default | Description |
|---|---|---|---|
| `location_id` | `str` | `""` | Where this clue is placed |
| `container_id` | `str` | `""` | Which container holds it |
| `clue_type` | `str` | `""` | From StoryModule, e.g. "diary_entry" |
| `points_to` | `Optional[str]` | `None` | Location ID this clue reveals |
| `spoiler_level` | `int` | `0` | 0=safe, 1=hints, 2=reveals solution |
| `title` | `str` | `""` | Populated by AI text pipeline |
| `content` | `str` | `""` | Readable text, populated by AI |

#### `LocationNode(QuestNode)`
Additional: `location_id: str`, `is_start: bool`, `is_destination: bool`

#### `GateNode(QuestNode)`
Additional: `required_count: int` (threshold), `gate_description: str`

#### `EndingNode(QuestNode)`
Additional: `ending_type: str` ("resolution"/"failure"/"partial"), `summary: str`

#### `QuestGraph`
| Field | Type | Default | Description |
|---|---|---|---|
| `quest_id` | `str` | required | |
| `seed` | `int` | required | The seed used for generation |
| `title` | `str` | `""` | |
| `description` | `str` | `""` | |
| `nodes` | `list[QuestNode]` | `[]` | |
| `story_module_id` | `str` | `""` | |
| `metadata` | `dict` | `{}` | |

**Methods**:
- `get_node(node_id) → Optional[QuestNode]`
- `get_nodes_by_type(node_type) → list[QuestNode]`
- `validate() → list[str]` — checks: duplicate IDs, dangling deps, cycles (topological sort), exactly one start, at least one ending, reachability from roots

**Properties**: `clue_nodes`, `start_node`, `ending_nodes`

### 3.3 Story Module Model (`engine/models/story.py`)

**Purpose**: Pluggable narrative template abstraction.

#### `ClueCategory(str, Enum)`
Values: `DIARY`, `LETTER`, `NOTE`, `PHOTOGRAPH`, `MAP`, `OFFICIAL_DOCUMENT`, `PERSONAL_ITEM`, `WITNESS_ACCOUNT`, `EVIDENCE`, `CUSTOM`

#### `CharacterRole(str, Enum)`
Values: `MISSING_PERSON`, `VICTIM`, `SUSPECT`, `WITNESS`, `ALLY`, `ANTAGONIST`, `BYSTANDER`, `NARRATOR`

#### `Character`
| Field | Type | Default | Description |
|---|---|---|---|
| `character_id` | `str` | required | |
| `role` | `CharacterRole` | required | |
| `name` | `str` | `""` | Populated by AI text pipeline |
| `description` | `str` | `""` | |
| `relationships` | `dict[str, str]` | `{}` | char_id → relationship label |
| `metadata` | `dict` | `{}` | |

#### `ClueSpec`
| Field | Type | Default | Description |
|---|---|---|---|
| `clue_type` | `str` | required | Unique within story module |
| `category` | `ClueCategory` | required | |
| `description` | `str` | required | Narrative role |
| `required` | `bool` | `True` | Must appear in every generated quest |
| `min_count` | `int` | `1` | |
| `max_count` | `int` | `1` | |
| `required_location_tags` | `list[str]` | `[]` | Location must have these tags |
| `forbidden_location_tags` | `list[str]` | `[]` | Location must NOT have these tags |
| `required_container_tags` | `list[str]` | `[]` | Container must have these tags |
| `can_point_to_location` | `bool` | `False` | Can reveal another location |
| `can_reference_character` | `bool` | `False` | References a character |
| `prompt_template` | `str` | `""` | Template for AI text generation |
| `spoiler_level` | `int` | `0` | |

#### `StoryBeat`
| Field | Type | Default | Description |
|---|---|---|---|
| `beat_id` | `str` | required | |
| `label` | `str` | required | |
| `description` | `str` | required | |
| `order` | `int` | required | Sequence in the story (must be sequential) |
| `clue_types` | `list[str]` | `[]` | Which ClueSpec types belong to this beat |
| `min_clues_to_progress` | `int` | `1` | Gate threshold to next beat |
| `metadata` | `dict` | `{}` | |

#### `StoryModule`
| Field | Type | Default | Description |
|---|---|---|---|
| `module_id` | `str` | required | |
| `name` | `str` | required | |
| `description` | `str` | required | |
| `version` | `str` | `"1.0.0"` | |
| `characters` | `list[Character]` | `[]` | Character templates |
| `clue_specs` | `list[ClueSpec]` | `[]` | Available clue types |
| `beats` | `list[StoryBeat]` | `[]` | Story progression phases |
| `min_locations` | `int` | `3` | Minimum locations required in world |
| `required_location_tags` | `list[str]` | `[]` | World must have these tags |
| `premise_template` | `str` | `""` | AI template for opening |
| `resolution_template` | `str` | `""` | AI template for ending |
| `metadata` | `dict` | `{}` | |

**Methods**:
- `get_clue_spec(clue_type)`, `get_beat(beat_id)`, `sorted_beats`
- `validate() → list[str]` — checks: duplicate clue types, bad beat refs, sequential ordering, unreferenced required specs

### 3.4 Campaign Model (`engine/models/campaign.py`)

**Purpose**: Serializable package consumed by the PZ Lua adapter.

#### `PlacedClue`
| Field | Type | Default | Description |
|---|---|---|---|
| `clue_id` | `str` | required | |
| `node_id` | `str` | required | Back-reference to QuestGraph |
| `location_id` | `str` | required | |
| `container_id` | `str` | required | |
| `item_type` | `str` | required | PZ item type, e.g. "Base.Notebook" |
| `title` | `str` | required | |
| `content` | `str` | required | Readable text, may contain `<PAGE>` delimiters |
| `clue_type` | `str` | required | From story module |
| `points_to_location` | `Optional[str]` | `None` | |
| `unlocks_nodes` | `list[str]` | `[]` | Node IDs this clue's discovery unlocks |
| `spoiler_level` | `int` | `0` | |
| `x` | `Optional[int]` | `None` | PZ absolute X |
| `y` | `Optional[int]` | `None` | PZ absolute Y |
| `level` | `int` | `0` | PZ z-level |
| `metadata` | `dict` | `{}` | |

#### `QuestObjective`
| Field | Type | Default | Description |
|---|---|---|---|
| `objective_id` | `str` | required | |
| `text` | `str` | required | Player-visible objective text |
| `node_id` | `str` | required | Shows when this node is reached |
| `completed_by_node` | `str` | `""` | Marks complete when found |
| `sort_order` | `int` | `0` | |
| `is_optional` | `bool` | `False` | |

#### `MapMarker`
| Field | Type | Default | Description |
|---|---|---|---|
| `marker_id` | `str` | required | |
| `label` | `str` | required | |
| `x` | `int` | required | |
| `y` | `int` | required | |
| `icon` | `str` | `"default"` | PZ map marker symbol |
| `visible_after_node` | `str` | `""` | Show after this node is found |

#### `Campaign`
| Field | Type | Description |
|---|---|---|
| `metadata` | `CampaignMetadata` | Campaign identification |
| `clues` | `list[PlacedClue]` | All placed clues |
| `objectives` | `list[QuestObjective]` | Quest log entries |
| `markers` | `list[MapMarker]` | Map markers |
| `solution` | `dict` | Solution data (may be encrypted externally) |
| `solution_encrypted` | `bool` | Whether solution was encrypted |
| `characters` | `dict` | Character display info for quest log |

**Methods**: `to_dict()`, `to_json()`, `save(path)`, `from_json(cls, json_str)`

**Known bug**: `CampaignMetadata.__post_init__` uses deprecated `datetime.utcnow()`. Fix: change to `datetime.now(timezone.utc).isoformat()`.

---

## 4. Layer 2: Quest Graph Generator

### 4.1 Module: `engine/generators/quest_generator.py`

### 4.2 Class: `QuestGenerator`

```python
class QuestGenerator:
    def __init__(self, world: World, story_module: StoryModule, seed: int):
        """
        Args:
            world: The world definition with locations and containers.
            story_module: The narrative template defining clue types and beats.
            seed: Integer seed for deterministic generation.
        """

    def generate(self) -> QuestGraph:
        """Generate a complete, validated quest graph.

        Returns a QuestGraph that passes validate() with no errors.
        Raises GenerationError if the world cannot satisfy the story
        module's requirements.
        """
```

### 4.3 Generation Algorithm

The generator MUST use `random.Random(seed)` — a local instance, never the global `random` module — for all random decisions. This guarantees reproducibility.

**Step 1: Validate preconditions**
1. Call `world.validate()` and `story_module.validate()` — abort on errors.
2. Check `len(world.locations) >= story_module.min_locations`.
3. Check all `story_module.required_location_tags` have at least one matching location in the world.
4. For each required `ClueSpec`, verify at least one location+container combination satisfies its tag constraints.

**Step 2: Select locations**
1. Assign the start location: pick from locations with no special constraints, or the first location. Create a `LocationNode(is_start=True)`.
2. Assign the destination: pick a location tagged for the story's climax (or the last location). Create a `LocationNode(is_destination=True)`.
3. Pool the remaining locations for clue placement.

**Step 3: Generate clues per beat**
Process beats in order (`story_module.sorted_beats`):

For each beat:
1. Collect the beat's `clue_types`.
2. For each clue type, look up its `ClueSpec`.
3. Determine count: for required specs, use `min_count`. For optional specs, use `rng.randint(0, max_count)`.
4. For each clue instance:
   a. **Select location**: from the available pool, filtered by the spec's `required_location_tags` and `forbidden_location_tags`. Use `rng.choice()`.
   b. **Select container**: within the chosen location, filtered by `required_container_tags`. Use `rng.choice()`.
   c. **Select slot**: pick an unused `ItemSlot` from the container. If no unused slots, skip this location and try another.
   d. **Create ClueNode**: set `location_id`, `container_id`, `clue_type`, `spoiler_level` from spec.
   e. **Set `points_to`**: if the spec's `can_point_to_location` is True, point to the next beat's primary location, or the destination for the final beat.
   f. **Set dependencies**: clues in beat N depend on the gate from beat N-1 (if N > 0).

**Step 4: Create gates**
For each beat (except the last), create a `GateNode`:
- `required_count` = `beat.min_clues_to_progress`
- Dependencies: all required `ClueNodes` from this beat.
- All nodes in the next beat depend on this gate.

**Step 5: Create ending**
Create an `EndingNode`:
- Depends on the last beat's gate (or the destination location node).
- `ending_type` = "resolution" by default.

**Step 6: Assign node IDs**
Use deterministic IDs: `f"{quest_id}_{node_type}_{index:03d}"`, e.g. `"quest_001_clue_001"`.

**Step 7: Validate**
Call `QuestGraph.validate()`. If errors, raise `GenerationError` with the error list.

### 4.4 Exceptions

```python
class GenerationError(Exception):
    """Raised when quest generation fails."""
    def __init__(self, message: str, errors: list[str] | None = None):
        self.errors = errors or []
        super().__init__(message)
```

### 4.5 Placement Tracking

The generator must track which slots have been used to prevent placing two clues in the same slot:

```python
# Internal state during generation
self._used_slots: set[tuple[str, str, str]] = set()
# Each entry is (location_id, container_id, slot_id)
```

---

## 5. Layer 3: Story Module System

### 5.1 Module: `engine/story_modules/base.py`

### 5.2 Abstract Base Class

```python
from abc import ABC, abstractmethod

class StoryModuleBase(ABC):
    """Abstract base for story module implementations.

    Subclasses define the narrative template: characters, clue specs,
    beats, and prompt templates. The base class provides the module
    definition (a StoryModule dataclass) and optional hooks.
    """

    @abstractmethod
    def get_module(self) -> StoryModule:
        """Return the StoryModule definition.

        This is the data that the QuestGenerator consumes.
        """

    def get_character_names(self, rng: random.Random) -> dict[str, str]:
        """Generate character names for this quest instance.

        Args:
            rng: Seeded RNG for deterministic name selection.

        Returns:
            Mapping of character_id → generated name.
            Default implementation returns empty dict (AI generates names).
        """
        return {}

    def get_world_requirements(self) -> dict:
        """Return additional world requirements beyond what's in the StoryModule.

        Default: empty. Override to add custom validation.
        """
        return {}
```

### 5.3 First Module: `engine/story_modules/missing_family.py`

#### Class: `MissingFamilyModule(StoryModuleBase)`

**Narrative**: The player searches for a missing family member across Kentucky. Notes, journals, and evidence found in houses, basements, and bunkers reveal what happened and where to search next. The trail leads into the sewers for a dangerous final expedition.

#### Characters

| character_id | Role | Description |
|---|---|---|
| `missing_person` | `MISSING_PERSON` | The family member who vanished |
| `narrator` | `NARRATOR` | The player character (implicit, provides framing) |
| `sister` | `WITNESS` | Sister of the missing person; left notes |
| `neighbor` | `WITNESS` | Neighbor who saw something |
| `stranger` | `BYSTANDER` | A survivor who crossed paths with the missing person |

#### Clue Specs

| clue_type | Category | Required | Beat | Description |
|---|---|---|---|---|
| `initial_note` | `NOTE` | Yes | intro | A note at home hinting something is wrong |
| `sister_letter` | `LETTER` | Yes | investigation | Letter from the sister mentioning a destination |
| `neighbor_account` | `WITNESS_ACCOUNT` | Yes | investigation | Neighbor's account of what they saw |
| `travel_diary` | `DIARY` | Yes | revelation | Diary pages from the missing person's journey |
| `official_doc` | `OFFICIAL_DOCUMENT` | No | revelation | Hospital record, police report, or similar |
| `final_map` | `MAP` | Yes | resolution | Map leading to the sewer entrance |
| `farewell_note` | `NOTE` | Yes | resolution | The missing person's final message |

#### Story Beats

| beat_id | Order | Label | Clue Types | Gate Threshold |
|---|---|---|---|---|
| `intro` | 0 | "Something's Wrong" | `initial_note` | 1 |
| `investigation` | 1 | "Searching for Answers" | `sister_letter`, `neighbor_account` | 2 |
| `revelation` | 2 | "The Trail" | `travel_diary`, `official_doc` | 1 |
| `resolution` | 3 | "Into the Dark" | `final_map`, `farewell_note` | 2 |

#### Location Tag Requirements

- World must have locations tagged `residential` (for intro clues).
- World must have at least one location tagged `institutional` (for official docs).
- World must have a location tagged `underground` or `sewer` (for the destination).

#### Prompt Templates

Each `ClueSpec.prompt_template` is a string with `{placeholders}` that the AI text pipeline fills. Example for `sister_letter`:

```
Write a handwritten letter from {sister_name} to {player_implicit_recipient}.
The letter must:
- Mention that {missing_person_name} was last seen heading toward {destination_name}
- Reference the date {departure_date} (use relative terms like "three days ago")
- Express worry but not certainty about danger
- Be 150-250 words
- Sound like a real person writing under stress
- NOT reveal what ultimately happened

Setting: post-apocalyptic Kentucky, zombie outbreak context.
Tone: worried, urgent, personal
```

---

## 6. Layer 4: AI Text Pipeline

### 6.1 Module: `engine/ai_text/renderer.py`

### 6.2 Class: `ClueRenderer`

```python
class ClueRenderer:
    def __init__(
        self,
        provider: str = "anthropic",   # "anthropic", "openai", "local"
        model: str = "claude-sonnet-4-20250514",
        cache_dir: Path | None = None,
    ):
        """Initialize the renderer.

        Args:
            provider: Which LLM provider to use.
            model: Model identifier string.
            cache_dir: Directory for caching rendered text. If None,
                       uses ./cache/ai_text/
        """

    def render_clue(
        self,
        clue_node: ClueNode,
        clue_spec: ClueSpec,
        context: RenderContext,
    ) -> RenderedClue:
        """Render a single clue's narrative text.

        Args:
            clue_node: The ClueNode to render text for.
            clue_spec: The ClueSpec with the prompt template.
            context: Rendering context with character names, locations, etc.

        Returns:
            RenderedClue with title and content text.
        """

    def render_campaign(
        self,
        graph: QuestGraph,
        story_module: StoryModule,
        world: World,
        characters: dict[str, Character],
    ) -> list[RenderedClue]:
        """Render all clues in a quest graph.

        Processes clues in dependency order so earlier clue content
        can inform later clues' context.
        """
```

### 6.3 Supporting Types

```python
@dataclass
class RenderContext:
    """Context provided to the LLM for rendering a clue."""
    character_names: dict[str, str]      # character_id → name
    location_names: dict[str, str]       # location_id → name
    story_module_name: str
    quest_title: str
    previously_rendered: list[str]       # summaries of earlier clues (for consistency)
    world_setting: str                   # e.g. "post-apocalyptic Kentucky"
    metadata: dict = field(default_factory=dict)

@dataclass
class RenderedClue:
    """Output of the AI text pipeline for one clue."""
    node_id: str
    title: str
    content: str           # may contain <PAGE> delimiters for multi-page items
    validation_passed: bool
    validation_errors: list[str] = field(default_factory=list)
```

### 6.4 Prompt Construction

The renderer builds the full prompt by:

1. Starting with a **system prompt** establishing the role:
   ```
   You are a narrative writer for a procedural mystery game set in
   post-apocalyptic Kentucky (zombie outbreak). You write in-world
   documents: letters, diary entries, notes, official records.
   Your writing must be immersive, emotionally authentic, and
   precisely convey the required facts without adding or contradicting
   any. Never break the fourth wall.
   ```

2. **Filling the template** from `ClueSpec.prompt_template` with values from `RenderContext`.

3. Appending **fact constraints**:
   ```
   REQUIRED FACTS (must appear in the text):
   - The missing person was heading toward {location}
   - The letter was written on {date}

   FORBIDDEN CONTENT (must NOT appear):
   - The final outcome / what happened to them
   - Exact coordinates or game-mechanical references
   - Any content from other clues the player hasn't found yet
   ```

4. Appending **format constraints**:
   ```
   FORMAT:
   - Title line first (the item's label in-game)
   - If multi-page, separate pages with <PAGE>
   - Maximum {max_pages} pages, {max_chars_per_page} characters per page
   - Plain text only, no markup
   ```

### 6.5 Module: `engine/ai_text/validator.py`

### 6.6 Class: `FactValidator`

```python
class FactValidator:
    def validate(
        self,
        rendered: RenderedClue,
        required_facts: list[str],
        forbidden_facts: list[str],
    ) -> ValidationResult:
        """Validate that rendered text contains required facts
        and excludes forbidden ones.

        Uses keyword/phrase matching, not LLM re-evaluation.
        Returns pass/fail with specific errors.
        """
```

#### Validation Rules

1. **Required fact presence**: Each required fact is a list of keywords/phrases. At least one variant from each fact must appear in the rendered text (case-insensitive substring matching).
2. **Forbidden content absence**: Each forbidden item is a list of keywords. None may appear.
3. **Length constraints**: Content must fit within `MAX_PAGES * MAX_CHARS_PER_PAGE` (20 × 16,384 = 327,680 chars total). Each page (split by `<PAGE>`) must be ≤ 16,384 chars.
4. **Page count**: Number of `<PAGE>` delimiters + 1 must be ≤ `MAX_PAGES` (20).

If validation fails, the renderer retries up to 3 times with the validation errors appended to the prompt.

### 6.7 Module: `engine/ai_text/cache.py`

### 6.8 Class: `TextCache`

```python
class TextCache:
    def __init__(self, cache_dir: Path):
        """Cache directory structure:
        cache_dir/
            {campaign_id}/
                {node_id}.json    # RenderedClue as JSON
                manifest.json     # cache metadata
        """

    def get(self, campaign_id: str, node_id: str) -> RenderedClue | None:
        """Retrieve cached rendered clue, or None if not cached."""

    def put(self, campaign_id: str, node_id: str, rendered: RenderedClue) -> None:
        """Store rendered clue in cache."""

    def has_complete_campaign(self, campaign_id: str, node_ids: list[str]) -> bool:
        """Check if all clues for a campaign are cached."""
```

**Cache key**: `{campaign_id}/{node_id}`. Since the campaign_id encodes the seed, story module, and world, the same inputs always hit the same cache.

**Cache invalidation**: If the engine version or story module version changes, the cache is invalid. The manifest stores these versions; the cache checks them on read.

---

## 7. Layer 5: Campaign Exporter

### 7.1 Module: `engine/exporters/campaign_exporter.py`

### 7.2 Class: `CampaignExporter`

```python
class CampaignExporter:
    def export(
        self,
        graph: QuestGraph,
        world: World,
        story_module: StoryModule,
        rendered_clues: list[RenderedClue],
        characters: dict[str, Character],
        encrypt_solution: bool = True,
    ) -> Campaign:
        """Assemble a Campaign from all generated components.

        Steps:
        1. Create PlacedClue for each ClueNode, merging:
           - Placement info from the ClueNode (location, container)
           - Coordinates from the World's Location
           - Content from the RenderedClue
           - Quest logic (points_to, unlocks_nodes) from the graph
        2. Generate QuestObjectives from story beats
        3. Generate MapMarkers from location nodes
        4. Build character display info
        5. Build solution data (the full graph revealing the answer)
        6. Optionally encrypt solution data
        7. Return assembled Campaign
        """
```

### 7.3 Objective Generation

For each `StoryBeat`, create a `QuestObjective`:
- `objective_id`: `f"obj_{beat.beat_id}"`
- `text`: derived from the beat's label and description, e.g. "Search the neighborhood for clues about what happened"
- `node_id`: the first node in this beat's dependency chain (shows the objective when that beat becomes active)
- `completed_by_node`: the gate node that closes this beat
- `sort_order`: `beat.order`
- `is_optional`: True if the beat contains only optional clue specs

### 7.4 Map Marker Generation

For each `LocationNode` in the graph:
- `marker_id`: `f"marker_{location_node.node_id}"`
- `label`: the location's name from the World
- `x`, `y`: from the location's coordinates
- `visible_after_node`: the gate node of the previous beat (location markers appear as the player progresses)

Exception: the start location's marker is always visible (empty `visible_after_node`).

### 7.5 Solution Data Structure

```python
solution = {
    "answer": {
        "missing_person_name": "...",
        "final_location": "...",
        "what_happened": "...",
    },
    "full_graph": graph_as_dict,     # complete quest graph
    "clue_order": ["node_1", ...],   # optimal discovery order
    "all_locations": {...},          # all locations with their clues
}
```

---

## 8. Layer 6: Project Zomboid Lua Adapter

### 8.1 PZ Build 42 Modding Reference

#### Mod Structure
```
pz-mod/
├── mod.info                         # id=ProceduralQuests, pzversion=42.0
└── media/
    └── lua/
        ├── shared/                  # loaded by both client and server
        │   └── PQ_Constants.lua     # ✅ DONE
        ├── server/                  # server-side only
        │   ├── PQ_CampaignLoader.lua
        │   ├── PQ_ItemPlacer.lua
        │   ├── PQ_StateManager.lua
        │   └── PQ_ServerCommands.lua
        └── client/                  # client-side only
            ├── PQ_Discovery.lua
            ├── PQ_QuestLog.lua
            ├── PQ_MapMarkers.lua
            └── PQ_ClientCommands.lua
```

#### Key PZ APIs

**Global Lua functions** (available in mod code):
- `getSquare(x, y, z) → IsoGridSquare` — look up a tile by absolute coordinates
- `getCell() → IsoCell` — the currently loaded cell
- `getWorld() → IsoWorld` — world-level access
- `getPlayer() → IsoPlayer` — the local player
- `instanceItem(module, type) → InventoryItem` — create an item instance

**Item spawning** (`ItemSpawner` static methods):
```lua
-- Spawn into a container's inventory
ItemSpawner.spawnItem(itemType, container)              -- e.g. "Base.Notebook"
ItemSpawner.spawnItem(itemType, container, fill)         -- fill=false for empty items

-- Spawn onto a tile
ItemSpawner.spawnItem(itemType, square, x, y, z)         -- world placement
ItemSpawner.spawnItem(itemType, square, x, y, z, fill)
```

**ModData** (persistent key-value storage on IsoObject):
```lua
local obj = ...  -- any IsoObject (tile, item, player, etc.)
obj:hasModData()         --> boolean
obj:getModData()         --> KahluaTable (creates if absent)
obj:setModData(table)
obj:transmitModData()    -- sync to other clients in MP
```

**Events system**:
```lua
Events.OnGameStart.Add(function() ... end)
Events.EveryOneMinute.Add(function() ... end)
Events.OnServerCommand.Add(function(module, command, args) ... end)
Events.OnClientCommand.Add(function(module, command, player, args) ... end)
```

**Client → Server communication**:
```lua
-- Client side:
sendClientCommand("ProceduralQuests", "clueFound", { clueId = "..." })

-- Server side (in Events.OnClientCommand handler):
-- receives module, command, player, args
```

**Readable items (notes/books)**:
PZ Build 42 uses a "written content" UI for readable items. Notes use the `<PAGE>` delimiter between pages, with up to 20 pages and 16,384 characters per page. The exact API for setting written content on a Literature item needs verification via PZ source or testing. The [Welcome Note](https://steamcommunity.com/sharedfiles/filedetails/?id=3384268542) mod's approach is the reference implementation: it creates a Notebook item and sets its text with `<PAGE>` delimiters.

**IsoGridSquare** fields: `x` (int), `y` (int), `z` (int) — absolute coordinates.

**InventoryItem** key methods:
```lua
item:getName()
item:setName(name)
item:setCustomName(true)      -- flags as custom-named (does NOT set the name string)
item:getContainer()
item:setContainer(container)
item:hasModData()
item:getModData()
```

### 8.2 `PQ_Constants.lua` (✅ DONE)

Already implemented. Constants shared between client and server:
- `PQ.MOD_ID = "ProceduralQuests"`
- `PQ.MODDATA_KEY = "PQ_QuestState"` — key for quest progression data
- `PQ.MODDATA_PLACED = "PQ_PlacedItems"` — key for tracking placed items
- Quest states: `STATE_NOT_STARTED (0)`, `STATE_ACTIVE (1)`, `STATE_COMPLETED (2)`, `STATE_FAILED (3)`
- Item limits: `MAX_PAGES = 20`, `MAX_CHARS_PER_PAGE = 16384`
- `PAGE_DELIMITER = "PAGE"` — matches PZ's native `<PAGE>` break
- `UNIQUE_KEY_PREFIX = "PQ_Clue_"` — prefix for clue item unique keys

### 8.3 `PQ_CampaignLoader.lua` (Server)

**Purpose**: Load campaign JSON at game start, parse it into Lua tables.

```lua
-- Pseudocode / structure

PQ.CampaignLoader = {}

function PQ.CampaignLoader.loadCampaign(filepath)
    -- filepath: path to campaign.json inside the mod's data directory
    -- Parse JSON using PZ's built-in JSON parser or a bundled one
    -- Store parsed data in PQ.ActiveCampaign (global table)
    -- Return true/false for success/failure
end

function PQ.CampaignLoader.getCampaignPath()
    -- Look for campaign files in:
    -- 1. Sandbox variable (server settings)
    -- 2. Default: media/data/campaigns/active_campaign.json
    -- Return the resolved path
end
```

**Campaign file location**: The campaign JSON is placed in `media/data/campaigns/` within the mod directory. The mod reads it via PZ's file access API. For multiplayer, the server loads the campaign and distributes relevant data to clients.

**JSON parsing**: PZ's Lua environment does not include a JSON parser by default. Bundle a minimal `json.lua` library (e.g. rxi/json.lua, public domain) in `media/lua/shared/lib/json.lua`.

### 8.4 `PQ_ItemPlacer.lua` (Server)

**Purpose**: Place clue items in the game world at the coordinates and containers specified by the campaign.

```lua
PQ.ItemPlacer = {}

function PQ.ItemPlacer.placeAllClues(campaign)
    -- For each clue in campaign.clues:
    --   1. Get the IsoGridSquare at (clue.x, clue.y, clue.level)
    --   2. Find or create the target container on that square
    --   3. Spawn the item (clue.item_type) into that container
    --   4. Set the item's name to clue.title
    --   5. Set the item's custom name flag
    --   6. Set the item's readable text content (with <PAGE> delimiters)
    --   7. Tag the item with ModData so we can identify it later:
    --      item:getModData()["PQ_ClueId"] = clue.clue_id
    --      item:getModData()["PQ_NodeId"] = clue.node_id
    --   8. Record placement in world ModData for state tracking
end

function PQ.ItemPlacer.placeClue(clue)
    local sq = getSquare(clue.x, clue.y, clue.level)
    if not sq then
        print("[PQ] ERROR: Square not loaded at " ..
              clue.x .. "," .. clue.y .. "," .. clue.level)
        return false
    end

    -- Find the container on this square
    -- PZ containers are inventory objects attached to IsoObjects on the square
    -- For furniture: iterate sq:getObjects(), find one whose container matches
    -- For floor placement: use sq directly
    local container = PQ.ItemPlacer.findContainer(sq, clue.container_id)
    if not container then
        -- Fallback: place on the floor (the square's own inventory)
        container = sq:getFloor():getContainer()
    end

    -- Spawn the item
    local item = ItemSpawner.spawnItem(clue.item_type, container, false)
    if not item then
        print("[PQ] ERROR: Failed to spawn " .. clue.item_type)
        return false
    end

    -- Set readable content
    item:setName(clue.title)
    item:setCustomName(true)
    -- NOTE: The exact method for setting page text on Literature items
    -- needs verification. Approaches to try:
    -- 1. item:setPages(text_with_PAGE_delimiters)
    -- 2. Direct ModData approach used by Welcome Note mod
    -- 3. Literature subclass methods (not documented in JavaDocs)

    -- Tag with ModData for tracking
    local modData = item:getModData()
    modData[PQ.UNIQUE_KEY_PREFIX .. "id"] = clue.clue_id
    modData[PQ.UNIQUE_KEY_PREFIX .. "node"] = clue.node_id
    modData[PQ.UNIQUE_KEY_PREFIX .. "spoiler"] = tostring(clue.spoiler_level)

    return true
end

function PQ.ItemPlacer.findContainer(square, containerId)
    -- Iterate objects on the square
    -- Match by container label or type
    -- This is game-specific mapping logic
    -- For v1: use the floor container as fallback
end
```

**Critical unknown**: The exact API for setting multi-page readable text on PZ items. The `Literature` subclass likely has methods not documented in the JavaDocs. The Welcome Note mod's approach is the reference. **The implementor must examine PZ's decompiled source or test empirically to find the correct method.** Likely candidates:
1. A method on `Literature` or a subclass that accepts text with `<PAGE>` delimiters
2. Using `item:getModData()` to store text that the PZ reading UI renders
3. Direct field access on the item object

**Placement timing**: Items should be placed on `Events.OnGameStart` after the campaign is loaded. For chunks not yet loaded, use `Events.OnLoadedTileDefinitions` or `Events.LoadGridsquare` to place items as chunks load.

### 8.5 `PQ_StateManager.lua` (Server)

**Purpose**: Track quest progression state, persist across saves.

```lua
PQ.StateManager = {}

-- State is stored in the server's global ModData
-- Key: PQ.MODDATA_KEY ("PQ_QuestState")

function PQ.StateManager.init()
    local globalModData = ModData.getOrCreate(PQ.MODDATA_KEY)
    if not globalModData.questState then
        globalModData.questState = PQ.STATE_NOT_STARTED
        globalModData.discoveredNodes = {}   -- node_id → true
        globalModData.activeObjectives = {}  -- objective_id → true
        globalModData.campaignId = ""
        ModData.transmit(PQ.MODDATA_KEY)
    end
end

function PQ.StateManager.onClueFound(clueId, nodeId)
    local state = ModData.getOrCreate(PQ.MODDATA_KEY)

    -- Mark node as discovered
    state.discoveredNodes[nodeId] = true

    -- Check if any gates are now satisfied
    PQ.StateManager.checkGates(state)

    -- Update objectives
    PQ.StateManager.updateObjectives(state)

    -- Persist
    ModData.transmit(PQ.MODDATA_KEY)

    -- Notify clients
    sendServerCommand("ProceduralQuests", "nodeDiscovered",
        { nodeId = nodeId, clueId = clueId })
end

function PQ.StateManager.checkGates(state)
    -- For each gate in the campaign:
    --   Count how many of its required dependencies are in discoveredNodes
    --   If count >= gate.required_count, mark gate as satisfied
    --   This may unlock new objectives and map markers
end

function PQ.StateManager.updateObjectives(state)
    -- For each objective in the campaign:
    --   If its trigger node is discovered, make it active
    --   If its completion node is discovered, mark it complete
end

function PQ.StateManager.getState()
    return ModData.getOrCreate(PQ.MODDATA_KEY)
end

function PQ.StateManager.isNodeDiscovered(nodeId)
    local state = PQ.StateManager.getState()
    return state.discoveredNodes[nodeId] == true
end
```

**ModData persistence**: PZ's `ModData.getOrCreate(key)` returns a persistent table that survives save/load. `ModData.transmit(key)` syncs to clients in multiplayer.

### 8.6 `PQ_Discovery.lua` (Client)

**Purpose**: Detect when the player picks up or reads a clue item.

```lua
PQ.Discovery = {}

function PQ.Discovery.init()
    -- Hook into inventory events
    Events.OnContainerUpdate.Add(PQ.Discovery.onContainerUpdate)

    -- Alternative: check player inventory periodically
    Events.EveryOneMinute.Add(PQ.Discovery.checkPlayerInventory)
end

function PQ.Discovery.onContainerUpdate(container)
    -- When a container changes, check if any PQ clue items
    -- were transferred to the player's inventory
end

function PQ.Discovery.checkPlayerInventory()
    local player = getPlayer()
    if not player then return end

    local inv = player:getInventory()
    local items = inv:getItems()

    for i = 0, items:size() - 1 do
        local item = items:get(i)
        if item:hasModData() then
            local modData = item:getModData()
            local clueId = modData[PQ.UNIQUE_KEY_PREFIX .. "id"]
            if clueId and not PQ.Discovery.isAlreadyFound(clueId) then
                PQ.Discovery.markFound(clueId, modData[PQ.UNIQUE_KEY_PREFIX .. "node"])
            end
        end
    end
end

function PQ.Discovery.markFound(clueId, nodeId)
    -- Record locally that we found this clue
    PQ.Discovery._found = PQ.Discovery._found or {}
    PQ.Discovery._found[clueId] = true

    -- Notify server
    sendClientCommand("ProceduralQuests", "clueFound",
        { clueId = clueId, nodeId = nodeId })
end

function PQ.Discovery.isAlreadyFound(clueId)
    PQ.Discovery._found = PQ.Discovery._found or {}
    return PQ.Discovery._found[clueId] == true
end
```

### 8.7 `PQ_QuestLog.lua` (Client)

**Purpose**: Display current objectives to the player. For v1, use print statements or a simple UI panel. A full custom UI is out of scope for the initial version.

```lua
PQ.QuestLog = {}

function PQ.QuestLog.init()
    -- Listen for state updates from server
    Events.OnServerCommand.Add(function(module, command, args)
        if module ~= "ProceduralQuests" then return end

        if command == "nodeDiscovered" then
            PQ.QuestLog.onNodeDiscovered(args.nodeId, args.clueId)
        elseif command == "objectivesUpdate" then
            PQ.QuestLog.onObjectivesUpdate(args)
        end
    end)
end

function PQ.QuestLog.onNodeDiscovered(nodeId, clueId)
    -- Show notification to player
    -- For v1: use HaloTextHelper or print
    local player = getPlayer()
    if player then
        player:Say("Found a clue...")  -- simple feedback
    end
end

function PQ.QuestLog.showObjectives()
    -- Display current active objectives
    -- For v1: print to console; for v2: custom ISPanel UI
    local state = PQ.StateManager.getState()
    for _, obj in pairs(PQ.ActiveCampaign.objectives) do
        local status = "[ ]"
        if state.completedObjectives and state.completedObjectives[obj.objective_id] then
            status = "[X]"
        elseif state.activeObjectives and state.activeObjectives[obj.objective_id] then
            status = "[>]"
        end
        print(status .. " " .. obj.text)
    end
end
```

### 8.8 `PQ_MapMarkers.lua` (Client)

**Purpose**: Show/hide map markers as the player progresses.

```lua
PQ.MapMarkers = {}

function PQ.MapMarkers.init()
    Events.OnServerCommand.Add(function(module, command, args)
        if module ~= "ProceduralQuests" then return end
        if command == "markersUpdate" then
            PQ.MapMarkers.refresh(args)
        end
    end)
end

function PQ.MapMarkers.refresh(visibleMarkers)
    -- Remove old markers
    PQ.MapMarkers.clearAll()

    -- Add visible markers
    for _, marker in pairs(visibleMarkers) do
        PQ.MapMarkers.addMarker(marker)
    end
end

function PQ.MapMarkers.addMarker(marker)
    -- Use PZ's map marker API
    -- The exact API needs verification; likely involves:
    -- WorldMarkers.getInstance():addGridSquareMarker(...)
    -- or similar Build 42 API
    local sq = getSquare(marker.x, marker.y, 0)
    if sq then
        -- Add marker to the map
        -- Implementation depends on PZ Build 42 marker API
    end
end

function PQ.MapMarkers.clearAll()
    -- Remove all PQ markers from the map
end
```

### 8.9 `PQ_ServerCommands.lua` / `PQ_ClientCommands.lua`

**Purpose**: Route commands between client and server.

```lua
-- PQ_ServerCommands.lua (Server)
Events.OnClientCommand.Add(function(module, command, player, args)
    if module ~= PQ.MOD_ID then return end

    if command == "clueFound" then
        PQ.StateManager.onClueFound(args.clueId, args.nodeId)
    elseif command == "requestState" then
        -- Send current state to requesting client
        local state = PQ.StateManager.getState()
        sendServerCommand(player, PQ.MOD_ID, "stateSync", state)
    end
end)

-- PQ_ClientCommands.lua (Client)
Events.OnServerCommand.Add(function(module, command, args)
    if module ~= PQ.MOD_ID then return end

    if command == "nodeDiscovered" then
        PQ.QuestLog.onNodeDiscovered(args.nodeId, args.clueId)
    elseif command == "stateSync" then
        PQ.Discovery.syncState(args)
    elseif command == "markersUpdate" then
        PQ.MapMarkers.refresh(args)
    elseif command == "objectivesUpdate" then
        PQ.QuestLog.onObjectivesUpdate(args)
    end
end)
```

### 8.10 Initialization Sequence

```lua
-- In a shared or server init file:

Events.OnGameStart.Add(function()
    -- 1. Load campaign
    local campaignPath = PQ.CampaignLoader.getCampaignPath()
    local success = PQ.CampaignLoader.loadCampaign(campaignPath)
    if not success then
        print("[PQ] No campaign loaded")
        return
    end

    -- 2. Initialize state manager
    PQ.StateManager.init()

    -- 3. Place clue items (server only, on first load)
    if isServer() or not isClient() then
        local state = PQ.StateManager.getState()
        if not state.itemsPlaced then
            PQ.ItemPlacer.placeAllClues(PQ.ActiveCampaign)
            state.itemsPlaced = true
            ModData.transmit(PQ.MODDATA_KEY)
        end
    end

    -- 4. Initialize client systems
    if isClient() or not isServer() then
        PQ.Discovery.init()
        PQ.QuestLog.init()
        PQ.MapMarkers.init()

        -- Request current state from server
        sendClientCommand(PQ.MOD_ID, "requestState", {})
    end

    print("[PQ] ProceduralQuests initialized")
end)
```

---

## 9. Campaign JSON Schema

The campaign JSON file is the contract between the Python engine and the Lua adapter. Here is the complete schema:

```json
{
  "metadata": {
    "campaign_id": "string — unique identifier",
    "seed": "integer — generation seed",
    "story_module_id": "string — e.g. 'missing_family'",
    "story_module_version": "string — e.g. '1.0.0'",
    "world_id": "string",
    "generated_at": "string — ISO 8601 timestamp",
    "engine_version": "string — e.g. '0.1.0'",
    "title": "string — campaign display title",
    "description": "string — brief campaign description"
  },
  "clues": [
    {
      "clue_id": "string — unique",
      "node_id": "string — quest graph node reference",
      "location_id": "string — world location reference",
      "container_id": "string — container within location",
      "item_type": "string — PZ item type, e.g. 'Base.Notebook'",
      "title": "string — in-game item name",
      "content": "string — readable text, <PAGE> delimited",
      "clue_type": "string — from story module",
      "points_to_location": "string | null — location ID revealed",
      "unlocks_nodes": ["string — node IDs unlocked by finding this"],
      "spoiler_level": "integer — 0=safe, 1=hints, 2=reveals",
      "x": "integer | null — PZ absolute X",
      "y": "integer | null — PZ absolute Y",
      "level": "integer — PZ z-level (0=ground)"
    }
  ],
  "objectives": [
    {
      "objective_id": "string",
      "text": "string — player-visible text",
      "node_id": "string — shows when this node reached",
      "completed_by_node": "string — marks complete when found",
      "sort_order": "integer",
      "is_optional": "boolean"
    }
  ],
  "markers": [
    {
      "marker_id": "string",
      "label": "string — marker display text",
      "x": "integer",
      "y": "integer",
      "icon": "string — 'default' or PZ icon name",
      "visible_after_node": "string — node ID trigger, empty=always"
    }
  ],
  "characters": {
    "character_id": {
      "name": "string",
      "role": "string — from CharacterRole enum",
      "description": "string"
    }
  },
  "solution": {},
  "solution_encrypted": false
}
```

---

## 10. Spoiler Protection

### 10.1 Module: `engine/crypto/spoiler.py`

The player is also the developer, so the solution data must be separable from the runtime data the mod needs.

### 10.2 Design

**Two-file approach**:
1. `campaign.json` — contains everything the mod needs: clues (with text), objectives, markers, characters. Does NOT contain the solution.
2. `campaign_solution.json.enc` — encrypted file containing the full solution (what happened, optimal path, full graph). Only decryptable after the player completes the campaign.

**Encryption scheme**:
- Use `Fernet` (symmetric, from Python's `cryptography` package) for simplicity.
- The encryption key is derived from a passphrase that the engine generates and stores separately.
- For v1: the key is stored in `campaign_key.txt` alongside the campaign. The player can choose not to look at it. This is an honor-system deterrent, not cryptographic security.
- For v2 (future): the key could be stored on a remote server, released only when the mod reports campaign completion.

```python
from cryptography.fernet import Fernet
import base64, hashlib

class SpoilerProtection:
    @staticmethod
    def generate_key() -> bytes:
        """Generate a new Fernet key."""
        return Fernet.generate_key()

    @staticmethod
    def encrypt_solution(solution: dict, key: bytes) -> bytes:
        """Encrypt solution data."""
        f = Fernet(key)
        plaintext = json.dumps(solution).encode()
        return f.encrypt(plaintext)

    @staticmethod
    def decrypt_solution(ciphertext: bytes, key: bytes) -> dict:
        """Decrypt solution data."""
        f = Fernet(key)
        plaintext = f.decrypt(ciphertext)
        return json.loads(plaintext.decode())
```

**Dependency**: Add `cryptography` to `pyproject.toml` optional dependencies.

---

## 11. CLI Interface

### 11.1 Module: `cli.py`

```
Usage:
    python cli.py generate --seed SEED --world WORLD_MODULE --story STORY_MODULE [--output DIR]
    python cli.py generate --seed SEED --world WORLD_MODULE --story STORY_MODULE --no-ai [--output DIR]
    python cli.py validate --campaign CAMPAIGN_JSON
    python cli.py decrypt --campaign-dir DIR --key KEY_FILE
    python cli.py info --campaign CAMPAIGN_JSON
```

### 11.2 Commands

#### `generate`
1. Import the world definition module and instantiate the World.
2. Import the story module and instantiate via `get_module()`.
3. Create `QuestGenerator(world, story_module, seed)` and call `generate()`.
4. If `--no-ai` is NOT set:
   a. Create `ClueRenderer` and render all clues.
   b. Validate all rendered text.
5. If `--no-ai` IS set:
   a. Use placeholder text: `"[PLACEHOLDER: {clue_type} content for {title}]"`.
6. Create `CampaignExporter` and export.
7. Write `campaign.json` and optionally `campaign_solution.json.enc` + `campaign_key.txt` to the output directory.
8. Print summary: number of clues, locations, objectives, seed, campaign ID.

#### `validate`
1. Load campaign JSON.
2. Check all required fields are present.
3. Check coordinate consistency.
4. Check all node references are valid.
5. Print pass/fail with details.

#### `decrypt`
1. Read the encrypted solution file and key file.
2. Decrypt and print the solution.

#### `info`
1. Load campaign JSON.
2. Print metadata, clue count, objective list, location list (without solution spoilers).

---

## 12. Testing Strategy

### 12.1 Existing Tests (✅ 20 tests passing)

`engine/tests/test_models.py` covers:
- World: lookup, tags, validation (clean, bad ref, duplicate IDs), container lookup
- QuestGraph: validation (clean, cycle, missing deps, no start, no ending), node lookup, clue nodes, start/ending
- StoryModule: validation (clean, bad clue ref, unreferenced required), sorted beats
- Campaign: JSON roundtrip, dict structure

### 12.2 Generator Tests (`engine/tests/test_generator.py`)

| Test | Description |
|---|---|
| `test_seed_reproducibility` | Same seed + world + module → identical graph |
| `test_different_seeds` | Different seeds → different graphs |
| `test_graph_validates` | Generated graph passes `QuestGraph.validate()` |
| `test_all_clues_placed` | Every required ClueSpec has at least `min_count` ClueNodes |
| `test_no_duplicate_placement` | No two clues share the same slot |
| `test_location_tag_constraints` | Clues respect `required_location_tags` and `forbidden_location_tags` |
| `test_container_tag_constraints` | Clues respect `required_container_tags` |
| `test_beat_dependencies` | Clues in beat N depend on beat N-1's gate |
| `test_gate_thresholds` | Gate `required_count` matches beat's `min_clues_to_progress` |
| `test_points_to_locations` | Clues with `can_point_to_location` point to valid locations |
| `test_insufficient_world` | `GenerationError` raised when world can't satisfy module |
| `test_no_available_slots` | `GenerationError` when all slots are taken |
| `test_ending_depends_on_last_gate` | EndingNode depends on the final beat's gate |

### 12.3 Story Module Tests (`engine/tests/test_story_modules.py`)

| Test | Description |
|---|---|
| `test_missing_family_module_validates` | Module definition passes `StoryModule.validate()` |
| `test_missing_family_has_all_beats` | 4 beats in correct order |
| `test_missing_family_required_clues` | All required ClueSpecs present |
| `test_missing_family_location_requirements` | `required_location_tags` are set |
| `test_missing_family_prompt_templates` | All required ClueSpecs have non-empty `prompt_template` |
| `test_generate_with_missing_family` | Full generation succeeds with a compatible world |

### 12.4 AI Text Tests (`engine/tests/test_ai_text.py`)

| Test | Description |
|---|---|
| `test_fact_validator_pass` | Validator passes when required facts present |
| `test_fact_validator_missing_fact` | Validator fails when required fact absent |
| `test_fact_validator_forbidden_content` | Validator fails when forbidden content present |
| `test_page_length_validation` | Validator catches pages exceeding char limit |
| `test_page_count_validation` | Validator catches too many pages |
| `test_cache_put_get` | Cache roundtrip works |
| `test_cache_miss` | Cache returns None for missing entries |
| `test_cache_invalidation` | Cache rejects stale versions |
| `test_render_with_mock_llm` | Renderer produces valid output with mocked LLM |
| `test_render_retry_on_validation_failure` | Renderer retries when validation fails |

### 12.5 Exporter Tests (`engine/tests/test_exporter.py`)

| Test | Description |
|---|---|
| `test_full_export_roundtrip` | Export → JSON → re-import produces equivalent Campaign |
| `test_placed_clues_have_coordinates` | All PlacedClues have x, y, level |
| `test_objectives_match_beats` | One objective per beat |
| `test_markers_match_locations` | One marker per LocationNode |
| `test_solution_encryption` | Encrypted solution decrypts correctly |
| `test_campaign_without_solution` | Campaign JSON has empty solution when encrypted |

### 12.6 Integration Test

A full end-to-end test using the `--no-ai` flag:
1. Create a 3-location starter world.
2. Generate with the Missing Family module and a fixed seed.
3. Export the campaign.
4. Validate the campaign JSON.
5. Assert all clues are present with valid coordinates.
6. Assert objectives and markers are generated.
7. Assert the graph is solvable (all endings reachable).

---

## 13. Known Issues and Open Questions

### 13.1 Known Bugs
- **`datetime.utcnow()` deprecation** in `campaign.py` line 70: Change `datetime.utcnow().isoformat()` to `datetime.now(timezone.utc).isoformat()`. The `timezone` import is already present.

### 13.2 PZ API Unknowns
- **Literature item text API**: The exact method for setting multi-page readable text on PZ items is not documented in the official JavaDocs. The Literature subclass likely has page/text methods not found during research. **Action**: decompile PZ's Java source or examine the Welcome Note mod's compiled code to identify the correct method signature. Fallback: use ModData to store text and hook the reading UI.
- **Map marker API**: The Build 42 API for adding/removing map markers needs verification. `WorldMarkers.getInstance()` is likely but unconfirmed.
- **Container identification**: Mapping abstract `container_id` values to specific furniture containers on a tile requires understanding PZ's container naming/indexing system. For v1, fallback to floor placement.

### 13.3 Open Design Decisions
- **Multiplayer support**: The architecture supports it (client/server split, ModData sync, sendCommand), but testing and edge cases (what happens when two players find the same clue simultaneously?) are deferred.
- **Multiple simultaneous campaigns**: Not supported in v1. One active campaign at a time.
- **Campaign loading UX**: How the player selects and activates a campaign in-game. For v1: file must be manually placed. For v2: in-game menu.
- **Chunk loading**: Items placed at coordinates in unloaded chunks need deferred placement. The current design uses `Events.OnGameStart`, which may not cover all chunks. Need to investigate `Events.LoadGridsquare` or similar.
- **Ending mechanics**: The design doc mentions "This is how you died" but the exact ending trigger (player reaches a location? finds all clues? timer?) is not defined. For v1: ending triggers when all required clues are found and the player reaches the destination LocationNode.

---

## 14. Implementation Order

This is the recommended build sequence. Each phase should be code-complete and tested before moving to the next.

### Phase 1: Core Generator (no AI, no PZ)
1. Fix `datetime.utcnow()` bug in `campaign.py`
2. Implement `QuestGenerator` in `engine/generators/quest_generator.py`
3. Implement `StoryModuleBase` in `engine/story_modules/base.py`
4. Implement `MissingFamilyModule` in `engine/story_modules/missing_family.py`
5. Create `kentucky_starter.py` world definition in `worlds/`
6. Write generator tests
7. Write story module tests

**Exit criteria**: `QuestGenerator.generate()` produces a valid QuestGraph for the Missing Family module with the Kentucky starter world. All generator and module tests pass. Seed reproducibility confirmed.

### Phase 2: Campaign Export (no AI)
1. Implement `CampaignExporter` in `engine/exporters/campaign_exporter.py`
2. Implement `SpoilerProtection` in `engine/crypto/spoiler.py`
3. Implement CLI (`cli.py`) with `generate --no-ai`, `validate`, `info`, `decrypt`
4. Write exporter tests

**Exit criteria**: `python cli.py generate --no-ai --seed 42 --world worlds.kentucky_starter --story missing_family` produces a valid `campaign.json` with placeholder text. JSON validates against the schema. Full integration test passes.

### Phase 3: AI Text Pipeline
1. Implement `ClueRenderer` in `engine/ai_text/renderer.py`
2. Implement `FactValidator` in `engine/ai_text/validator.py`
3. Implement `TextCache` in `engine/ai_text/cache.py`
4. Write prompt templates for all MissingFamily ClueSpecs
5. Write AI text tests
6. Update CLI to support generation with AI

**Exit criteria**: `python cli.py generate --seed 42 --world worlds.kentucky_starter --story missing_family` produces a campaign with AI-generated clue text that passes fact validation. Cached text is reused on re-runs.

### Phase 4: PZ Lua Adapter (Proof of Concept)
1. Bundle JSON parser library
2. Implement `PQ_CampaignLoader.lua`
3. Implement `PQ_ItemPlacer.lua` — start with the critical experiment: **place one readable note at known coordinates**
4. Implement `PQ_StateManager.lua`
5. Implement `PQ_Discovery.lua`
6. Implement `PQ_QuestLog.lua` (minimal: console output)
7. Implement `PQ_MapMarkers.lua` (if API is confirmed)
8. Implement command routing (`PQ_ServerCommands.lua`, `PQ_ClientCommands.lua`)
9. Write initialization sequence
10. Test in PZ Build 42

**Exit criteria**: A generated campaign can be loaded in PZ. Clue items appear at the correct locations with readable text. Picking up a clue updates quest state. Quest can be played through from start to ending.

### Phase 5: Polish and Integration
1. In-game campaign selection menu
2. Proper quest log UI (ISPanel)
3. Sound/visual feedback on clue discovery
4. Chunk-loading deferred placement
5. Multiplayer testing
6. Additional story modules

---

*End of specification.*
