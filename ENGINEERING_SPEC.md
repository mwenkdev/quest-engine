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
      │  - Seal spoiler data     │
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
- **Spoiler protection**: The player is also the developer. Anything that gives the story away is sealed (section 10), so opening a data file doesn't spoil it.

### 1.4 Quest Style Roadmap

Every quest is built on a hidden **case file** (section 3.5): the facts of what happened, chosen by the engine from the seed. Quest styles differ in how clues relate to those facts and in how the quest ends.

| Version | Style | Case facts | Clues | Ending |
|---|---|---|---|---|
| **v1** | Trail with a varying case | Vary by seed | All true | Reach the final location |
| **v2** | Trail with a mystery | Vary by seed | Mostly true, some red herrings | Reach the final location |
| **v3** | Solve a case | Vary by seed | Can conflict; witnesses can lie | Name the right answer |

A fully fixed story is a v1 module whose case slots each have one option.

Phases 0-5 (section 14) build v1 only. To leave room for v2 and v3, v1 includes `FactReveal.claimed_by`, `FactReveal.is_true` and `EndingNode.condition`. Do not build red herrings, lying witnesses, deduction checks or an answer UI in v1.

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
│   │   ├── case.py              # TO BUILD — CaseFile, Fact, FactReveal, CaseSlot, CaseOption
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
│   │   └── spoiler.py           # TO BUILD — sealing of spoiler data
│   └── tests/
│       ├── __init__.py          # exists (empty)
│       ├── test_models.py       # ✅ DONE — 20 tests, all passing
│       ├── test_seal_format.py  # ✅ DONE — fixed sealing example (fixtures/seal_example.json)
│       ├── test_generator.py    # TO BUILD
│       ├── test_story_modules.py# TO BUILD
│       ├── test_ai_text.py      # TO BUILD
│       └── test_exporter.py     # TO BUILD
├── worlds/
│   └── rosewood.py              # TO BUILD — Rosewood starter world (section 5.4)
├── campaigns/                   # output directory for generated campaign JSON
├── cli.py                       # TO BUILD — command-line interface
├── pz-test-mod/                     # Phase 0 in-game test, see its README.md; written, not yet run in game
└── pz-mod/
    ├── common/                      # Build 42 shared folder, may be empty (.gitkeep)
    └── 42/
        ├── mod.info                 # ✅ DONE
        └── media/
            └── lua/
                ├── shared/
                │   ├── PQ_Constants.lua     # ✅ DONE
                │   ├── PQ_Seal.lua          # WRITTEN, not yet tested in game — decode sealed data
                │   └── lib/json.lua         # TO BUILD — bundled JSON parser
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

The data models in `engine/models/` are **already implemented and tested**, except for the case file model and the fields that support it (sections 3.5 and 3.6) and the campaign additions in section 3.4, which are TO BUILD. They are the canonical data structures. This section documents their contracts for reference by the generator and adapter.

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
PZ Build 42 uses absolute X, Y coordinates. Each map cell is 256×256 tiles (it was 300×300 in Build 41). To convert cell-relative coords: `absolute = cell_index * 256 + relative_offset`. Take coordinates from a Build 42 map or in game, not from Build 41 sources. Level 0 is ground floor, positive levels go up.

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
| `solution` | `dict` | Solution data, written to a separate sealed file |
| `solution_encrypted` | `bool` | True when the solution is kept out of `campaign.json` (sealed separately, section 10) |
| `characters` | `dict` | Character display info for quest log |

**Methods**: `to_dict()`, `to_json()`, `save(path)`, `from_json(cls, json_str)`

#### Additions — TO BUILD (Phase 2)
All have defaults and are included in `to_dict` / `from_json`.

| Model | New field | Type | Description |
|---|---|---|---|
| `PlacedClue` | `arrival` | `str` = `"found"` | `ClueArrival` value (section 3.6) |
| `PlacedClue` | `appears_after` | `str` = `""` | For delivered clues: the gate that must be satisfied first |
| `PlacedClue` | `container_type` | `str` = `""` | `ContainerType` value, so the adapter can find suitable furniture |
| `Campaign` | `gates` | `list[CampaignGate]` | Progress rules the adapter checks |
| `Campaign` | `scenes` | `list[CampaignScene]` | Scenes to set up in the world. v1 has one, the final scene |
| `Campaign` | `endings` | `list[CampaignEnding]` | Ways the quest can end. v1 has one |

