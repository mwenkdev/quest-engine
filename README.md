# Procedural Quest Engine

A seeded, procedural narrative engine that generates playable mysteries, with a
**Project Zomboid (Build 42)** mod as its first game adapter.

You generate a new adventure without knowing its solution, then discover the
story by exploring the game world: finding notes, journals and other clues
that the engine has placed for you.

> **Status: early development (v0.1.0).** The data models and their tests are
> done, and the PZ mod skeleton exists. The generator, story modules, AI text
> pipeline, exporter, CLI and most of the Lua adapter have not been built yet.
> See [`ENGINEERING_SPEC.md`](ENGINEERING_SPEC.md) for the full design and
> implementation plan.

## How it works

```
World definition + StoryModule + random seed
        │
        ▼
Quest Graph Generator   (Python, deterministic: picks locations, places clues, builds a DAG, checks it can be solved)
        │
        ▼
AI Text Pipeline        (Python, offline batch: writes clue prose, checks facts, caches results)
        │
        ▼
Campaign Exporter       (Python: builds campaign.json and scrambles the spoiler data)
        │
        ▼
PZ Lua Adapter          (in game: places items, tracks discovery, shows objectives and map markers)
```

Design principles:

- **Deterministic.** The same seed, world, story module and engine version
  always give the same quest graph. LLM output is cached, not regenerated.
- **Separate layers.** The engine knows nothing about Project Zomboid, and the
  mod knows nothing about quest generation. The campaign JSON is the only
  contract between them.
- **The LLM renders, it doesn't decide.** The LLM only writes prose for facts
  the engine has already fixed. It never picks quest structure, clue placement
  or the solution.
- **Spoiler protection.** The player is often also the developer, so the
  solution data is kept separate, and story data is scrambled so you can't
  spoil it by opening a file.

## Repository layout

```
engine/
  models/          World, QuestGraph, StoryModule and Campaign data models (done)
  generators/      Seeded quest graph generation (planned)
  story_modules/   Mystery templates, e.g. "Missing Family Member" (planned)
  ai_text/         LLM clue rendering, fact validation, caching (planned)
  exporters/       Campaign JSON export (planned)
  tests/           pytest suite
pz-mod/            Project Zomboid Build 42 mod (id: ProceduralQuests)
pz-test-mod/       Phase 0 in-game feasibility test (see its README)
ENGINEERING_SPEC.md
```

## Getting started

Requires Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"        # add ",ai" to also install the Anthropic SDK for the text pipeline
pytest
```

The engine itself has no runtime dependencies. The optional `ai` extra adds
the `anthropic` package, which the AI text pipeline will use.

### Planned CLI

Once built, campaigns will be generated with commands like these (see section
11 of the spec):

```bash
python cli.py generate --seed 42 --world worlds.rosewood --story missing_family [--no-ai] [--output DIR]
python cli.py validate --campaign campaigns/campaign.json
python cli.py info     --campaign campaigns/campaign.json
python cli.py decrypt  --campaign-dir campaigns/
```

## Project Zomboid mod

The `pz-mod/` folder is a Build 42 mod (`ProceduralQuests`). It will load a
generated `campaign.json`, place clue items at world coordinates, track what
the player has found, save progress through ModData, and show a quest log and
map markers. Only the shared constants and
the sealed-data decoder exist so far.

## Contributing

The roadmap and the order of implementation are in section 14 of
[`ENGINEERING_SPEC.md`](ENGINEERING_SPEC.md). Please run `pytest` before you
open a pull request.

## License

This project is licensed under the [Mozilla Public License 2.0](LICENSE).
