-- This Source Code Form is subject to the terms of the Mozilla Public
-- License, v. 2.0. If a copy of the MPL was not distributed with this
-- file, You can obtain one at https://mozilla.org/MPL/2.0/.

--[[
    ProceduralQuests - Shared Constants
    Values used by both client and server code.
]]

PQ = PQ or {}

PQ.MOD_ID = "ProceduralQuests"
PQ.MOD_VERSION = "0.1.0"

-- ModData keys
PQ.MODDATA_KEY = "PQ_QuestState"
PQ.MODDATA_PLACED = "PQ_PlacedItems"

-- Quest states
PQ.STATE_NOT_STARTED = 0
PQ.STATE_ACTIVE = 1
PQ.STATE_COMPLETED = 2
PQ.STATE_FAILED = 3

-- Item placement
PQ.UNIQUE_KEY_PREFIX = "PQ_Clue_"
PQ.PAGE_DELIMITER = "PAGE"  -- matches PZ's native page break
PQ.MAX_PAGES = 20
PQ.MAX_CHARS_PER_PAGE = 16384

-- Delivered clues only appear when no player is within this many tiles.
-- Must be shorter than the distance at which squares load. Tune in game.
PQ.ARRIVAL_DISTANCE = 40
