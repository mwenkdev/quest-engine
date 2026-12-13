-- This Source Code Form is subject to the terms of the Mozilla Public
-- License, v. 2.0. If a copy of the MPL was not distributed with this
-- file, You can obtain one at https://mozilla.org/MPL/2.0/.

--[[
    ProceduralQuests - Seal
    Decodes sealed campaign data (ENGINEERING_SPEC.md section 10.3).

    Every step uses whole numbers below 2^53 and no bit operations, because
    Kahlua only has doubles. Never print or save what this returns: it is
    the story.
]]

PQ = PQ or {}
PQ.Seal = {}

local MODULUS = 2147483647
local MULTIPLIER = 16807

local function startingState(label)
    local h = 7
    for i = 1, #label do
        h = (h * 31 + string.byte(label, i)) % MODULUS
    end
    if h == 0 then h = 1 end
    return h
end

-- Returns the decoded JSON text, or nil if blob is not valid hex.
function PQ.Seal.unseal(blob, campaignId, path)
    if #blob % 2 ~= 0 then return nil end
    local h = startingState(campaignId .. ":" .. path)
    local out = {}
    for i = 1, #blob, 2 do
        local c = tonumber(string.sub(blob, i, i + 1), 16)
        if not c then return nil end
        h = (h * MULTIPLIER) % MODULUS
        -- Add 256 first: Kahlua's % appears to keep the sign of a negative number.
        out[#out + 1] = string.char((c + 256 - h % 256) % 256)
    end
    return table.concat(out)
end
