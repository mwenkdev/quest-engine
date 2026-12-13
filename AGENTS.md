# AGENTS.md

Instructions for AI coding agents working in this repository.

## Start here

- **`ENGINEERING_SPEC.md` is the source of truth.** It defines every module,
  class, method signature, algorithm, the campaign JSON schema and the build
  order. Read the section for the layer you're working on before writing
  code. If the code and the spec disagree, stop and ask; don't silently
  pick one.
- **Follow the phases in spec section 14, in order.** Each phase must be
  finished and tested, and must meet its exit criteria, before the next one
  starts. Today the repo is at the start of Phase 0: only `engine/models/` and
  `pz-mod/.../PQ_Constants.lua` exist.
- Check section 13 (known issues and open questions) before working near any
  of the items it lists.

## Setup and commands

Python 3.10 or newer. Use `python3`, because `python` may not exist.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"      # add ,ai for the Anthropic SDK (Phase 3)
python3 -m pytest            # must pass before every commit
python3 -m pytest --cov=engine
```

## Architecture rules (don't break these)

1. **Determinism.** The same seed, world, story module and engine version must
   give the same `QuestGraph`. Use a local `random.Random(seed)` instance,
   never the global `random` module, the current time, `uuid4()` or set
   iteration order. Every new generator feature needs a test that proves
   reproducibility.
2. **Separate layers.** Nothing under `engine/` may know about Project Zomboid,
   and the Lua mod knows nothing about generation. The campaign JSON (spec
   section 9) is the only contract between them. If you change the schema,
   update the spec, the exporter and the Lua loader together.
3. **The LLM renders, it doesn't decide.** The AI text pipeline only turns
   facts the engine has already fixed into prose. It never chooses structure,
   placement or the solution. Rendered text must pass `FactValidator` and be
   cached. Tests must never make real API calls; mock the client.
4. **Spoiler protection.** Keep readable solution data out of `campaign.json` and
   out of anything printed to the player, including CLI output such as `info`.
   What the mod needs to run the story is sealed (spec section 10).
   Never commit generated campaigns, keys or `.enc` files (they're already
   in `.gitignore`).
5. **No runtime dependencies** for the core engine. The only optional extra is
   `anthropic`, under `[project.optional-dependencies].ai`. Ask before adding
   any other dependency.

## Code conventions

### Python
- Models are `@dataclass`es with `from __future__ import annotations`. Enums
  subclass `(str, Enum)` so they serialize cleanly to JSON.
- Models in `engine/models/` are canonical and tested. Extend them; don't
  reshape them. Keep `to_dict`/`from_dict` round-trips lossless and tested.
- Type-hint public APIs and give every module a docstring. Match the class and
  method names in the spec exactly.
- Raise the exception types the spec defines (section 4.4) rather than generic
  `Exception`.
- Tests go in `engine/tests/test_<area>.py` and use pytest. The spec section
  12 lists the tests each phase needs.

### Lua (Project Zomboid Build 42)
- Everything lives under the global `PQ` table (`PQ = PQ or {}`). Files are
  prefixed `PQ_`. Constants belong in `shared/PQ_Constants.lua`; don't
  hard-code magic strings elsewhere.
- Respect the `shared/`, `server/` and `client/` split. State changes happen on
  the server and are synced through ModData and `sendServerCommand` /
  `sendClientCommand`.
- Several PZ APIs are unconfirmed (spec 13.2). Don't invent API calls. Mark
  any guesses with `-- TODO(verify-api):` and describe them in your summary.
  Lua code can't be tested here, so say clearly that it hasn't been tested
  in-game.

## License headers

The project is licensed under MPL 2.0. Every new source file must start with
the notice:

```python
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
```

In Lua, use `--` instead of `#`. Put it above the module docstring or the
header comment.

## Workflow

- Keep changes focused on one phase step at a time. Update the ✅ / TO BUILD
  markers in `ENGINEERING_SPEC.md` section 2 when you finish a module.
- Commit only when asked. Don't commit to `main` without permission.
- Report test results honestly. If something is stubbed, skipped or
  unverified, say so.