`CampaignGate`: `node_id: str`, `clue_nodes: list[str]`, `required_count: int`, `requires_gates: list[str]` (all must be satisfied first; v1 has the previous beat's gate, or none for the first beat).

`CampaignScene`: `scene_id: str`, `kind: str` (`SceneKind` value), `x: int`, `y: int`, `level: int`, `appears_after: str` (gate node ID).

`CampaignEnding`: `node_id: str`, `kind: str` (`EndingConditionKind` value), `requires_gates: list[str]`, `x: int`, `y: int`, `level: int`.

**Known bug**: `CampaignMetadata.__post_init__` uses deprecated `datetime.utcnow()`. Fix: change to `datetime.now(timezone.utc).isoformat()`.

### 3.5 Case File Model (`engine/models/case.py`) — TO BUILD

**Purpose**: The hidden truth of one quest. A story module defines *slots* (questions such as "why did they leave?") with possible *options*. The generator picks one option per slot, giving the *facts*. Clues then reveal those facts.

#### `CaseOption` (template)
| Field | Type | Default | Description |
|---|---|---|---|
| `option_id` | `str` | required | Unique within its slot |
| `text` | `str` | required | Plain statement of the fact; may contain `{placeholders}` |
| `keywords` | `list[str]` | `[]` | Phrases that count as stating this fact, for `FactValidator`; may contain `{placeholders}` |
| `requires` | `dict[str, list[str]]` | `{}` | slot_id → option IDs this option is compatible with. Slots not listed are unrestricted |
| `required_location_tags` | `list[str]` | `[]` | For the destination slot: tags the destination must have |
| `terms` | `dict[str, str]` | `{}` | Extra placeholder values this option supplies to all text, e.g. `missing_relation` → `brother` |
| `scene` | `Optional[SceneKind]` | `None` | What the player finds at the destination. `(str, Enum)`: `BODY`, `HOSTILE`, `CACHE`. At most one slot may set it |

#### `CaseSlot` (template)
| Field | Type | Default | Description |
|---|---|---|---|
| `slot_id` | `str` | required | Unique within the story module |
| `label` | `str` | required | The question it answers |
| `options` | `list[CaseOption]` | `[]` | Possible answers; must not be empty |
| `is_destination` | `bool` | `False` | This slot decides the destination location. At most one per module |

#### `Fact` (generated)
| Field | Type | Default | Description |
|---|---|---|---|
| `fact_id` | `str` | required | Equal to the `slot_id` it answers |
| `option_id` | `str` | required | The chosen option |
| `text` | `str` | required | Copied from the option |
| `keywords` | `list[str]` | `[]` | Copied from the option |
| `terms` | `dict[str, str]` | `{}` | Copied from the option |
| `scene` | `Optional[SceneKind]` | `None` | Copied from the option |

Placeholders are filled with character names, location names and the case's `terms` when text is rendered, not when the case is generated.

#### `CaseFile` (generated)
| Field | Type | Default | Description |
|---|---|---|---|
| `facts` | `list[Fact]` | `[]` | One per slot, in slot order |

**Methods**: `get_fact(fact_id) → Optional[Fact]`, `validate() → list[str]` (duplicate fact IDs), `to_dict()`, `from_dict(cls, data)`

#### `FactReveal`
Links a clue to a fact it reveals.

| Field | Type | Default | Description |
|---|---|---|---|
| `fact_id` | `str` | required | |
| `claimed_by` | `str` | `""` | character_id making the claim; empty for physical evidence |
| `is_true` | `bool` | `True` | Always `True` in v1. v2 will also need to store what a false clue claims |

#### `EndingCondition`
| Field | Type | Default | Description |
|---|---|---|---|
| `kind` | `EndingConditionKind` | `REACH_LOCATION` | `(str, Enum)`; v1 has only `REACH_LOCATION`. v3 adds one for submitting an answer |
| `location_id` | `str` | `""` | Location to reach, for `REACH_LOCATION` |

An ending triggers when its required dependencies are satisfied **and** its condition is met.

#### Additions to existing models
All are optional with defaults, so existing code and tests keep working.

| Model | New field | Type | Default |
|---|---|---|---|
| `StoryModule` | `case_slots` | `list[CaseSlot]` | `[]` |
| `ClueSpec` | `reveals` | `list[str]` (slot IDs) | `[]` |
| `ClueSpec` | `claimed_by` | `str` (character_id) | `""` |
| `ClueNode` | `reveals` | `list[FactReveal]` | `[]` |
| `EndingNode` | `condition` | `EndingCondition` | `EndingCondition()` |
| `QuestGraph` | `case` | `Optional[CaseFile]` | `None` |

`StoryModule.validate()` additionally checks: duplicate slot or option IDs, empty slots, more than one destination slot, `requires` / `reveals` / `claimed_by` references that don't exist, and that **every slot is revealed by at least one required `ClueSpec`**.

`QuestGraph.validate()` additionally checks, when `case` is set, that every `FactReveal.fact_id` exists in the case and every fact is revealed by at least one clue.

### 3.6 Clue Arrival and Site (in `engine/models/story.py`) — TO BUILD

All clues are written before play. These settings only decide where a finished clue goes and when the adapter places it.

#### `ClueArrival(str, Enum)`
| Value | Meaning |
|---|---|
| `FOUND` | Present from the start. The adapter places it when its area first loads, before anyone can search there |
| `DELIVERED` | Brought by a character the player never sees, while the player is away |

A later version can add a value for clues handed over by a living NPC. Don't add it in v1: Build 42 has no human NPCs.

#### `ClueSite(str, Enum)`
`ANYWHERE` (any location except the start and destination), `START`, `DESTINATION`

#### New fields
| Model | Field | Type | Default |
|---|---|---|---|
| `ClueSpec` | `arrival` | `ClueArrival` | `FOUND` |
| `ClueSpec` | `site` | `ClueSite` | `ANYWHERE` |
| `ClueNode` | `arrival` | `ClueArrival` | `FOUND` |

#### Rules
- **Nothing new ever appears inside a container the player may already have searched.** Delivered clues only go in containers tagged `visible`, such as a table top or the floor by a door.
- A delivered clue is either a message left for the player or part of the final scene. A message is written to the player and signed by its `claimed_by` character.
- A delivered clue appears only after the previous beat's gate is satisfied, so it can't belong to the first beat. `StoryModule.validate()` checks this, and that a spec with `site=DESTINATION` is always `DELIVERED`.
- **Found clues can be discovered in any order.** Dependencies between beats describe the intended order; they don't stop a clue from counting when found early.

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

**Step 2: Build the case file**
1. List every combination of one option per slot, in declared order (`itertools.product`).
2. Drop combinations that break any option's `requires`, or whose destination option has no location in the world with all of its `required_location_tags`.
3. If none remain, raise `GenerationError`. Otherwise pick one with `rng.choice()` and store it as `QuestGraph.case`.

A module with no `case_slots` skips this step and leaves `case` as `None`.

**Step 3: Select locations**
1. List every pair of different locations (start, destination), in world order, where the start can hold all `START` clues, the destination can hold all `DESTINATION` clues, and the destination matches the case's destination option. "Can hold" means the tags match and there are enough free slots, including the `visible` tag for delivered clues.
2. If there are none, raise `GenerationError`. Otherwise pick one with `rng.choice()` and create `LocationNode(is_start=True)` and `LocationNode(is_destination=True)`.
3. Pool the remaining locations for `ANYWHERE` clues, leaving out every location that matches any destination option, even the ones not chosen. Otherwise a mid-story clue could send the player to a dangerous final location. Nothing is placed at the destination before the final scene.

**Step 4: Generate clues per beat**
Process beats in order (`story_module.sorted_beats`):

For each beat:
1. Collect the beat's `clue_types`.
2. For each clue type, look up its `ClueSpec`.
3. Determine count: for required specs, use `min_count`. For optional specs, use `rng.randint(0, max_count)`.
4. For each clue instance:
   a. **Select location**: the start or destination if the spec's `site` says so; otherwise from the available pool, filtered by the spec's `required_location_tags` and `forbidden_location_tags`. Use `rng.choice()`.
   b. **Select container**: within the chosen location, filtered by `required_container_tags`, plus `visible` for delivered clues. Use `rng.choice()`.
   c. **Select slot**: pick an unused `ItemSlot` from the container. If no unused slots, skip this location and try another.
   d. **Create ClueNode**: set `location_id`, `container_id`, `clue_type`, `spoiler_level`, `arrival` from spec.
   e. **Set `points_to`**: if the spec's `can_point_to_location` is True, point to the location of the next beat's first `ANYWHERE` clue. Do this after all clues are placed. If the next beat has none, or there is no next beat, point to the destination, but only for clues that reveal the destination slot; others get `None`.
   f. **Set dependencies**: clues in beat N depend on the gate from beat N-1 (if N > 0).
   g. **Set `reveals`**: one `FactReveal` per slot in the spec's `reveals`, with `claimed_by` from the spec and `is_true=True`.

**Step 5: Create gates**
For each beat, including the last, create a `GateNode`:
- `required_count` = `beat.min_clues_to_progress`. It counts this beat's clues only.
- Dependencies: all required `ClueNodes` from this beat, plus the previous beat's gate if there is one.
- All nodes in the next beat depend on this gate.

A gate is satisfied when enough of its clues have been found **and** the previous gate is satisfied. Clues found early count as soon as the earlier gates are satisfied.

**Step 6: Create ending**
Create an `EndingNode`:
- Depends on the last beat's gate.
- `ending_type` = "resolution" by default.
- `condition` = `REACH_LOCATION` with the destination's `location_id`.

**Step 7: Assign node IDs**
Use deterministic IDs: `f"{quest_id}_{node_type}_{index:03d}"`, e.g. `"quest_001_clue_001"`.

**Step 8: Validate**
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

    def get_character_names(
        self, rng: random.Random, case: CaseFile | None = None
    ) -> dict[str, str]:
        """Generate character names for this quest instance.

        Args:
            rng: Seeded RNG for deterministic name selection.
            case: The generated case, for names that depend on it.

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

**Narrative**: The player searches for a missing family member in and around Rosewood, Kentucky. Notes, journals, and evidence found around town reveal what happened and where to search next. The trail ends with a dangerous trip to the state prison or a remote bunker. Who the missing person is to the player, why they left, who was involved, where they ended up and their fate all vary by seed.

#### Characters

| character_id | Role | Description |
|---|---|---|
| `missing_person` | `MISSING_PERSON` | The family member who vanished. Their relationship to the player is a case slot |
| `narrator` | `NARRATOR` | The player character (implicit, provides framing) |
| `sister` | `WITNESS` | Sister of the missing person, so the player's sister, aunt or daughter; left notes |
| `neighbor` | `WITNESS` | Neighbor who saw something |
| `stranger` | `BYSTANDER` | A survivor who crossed paths with the missing person |

`MissingFamilyModule` overrides `get_character_names` and picks from its own name lists, matching the missing person's name to `relationship`. The AI doesn't choose names, because the fact keywords need them.

#### Case Slots

| slot_id | Option | Meaning | Compatible with |
|---|---|---|---|
| `relationship` | `brother`, `sister`, `father`, `mother`, `son`, `daughter` | Who the missing person is to the player | — |
| `reason` | `medicine` | Went to find medicine for someone | `companion`: `sister`, `neighbor` |
| | `rescue` | Went to bring someone back | `companion`: `sister` |
| | `fleeing` | Was running from someone | `companion`: `stranger` |
| | `meeting` | Agreed to meet someone who promised safety | `companion`: `stranger` |
| `companion` | `sister`, `neighbor`, `stranger` | The other person involved in the reason | — |
| `place` (destination) | `prison` | Headed for the state prison | Location tagged `prison` |
| | `bunker` | Headed for the Cold War bunker | Location tagged `bunker` |
| `fate` | `dead` | Died there; the player finds the body and a final note | — |
| | `turned` | Became a zombie; the player finds them at the final location, with a note written beforehand | — |
| | `moved_on` | Survived and left; the player finds a message and a stash | — |

This gives 30 different stories in a world with both kinds of destination (15 with one), or 180 cases counting the six relationships. No fate requires a living NPC.

Two combinations are left out on purpose. The neighbor can't need rescuing while also leaving a note at the family house. Fleeing from the neighbor would make that note a confession, since all v1 clues are true; it suits a lying witness in v3.

**Relationship terms**

| Option | `missing_relation` | `sister_relation` (who the sister is to the player) | `missing_pronouns` |
|---|---|---|---|
| `brother` | brother | sister | he/him |
| `sister` | sister | sister | she/her |
| `father` | father | aunt | he/him |
| `mother` | mother | aunt | she/her |
| `son` | son | daughter | he/him |
| `daughter` | daughter | daughter | she/her |

A son or daughter is old enough to travel alone.

#### Clue Specs

All clues are `FOUND` at site `ANYWHERE` unless stated.

| clue_type | Category | Required | Beat | Reveals | Claimed by | Description |
|---|---|---|---|---|---|---|
| `initial_note` | `NOTE` | Yes | intro | `relationship` | `missing_person` | A note at the family house hinting something is wrong. Site `START` |
| `sister_letter` | `LETTER` | Yes | investigation | `reason` | `sister` | Letter from the sister saying why they left and where they were headed next |
| `neighbor_account` | `WITNESS_ACCOUNT` | Yes | investigation | `companion` | `neighbor` | A note from the neighbor, left for the player at the family house, saying what they saw. Site `START`, `DELIVERED` |
| `travel_diary` | `DIARY` | Yes | revelation | `reason`, `companion` | `missing_person` | Diary pages from the missing person's journey |
| `official_doc` | `OFFICIAL_DOCUMENT` | No | revelation | `reason` | — | Hospital record, police report, or similar |
| `final_map` | `MAP` | Yes | revelation | `place` | — | Map leading to the final location |
| `farewell_note` | `NOTE` | Yes | resolution | `fate` | `missing_person` | The missing person's final message. Site `DESTINATION`, `DELIVERED` with the final scene |

#### Story Beats

| beat_id | Order | Label | Clue Types | Gate Threshold |
|---|---|---|---|---|
| `intro` | 0 | "Something's Wrong" | `initial_note` | 1 |
| `investigation` | 1 | "Searching for Answers" | `sister_letter`, `neighbor_account` | 2 |
| `revelation` | 2 | "The Trail" | `travel_diary`, `final_map`, `official_doc` | 2 |
| `resolution` | 3 | "Into the Dark" | `farewell_note` | 1 |

The `fate` options set `scene`: `dead` → `BODY`, `turned` → `HOSTILE`, `moved_on` → `CACHE`.

**Why the late arrivals make sense**
- The neighbor came by while the player was out. The `investigation` objective must hint at checking back at the family house.
- The missing person was still on the move. If the player goes to the final location early, it is empty because nobody has arrived yet, and the `revelation` objective must tell them to keep looking for answers.

**Text rules that follow from this**
- No clue may say the missing person has already reached the final location, only that they are heading there.
- `farewell_note` must not give an arrival date or say how long they have been there, since the player may have visited earlier.

#### Story Outline

What each clue says in each case. These are the facts the text must express; the AI only supplies the wording.

**Rules for every clue**
- Never state the player's name, gender, age or job. The player makes their own character.
- Use relative times ("Tuesday", "three days ago"), not calendar dates.
- Name the missing person, and use the relationship terms where a real writer would.

**1. `initial_note`** (missing person, at the family house): says who they are to the player, that they had to leave, and that {sister_name} knows more, with the place she was last staying. It doesn't say why they left, who is involved or where they will end up.

**2. `sister_letter`** (sister): says why they left and where they went first.

| Case | What she says |
|---|---|
| `medicine`, `sister` | She is sick, and they went to find medicine for her |
| `medicine`, `neighbor` | They went to find medicine for someone close by; she doesn't know who |
| `rescue`, `sister` | She is stuck with a group that won't let her leave, and asked them to come. Someone who got out carried the letter. She can't say where she is |
| `fleeing`, `stranger` | They were frightened of someone and had to get away |
| `meeting`, `stranger` | They had been promised somewhere safe and went to meet the person offering it |

**3. `neighbor_account`** (neighbor, left for the player at the family house): says who was involved.

| Case | What the neighbor says |
|---|---|
| `medicine`, `sister` | The sister was brought to the house very ill, and they left soon after |
| `medicine`, `neighbor` | The neighbor was the sick one, is just well enough to walk over, and feels guilty |
| `rescue`, `sister` | A worn-out survivor delivered the sister's letter, and they packed that night |
| `fleeing`, `stranger` | A stranger was watching the house and later came asking where they had gone |
| `meeting`, `stranger` | A stranger with a truck talked to them outside and did most of the talking |

**4. `travel_diary`** (missing person): confirms the reason and the person involved in their own words, describes searching around town, and ends with them deciding on one last place, which it doesn't name.

**5. `official_doc`** (optional): supports the reason.

| Reason | Document |
|---|---|
| `medicine` | Clinic record showing the medicine had run out |
| `rescue` | Missing person report for the sister |
| `fleeing` | Police report about a stranger following people |
| `meeting` | Official warning about strangers offering safe places |

**6. `final_map`** (annotated map): names the final place and why it was chosen. It shows where they are heading, not that they have arrived.

| Reason | `prison` | `bunker` |
|---|---|---|
| `medicine` | It has an infirmary | It should have medical stores |
| `rescue` | The group holding the sister is there | The group holding the sister is there |
| `fleeing` | Walls and locked gates | Hardly anyone knows about it |
| `meeting` | The stranger said their people had secured it | The stranger said their people had opened it up |

**7. `farewell_note`** (missing person, final scene): says what happened to them and settles the reason they left.

| Fate | What they say about themselves |
|---|---|
| `dead` | They are badly hurt, not bitten, and don't expect to last |
| `turned` | They have been bitten, know what comes next, and ask the player to end it |
| `moved_on` | They are all right, can't stay, and left supplies for the player. They don't say where they are going |

| Reason | How it is settled |
|---|---|
| `medicine` | They found the medicine and had already sent it back with someone they trusted |
| `rescue` | The sister had already escaped before they arrived, and is safe |
| `fleeing` | The stranger is no longer following them |
| `meeting` | Nobody was waiting; the promise was a lie |

#### Location Tag Requirements

- World must have locations tagged `residential` (for the start), with at least one container tagged `visible`.
- Destination locations must also have a container tagged `visible`.
- World must have at least one location tagged `institutional` (for official docs).
- World must have at least one location tagged `prison` or `bunker` (for the destination). The generator checks this in Step 2, because `required_location_tags` can't express "either".

#### Prompt Templates

Each `ClueSpec.prompt_template` is a string with `{placeholders}` that the AI text pipeline fills. Example for `sister_letter`:

```
Write a handwritten letter from {sister_name} to {player_implicit_recipient}.
The letter must:
- State why they left: {fact_reason}
- Mention that {missing_person_name} was last seen heading toward {next_location_name}
- Reference the date {departure_date} (use relative terms like "three days ago")
- Express worry but not certainty about danger
- Be 150-250 words
- Sound like a real person writing under stress
- NOT reveal what ultimately happened

Setting: post-apocalyptic Kentucky, zombie outbreak context.
Tone: worried, urgent, personal
```

`{fact_<slot_id>}` is replaced with the text of that fact. A template may only use facts its `ClueSpec` reveals. `{missing_relation}`, `{sister_relation}` and `{missing_pronouns}` come from the case's `terms`. `{next_location_name}` is the location in the clue's `points_to`; only clues that reveal `place` may name the destination.

### 5.4 Starter World: Rosewood (`worlds/rosewood.py`)

The first quest is set in and around Rosewood. **All coordinates below are unverified.** They come from a player guide for Build 42.19 (`pzfans.com/rosewood-survival-guide-project-zomboid-build-41-vs-build-42/`) and are only accurate to about 10 tiles. Each must be checked in game before it goes in the world file.

| Location | Approx. X, Y | Suggested tags | Use |
|---|---|---|---|
| Family house, in the gated residential area | 8020, 11530 (area) | `residential` | Start |
| Medical clinic | 8090, 11520 | `institutional`, `medical` | Clues |
| Police station | 8070, 11720 (another source says 8130, 11800) | `institutional`, `police` | Clues |
| Fire department | 8130, 11730 | `institutional` | Clues |
| Church | 8020, 11570 | `community` | Clues |
| School | 8330, 11600 | `institutional`, `community` | Clues |
| Kentucky State Prison, west of town | 7683, 11877 | `prison` | Possible destination |
| Cold War Bunker, March Ridge | 9920, 12648 | `bunker` | Possible destination, about 2,200 tiles from the family house |

For each location, the in-game check records the exact X, Y and level of a square inside the building, which container types it has, and a spot in plain sight for delivered clues (start and destinations only).

The prison is full of zombies, so its final scene should be near the edge, such as a gatehouse or visitor area, if the in-game check finds a suitable spot. It must be somewhere the missing person could believably have reached.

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
    required_facts: list[Fact] = field(default_factory=list)   # facts this clue reveals
    forbidden_facts: list[Fact] = field(default_factory=list)  # facts first revealed in a later beat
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
        required_facts: list[Fact],
        forbidden_facts: list[Fact],
    ) -> ValidationResult:
        """Validate that rendered text contains required facts
        and excludes forbidden ones.

        Uses keyword/phrase matching, not LLM re-evaluation.
        Returns pass/fail with specific errors.
        """
```

Both lists come from the case file through `RenderContext`, with placeholders in `keywords` already filled. Facts are never invented by the renderer.

#### Validation Rules

1. **Required fact presence**: Each required fact has a list of `keywords`. At least one keyword from each fact must appear in the rendered text (case-insensitive substring matching).
2. **Forbidden content absence**: None of a forbidden fact's `keywords` may appear, so they must be specific enough not to match innocent text.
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
        seal_solution: bool = True,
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
        6. Build gates, scenes and endings from the graph
        7. Set solution_encrypted from seal_solution
        8. Return assembled Campaign (sealing happens when it is
           written to disk, see section 10)
        """
```

### 7.3 Objective Generation

For each `StoryBeat`, create a `QuestObjective`:
- `objective_id`: `f"obj_{beat.beat_id}"`
- `text`: derived from the beat's label and description, e.g. "Search the neighborhood for clues about what happened"
- `node_id`: the previous beat's gate (shows the objective when that beat becomes active); empty for the first beat, which is active from the start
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
    "case": case_file_as_dict,       # graph.case.to_dict()
    "full_graph": graph_as_dict,     # complete quest graph
    "clue_order": ["node_1", ...],   # optimal discovery order
    "all_locations": {...},          # all locations with their clues
}
```

The case file and each clue's `reveals` belong only to the solution file. The adapter gets just what it needs to run the quest, such as `scenes`, and that is sealed (section 10).

---

## 8. Layer 6: Project Zomboid Lua Adapter

### 8.1 PZ Build 42 Modding Reference

#### Mod Structure
Build 42 only recognizes mods with a version folder. The mod folder contains `42/` (with `mod.info` and `media/`) and `common/`, which may be empty. See section 2 for the full layout. A top-level `media/` folder is the Build 41 layout and won't load. For local testing, the folder goes in `~/Zomboid/mods/ProceduralQuests/`.

**Sources**: the APIs below come from the unofficial Build 42 Javadocs (`codeberg.org/albion/PZ-JavaDocs`, branch `pages`) and from reading published Build 42 mods, mainly `github.com/LeArc6910/PZ-StoryEngine`. That repository has no license, so use it as a reference and don't copy its code. Nothing here has been tested in game by this project until Phase 0 is done.

#### Key PZ APIs

**Global Lua functions** (available in mod code):
- `getSquare(x, y, z) → IsoGridSquare` — look up a tile by absolute coordinates
- `getCell() → IsoCell` — the currently loaded cell
- `getWorld() → IsoWorld` — world-level access
- `getPlayer() → IsoPlayer` — the local player
- `instanceItem(fullType) → InventoryItem` — create an item instance, e.g. `"Base.Notebook"`

**Item spawning** (works at any time during play, if the square is loaded):
```lua
-- Into a container, on the server
local item = container:AddItem("Base.Notebook")      -- returns the InventoryItem
-- set name, text and ModData here, before telling clients
sendAddItemToContainer(container, item)              -- multiplayer sync, safe in single player

-- In plain sight on a square
local item = square:AddWorldInventoryItem("Base.Notebook", 0.5, 0.5, 0.0)
```

**Final scene**:
```lua
addZombiesInOutfit(x, y, z, count, outfit, femaleChance)   --> ArrayList<IsoZombie>
createRandomDeadBody(square, blood)                        --> IsoDeadBody
```
A newly spawned zombie has no usable inventory yet (seen by PZ-StoryEngine), so leave the note nearby instead of on the zombie.

**File reading**: `getFileReader(filename, createIfNull)` reads relative to `~/Zomboid/Lua/`. Only `ini`, `cfg`, `txt`, `log` and `json` files are allowed, and `..` is rejected.

**Kahlua limits**: the standard function `next` does not exist, and there are no bit operations. Strings are Java strings, not bytes. `%` on a negative number appears to give a negative result, unlike standard Lua, so keep the left side positive.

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
Events.EveryOneMinute.Add(function() ... end)            -- in-game minutes
Events.LoadGridsquare.Add(function(square) ... end)     -- each time a square loads; keep it fast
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

**Readable items (notes/books)**: the `Literature` class has these methods:
```lua
item:addPage(index, text)        -- set one page (first index, 0 or 1: check in Phase 0)
item:setCustomPages(map)         -- set all pages at once
item:setCanBeWrite(boolean)
item:setLockedBy(username)       -- probably stops others editing: check in Phase 0
```
The campaign stores pages in one string separated by `<PAGE>`. The adapter splits it and calls `addPage` for each page.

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
- `ARRIVAL_DISTANCE = 40` — how far away players must be for a delivery (section 8.4)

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
    -- 2. Default: ProceduralQuests/active_campaign.json (under ~/Zomboid/Lua/)
    -- Return the resolved path
end
```

**Campaign file location**: the player copies `campaign.json` to `~/Zomboid/Lua/ProceduralQuests/active_campaign.json`, which the mod reads with `getFileReader`. This keeps generated data out of the mod folder. For multiplayer, the server loads the campaign and sends clients only what they may see.

**JSON parsing**: PZ's Lua environment does not include a JSON parser by default. Bundle a minimal one (e.g. rxi/json.lua, MIT license, keep its notice) in `media/lua/shared/lib/json.lua`. It may need changes because Kahlua has no `next`.

**Sealed data**: the loader decodes sealed blobs with `PQ_Seal.lua` (section 10) and keeps the result in memory only. Never print it or store it in ModData.

**When to start**: start a campaign on a new save. In a save where locations were already looted, found clues would appear in containers the player has searched.

### 8.4 `PQ_ItemPlacer.lua` (Server)

**Purpose**: Place clues and the final scene at the right time. PZ only loads the map near players, so nothing can be placed all at once at game start. Each item waits for its area to load.

**When something is placed**

| | Allowed when |
|---|---|
| `found` clue | Its building is loaded. Place it as soon as possible, before a player can open the container |
| `delivered` clue | Its `appears_after` gate is satisfied, its square is loaded, and no player is within `PQ.ARRIVAL_DISTANCE` tiles |
| Final scene | Same as a delivered clue. Its farewell note is placed at the same time |

`PQ.ARRIVAL_DISTANCE` goes in `PQ_Constants.lua`. Start with 40 tiles and tune it in game: it must be shorter than the distance at which squares load, or nothing would ever be delivered.

```lua
PQ.ItemPlacer = {}

-- LoadGridsquare fires for every square, so only note that a pending
-- location has loaded. The real work happens in tryPlacePending().
function PQ.ItemPlacer.onLoadGridsquare(square) end

-- Called soon after a pending location loads, and every in-game minute.
function PQ.ItemPlacer.tryPlacePending()
    -- for each clue not yet in placed state:
    --   if canPlace(clue) and placeClue(clue) then record clue_id as placed
    -- then the same for each entry in campaign.scenes
end

function PQ.ItemPlacer.canPlace(clue)
    -- the table above; delivered clues also check
    -- PQ.StateManager.isGateSatisfied(clue.appears_after)
end

function PQ.ItemPlacer.placeClue(clue)
    -- 1. found:     container = findContainer(clue); item = container:AddItem(clue.item_type)
    --    delivered: item = square:AddWorldInventoryItem(clue.item_type, 0.5, 0.5, 0)
    -- 2. item:setName(clue.title); item:setCustomName(true)
    -- 3. split clue.content on <PAGE>, addPage for each page
    -- 4. ModData: PQ.UNIQUE_KEY_PREFIX .. "id" and .. "node"
    -- 5. found: sendAddItemToContainer(container, item)
    -- Returns true only if the item was created.
end

function PQ.ItemPlacer.findContainer(clue)
    -- Search the building at (x, y, level) for furniture matching
    -- clue.container_type. Pick deterministically: lowest y, then x.
    -- If none matches, use any container; if there is none, use the floor.
end

function PQ.ItemPlacer.placeScene(scene)
    -- "body":    createRandomDeadBody
    -- "hostile": addZombiesInOutfit with a count of 1
    -- "cache":   a bag or box with supplies
end
```

**Rules**
- Place each item exactly once. Placed IDs are kept in global ModData under `PQ.MODDATA_PLACED`, because squares load again every time a player returns.
- If a building is only partly loaded, wait and try again.
- `container:setExplored(true)` stops PZ from generating its normal loot in that container. Don't call it unless Phase 0 shows the clue is lost without it.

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
        globalModData.satisfiedGates = {}    -- gate node_id → true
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
    -- For each gate in campaign.gates, in order:
    --   count its clue_nodes that are in discoveredNodes
    --   satisfied if count >= required_count and every gate in
    --   requires_gates is already satisfied
    -- Going in order lets clues found early satisfy several gates at once.
    -- Newly satisfied gates may unlock objectives, markers, delivered
    -- clues and the final scene.
end

function PQ.StateManager.isGateSatisfied(gateId)
    return PQ.StateManager.getState().satisfiedGates[gateId] == true
end

function PQ.StateManager.checkEndings(state)
    -- For each entry in campaign.endings: complete when its requires_gates
    -- are all satisfied and a player is at its location. The first one wins. Checked every in-game minute.
end

function PQ.StateManager.updateObjectives(state)
    -- For each objective in the campaign:
    --   If node_id is empty or that gate is satisfied, make it active
    --   If the completed_by_node gate is satisfied, mark it complete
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
    -- Symbols on the world map (seen in PZ-StoryEngine). map is the open
    -- world map, e.g. ISWorldMap_instance:
    --   local api = map.mapAPI:getSymbolsAPIv2()
    --   local s = api:addTexture(symbolId, marker.x, marker.y)
    -- Symbols are saved with the map, so clear old ones first with
    -- api:removeSymbolByIndex(i).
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

    -- 3. Start placing items as areas load (server side only)
    if isServer() or not isClient() then
        Events.LoadGridsquare.Add(PQ.ItemPlacer.onLoadGridsquare)
        Events.EveryOneMinute.Add(PQ.ItemPlacer.tryPlacePending)
        PQ.ItemPlacer.tryPlacePending()  -- squares already loaded around the player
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

`OnGameStart` may not fire on a dedicated server; use the server start event there. `-- TODO(verify-api)`

---

## 9. Campaign JSON Schema

The campaign JSON file is the contract between the Python engine and the Lua adapter.

**On disk**, only the campaign's identity and the gate rules are readable. Everything else is sealed (section 10):

```json
{
  "format_version": 1,
  "metadata": { "...": "as below; title and description must be spoiler-free" },
  "gates": [ { "...": "as below; node IDs only" } ],
  "sealed": {
    "clues": ["one blob per clue"],
    "objectives": ["one blob per objective"],
    "markers": ["one blob per marker"],
    "characters": "blob",
    "scenes": ["one blob per scene"],
    "endings": ["one blob per ending"]
  }
}
```

The solution is never in this file. Both sides must reject a `format_version` they don't know. `gates` must be listed so that each gate comes after the ones it requires.

**After unsealing**, the data has this schema. It is also what `Campaign.to_dict()` returns:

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
      "level": "integer — PZ z-level (0=ground)",
      "arrival": "string — 'found' or 'delivered'",
      "appears_after": "string — gate node ID for delivered clues, otherwise empty",
      "container_type": "string — from ContainerType enum"
    }
  ],
  "gates": [
    {
      "node_id": "string — gate node ID",
      "clue_nodes": ["string — clue node IDs that count"],
      "required_count": "integer — how many are needed",
      "requires_gates": ["string — gates that must be satisfied first, empty for the first"]
    }
  ],
  "scenes": [
    {
      "scene_id": "string",
      "kind": "string — 'body', 'hostile' or 'cache'",
      "x": "integer",
      "y": "integer",
      "level": "integer",
      "appears_after": "string — gate node ID"
    }
  ],
  "endings": [
    {
      "node_id": "string",
      "kind": "string — 'reach_location'",
      "requires_gates": ["string — gate node ID"],
      "x": "integer",
      "y": "integer",
      "level": "integer"
    }
  ],
  "objectives": [
    {
      "objective_id": "string",
      "text": "string — player-visible text",
      "node_id": "string — shows when this gate is satisfied, empty=from the start",
      "completed_by_node": "string — marks complete when this gate is satisfied",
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

The player is also the developer, and most clues are in the world from day one. Opening a data file must not give the story away.

### 10.2 What sealing does and doesn't do

Sealing scrambles data so it can't be read by opening the file. **It is not encryption**: the mod has to contain the decoder, so a determined person can always recover the story. That's acceptable for the goal. It uses only the standard library, so it needs no extra dependency.

**Files**
1. `campaign.json`: readable metadata and gates, sealed everything else (section 9).
2. `campaign_solution.enc`: the sealed solution (section 7.5). The mod never reads it.

### 10.3 Format

Each blob is sealed on its own, so the mod can decode only what it needs. Every step uses whole numbers below 2^53, with no bit operations, because the Lua side has only doubles.

1. **Plaintext**: JSON with `ensure_ascii=True`, `sort_keys=True` and `separators=(",", ":")`. The result is pure ASCII.
2. **Label**: `campaign_id + ":" + path`, where `path` is e.g. `clues:0`, `characters` or `solution`. List indexes start at 0.
3. **Starting state**: `h = 7`, then for each ASCII byte `b` of the label, `h = (h * 31 + b) % 2147483647`. If the result is 0, use 1.
4. **Scramble**: for each plaintext byte `p`, set `h = (h * 16807) % 2147483647`, then output `(p + h % 256) % 256`.
5. **Encode**: two lowercase hex digits per output byte.

To unseal, repeat steps 2 and 3 and use `(c + 256 - h % 256) % 256`. The `+ 256` matters in Lua: Kahlua's `%` appears to keep the sign of a negative number. `campaign_id` must be ASCII.

```python
class SpoilerProtection:
    @staticmethod
    def seal(data: object, campaign_id: str, path: str) -> str: ...

    @staticmethod
    def unseal(blob: str, campaign_id: str, path: str) -> object: ...

    @staticmethod
    def seal_campaign(campaign: Campaign) -> dict:
        """Return the on-disk form of campaign.json."""

    @staticmethod
    def unseal_campaign(data: dict) -> Campaign: ...
```

`PQ_Seal.lua` implements `PQ.Seal.unseal(blob, campaignId, path)`, which returns the decoded JSON text. A fixed example (label, plaintext and blob) is kept in the Python tests and checked in game in Phase 0, so both sides are known to agree.

**Other leaks to avoid**
- File names, logs, error messages and CLI output must not contain clue text, the fate or later locations.
- The AI text cache holds readable text. It is already in `.gitignore`; warn about it in the README.
- ModData stores IDs only, never clue text apart from what is on the placed items.

---

## 11. CLI Interface

### 11.1 Module: `cli.py`

```
Usage:
    python cli.py generate --seed SEED --world WORLD_MODULE --story STORY_MODULE [--output DIR]
    python cli.py generate --seed SEED --world WORLD_MODULE --story STORY_MODULE --no-ai [--output DIR]
    python cli.py validate --campaign CAMPAIGN_JSON
    python cli.py decrypt --campaign-dir DIR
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
7. Write the sealed `campaign.json` and `campaign_solution.enc` to the output directory.
8. Print summary: number of clues, locations, objectives, seed, campaign ID.

#### `validate`
1. Load campaign JSON.
2. Check all required fields are present.
3. Check coordinate consistency.
4. Check all node references are valid.
5. Print pass/fail with details.

#### `decrypt`
1. Warn that this reveals the whole story and ask for confirmation.
2. Unseal and print the solution.

#### `info`
1. Load campaign JSON.
2. Print metadata, clue count and number of stages. Don't print objectives, locations or characters, which are sealed.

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
| `test_case_reproducible` | Same seed → identical case file |
| `test_case_varies` | A range of seeds produces more than one case |
| `test_case_respects_requires` | No generated case breaks an option's `requires` |
| `test_no_valid_case` | `GenerationError` when no combination fits the world |
| `test_destination_matches_case` | The destination has the tags of the chosen destination option |
| `test_every_fact_revealed` | Every fact is revealed by at least one clue |
| `test_sites_respected` | `START` and `DESTINATION` clues are placed there; no `ANYWHERE` clue is |
| `test_delivered_in_visible_container` | Delivered clues are only in containers tagged `visible` |
| `test_gates_chained` | Every beat has a gate, and each gate after the first depends on the previous one |
| `test_only_place_clue_names_destination` | Only clues revealing the destination slot point to the destination |
| `test_all_reveals_true` | Every `FactReveal.is_true` is `True` in v1 |

Case file model tests (validation rules from section 3.5 and a lossless `to_dict`/`from_dict` round trip) go in `test_models.py`.

### 12.3 Story Module Tests (`engine/tests/test_story_modules.py`)

| Test | Description |
|---|---|
| `test_missing_family_module_validates` | Module definition passes `StoryModule.validate()` |
| `test_missing_family_has_all_beats` | 4 beats in correct order |
| `test_missing_family_required_clues` | All required ClueSpecs present |
| `test_missing_family_location_requirements` | `required_location_tags` are set |
| `test_missing_family_prompt_templates` | All required ClueSpecs have non-empty `prompt_template` |
| `test_generate_with_missing_family` | Full generation succeeds with a compatible world |
| `test_missing_family_all_fates` | All three fates occur across a range of seeds |
| `test_missing_family_case_count` | Exactly 180 valid cases with both destinations, 90 with one |
| `test_missing_family_names_match_relationship` | The missing person's name comes from the list for their relationship |
| `test_missing_family_terms_filled` | Every placeholder in facts and templates can be filled for every valid case |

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
| `test_seal_roundtrip` | Any JSON data, including non-ASCII text, unseals to the same value |
| `test_seal_fixed_example` | The fixed example used by the Lua check gives exactly the expected blob |
| `test_no_readable_spoilers` | The written `campaign.json` contains no clue text, location name, character name or fate |
| `test_campaign_without_solution` | The solution, case file and `reveals` are absent from `campaign.json`, even after unsealing |
| `test_gates_exported` | Every `GateNode` is exported with its clues, count and previous gate |
| `test_final_scene_matches_fate` | There is one scene and its `kind` matches the case's fate |

### 12.6 Integration Test

A full end-to-end test using the `--no-ai` flag:
1. Load the Rosewood starter world.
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
Phase 0 answers the first group. Until then, mark uses with `-- TODO(verify-api)`.

- **Readable text**: `Literature` has `addPage` and `setCustomPages`, but the first page index, whether the text shows in the reading window, and how to stop editing are unconfirmed. Fallback: store the text in ModData and add our own reading window.
- **Placement timing**: whether a found clue can always be placed before a player opens the container, and whether normal loot is still generated there.
- **Non-ASCII text**: whether `\u` escapes decode to the right characters in game. Kahlua strings are Java strings, so a parser that builds UTF-8 bytes will show wrong characters.
- **Map marker API**: the world map symbols API is used by a published mod, but not yet tried here.
- **Container identification**: Mapping abstract `container_id` values to specific furniture containers on a tile needs a table from our `ContainerType` values to PZ's container type names. v1 searches the building for a matching type (section 8.4).

#### Phase 0 results so far (Build 42.22, single player)

| Step | Result |
|---|---|
| 1. Mod layout | Works: both mods load |
| 2. Readable notebook | **Text not shown.** `addPage` starts at 1 and `seePage` returns both pages right after placing, but the game's window opens blank with `setLockedBy`. With `setCanBeWrite(false)` the item acts like a novel, with no text. Neither kind could be edited. The cause and the fallback (our own window, text in ModData) are being tested |
| 3. Normal loot | Works. In all five containers checked the notebook sat next to the normal loot, and a sixth, unexplored freezer got its loot when opened. Most containers already have their loot and report `isExplored() = true` before the player opens them, so `isExplored()` does not mean a player has searched there |
| 4. Delivered note | Works. Placed once, from 52 tiles away, and still exactly one after saving and loading. `LoadGridsquare` fires for the square on load. The square never unloaded during the walk, so `ARRIVAL_DISTANCE = 40` is short enough |
| 5. Read and unseal | Reading the file works. Unsealing failed because of how `%` treats negative numbers; fixed, to be retested |
| 6. Scene | Body created and map symbol added. Zombie not tried yet |
| Non-ASCII text | `string.char` accepts codes above 255, and `seePage` returns the right characters. Display in a reading window not yet seen |

### 13.3 Open Design Decisions
- **Multiplayer support**: The architecture supports it (client/server split, ModData sync, sendCommand), but testing and edge cases (what happens when two players find the same clue simultaneously?) are deferred.
- **Multiple simultaneous campaigns**: Not supported in v1. One active campaign at a time.
- **Campaign loading UX**: How the player selects and activates a campaign in-game. For v1: the file is copied by hand (section 8.3). For v2: in-game menu.
- **Ending mechanics**: decided for v1. The ending triggers when the last gate is satisfied (the farewell note is found) and a player is at the destination.
- **Where the story starts**: decided for v1. The start is a fixed family house from the world definition, not the player's spawn point. Its map marker is visible from the beginning, so it works with any spawn. "Home" in clue text and objectives means this house.
- **Starting the player at the family house** (later, Phase 5): two published Build 42 mods, WorldQuest and WarehouseOperator, move a new character in `Events.OnNewGame`; WorldQuest uses `player:teleportTo(x, y, z)`. Not tested here. `OnNewGame` also fires for a new character made after a death, so decide whether that character should start there too. Make it an option, so players can keep their normal spawn.
- **Dying mid-quest**: proposed, not confirmed: the next character carries on with the same quest, since progress is saved with the world. Confirm before Phase 4.
- **Stash contents**: which supplies the `CACHE` scene contains. Decide in Phase 4.
- **AI model**: the default model in section 6.2 is out of date. Choose a current one before Phase 3.
- **Location survey**: proposed, not confirmed: the Phase 0 test mod gets a key that logs the player's position and nearby containers, for checking the Rosewood locations (section 5.4). Exact coordinates are needed before Phase 4; Phase 1 can use the approximate ones.
- **Final scene spots**: the exact places in the prison and the bunker are chosen during the in-game check (section 5.4).

---

## 14. Implementation Order

This is the recommended build sequence. Each phase should be code-complete and tested before moving to the next.

### Phase 0: In-Game Feasibility Test
The whole mod depends on a few PZ features that can only be checked in game, so they are tested before anything is built on them. The agent writes a small test mod; the user runs it in Build 42 and reports what happens.

1. Move the mod files to the Build 42 layout (section 2) and check that the mod appears in the mod list
2. Place one readable two-page notebook in a container near the player during play, and read it
3. Confirm that the container still gets its normal loot
4. Leave a note in plain sight only after the player has walked away, and confirm it appears once and survives saving and loading
5. Read a file from `~/Zomboid/Lua/` and unseal the fixed example from section 10.3
6. Spawn one zombie and one body, and add one map symbol

**Exit criteria**: steps 1-4 work, or the spec has been changed to a fallback that does. Results for all steps are recorded in section 13.2.

### Phase 1: Core Generator (no AI, no PZ)
1. Fix `datetime.utcnow()` bug in `campaign.py`
2. Implement the case file model in `engine/models/case.py`, add the supporting fields to the existing models (sections 3.5 and 3.6), and write their tests
3. Implement `QuestGenerator` in `engine/generators/quest_generator.py`
4. Implement `StoryModuleBase` in `engine/story_modules/base.py`
5. Implement `MissingFamilyModule` in `engine/story_modules/missing_family.py`
6. Create `rosewood.py` world definition in `worlds/`
7. Write generator tests
8. Write story module tests

**Exit criteria**: `QuestGenerator.generate()` produces a valid QuestGraph for the Missing Family module with the Rosewood starter world. All generator and module tests pass. Seed reproducibility confirmed.

### Phase 2: Campaign Export (no AI)
1. Implement `CampaignExporter` in `engine/exporters/campaign_exporter.py`
2. Add the new campaign fields (section 3.4) and implement `SpoilerProtection` in `engine/crypto/spoiler.py`
3. Implement CLI (`cli.py`) with `generate --no-ai`, `validate`, `info`, `decrypt`
4. Write exporter tests

**Exit criteria**: `python cli.py generate --no-ai --seed 42 --world worlds.rosewood --story missing_family` produces a valid `campaign.json` with placeholder text. JSON validates against the schema. Full integration test passes.

### Phase 3: AI Text Pipeline
1. Implement `ClueRenderer` in `engine/ai_text/renderer.py`
2. Implement `FactValidator` in `engine/ai_text/validator.py`
3. Implement `TextCache` in `engine/ai_text/cache.py`
4. Write prompt templates for all MissingFamily ClueSpecs
5. Write AI text tests
6. Update CLI to support generation with AI

**Exit criteria**: `python cli.py generate --seed 42 --world worlds.rosewood --story missing_family` produces a campaign with AI-generated clue text that passes fact validation. Cached text is reused on re-runs.

### Phase 4: PZ Lua Adapter (Proof of Concept)
1. Bundle JSON parser library and implement `PQ_Seal.lua`
2. Implement `PQ_CampaignLoader.lua`
3. Implement `PQ_ItemPlacer.lua`, including placement as areas load, delivered clues and the final scene
4. Implement `PQ_StateManager.lua`
5. Implement `PQ_Discovery.lua`
6. Implement `PQ_QuestLog.lua` (minimal: console output)
7. Implement `PQ_MapMarkers.lua` (if Phase 0 confirmed the API)
8. Implement command routing (`PQ_ServerCommands.lua`, `PQ_ClientCommands.lua`)
9. Write initialization sequence
10. Test in PZ Build 42

**Exit criteria**: A generated campaign can be loaded in PZ. Clue items appear at the correct locations with readable text. Picking up a clue updates quest state. Quest can be played through from start to ending.

### Phase 5: Polish and Integration
1. In-game campaign selection menu
2. Proper quest log UI (ISPanel)
3. Sound/visual feedback on clue discovery
4. Option to start the player at the family house (section 13.3)
5. Multiplayer testing
6. Additional story modules

---

*End of specification.*
