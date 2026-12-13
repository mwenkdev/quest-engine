-- This Source Code Form is subject to the terms of the Mozilla Public
-- License, v. 2.0. If a copy of the MPL was not distributed with this
-- file, You can obtain one at https://mozilla.org/MPL/2.0/.

--[[
    ProceduralQuests Phase 0 test - menu and map
    Adds a "PQ Test" entry to the right-click menu. The steps themselves are
    in server/PQ_TestWorld.lua, apart from the map symbol.
]]

PQ = PQ or {}
PQ.Test = PQ.Test or {}

local Test = PQ.Test

function Test.addMapSymbol()
    local map = ISWorldMap_instance
    if not map or not map.mapAPI then
        Test.report("Open the map once, close it, then try again")
        return
    end
    local player = getPlayer()
    local api = map.mapAPI:getSymbolsAPIv2()
    local before = api:getSymbolCount()
    local symbol = api:addTexture("Exclamation", player:getX(), player:getY())
    symbol:setRGBA(0.9, 0.1, 0.1, 1.0)
    symbol:setAnchor(0.5, 0.5)
    symbol:setScale(ISMap.SCALE)
    Test.report("Map symbols: " .. before .. " before, " .. api:getSymbolCount() .. " after")
end

-- Functions are looked up by name when clicked, because client files load
-- before server files.
local STEPS = {
    { "2. Place notebooks in containers", "placeNotebooks" },
    { "3. Check containers", "checkContainers" },
    { "4a. Deliver a note to this spot", "armDelivery" },
    { "4b. Check delivered note", "checkDelivery" },
    { "5. Read and unseal the example", "unsealExample" },
    { "6a. Spawn a body", "spawnBody" },
    { "6b. Spawn a ZOMBIE (farmer)", "spawnZombie" },
    { "6c. Add a map symbol here", "addMapSymbol" },
    { "7a. Give me notebooks A, B and C", "giveNotebooks" },
    { "7b. Log the notebooks I carry", "logNotebooks" },
}

Events.OnFillWorldObjectContextMenu.Add(function(playerNum, context, worldobjects, test)
    if test or isClient() then return end
    local option = context:addOption("PQ Test", worldobjects, nil)
    local menu = ISContextMenu:getNew(context)
    context:addSubMenu(option, menu)
    for i = 1, #STEPS do
        local label, name = STEPS[i][1], STEPS[i][2]
        menu:addOption(label, worldobjects, function()
            if not PQ.Seal then
                getPlayer():Say("Enable the ProceduralQuests mod too")
                return
            end
            Test.run(label, Test[name])
        end)
    end
end)
