-- This Source Code Form is subject to the terms of the Mozilla Public
-- License, v. 2.0. If a copy of the MPL was not distributed with this
-- file, You can obtain one at https://mozilla.org/MPL/2.0/.

--[[
    ProceduralQuests Phase 0 test - world side
    Checks the PZ features the mod depends on (ENGINEERING_SPEC.md section 14,
    Phase 0). Single player only. Results go to ~/Zomboid/Lua/PQTest/results.txt.
]]

PQ = PQ or {}
PQ.Test = PQ.Test or {}

local Test = PQ.Test

Test.STATE_KEY = "PQ_TestState"      -- global ModData
Test.ITEM_KEY = "PQ_Test_id"         -- ModData on the items we place
Test.PAGES_KEY = "PQ_Test_pages"     -- ModData: our own copy of the text
Test.RESULTS_FILE = "PQTest/results.txt"
Test.SEAL_FILE = "PQTest/seal_example.json"
Test.ITEM_TYPE = "Base.Notebook"
Test.SEARCH_RADIUS = 15
Test.MAX_CONTAINERS = 5              -- one container can be empty by chance

-- ------------------------------------------------------------------ helpers

function Test.log(text)
    print("[PQTest] " .. text)
    local writer = getFileWriter(Test.RESULTS_FILE, true, true)
    if writer then
        writer:writeln(text)
        writer:close()
    end
end

-- Log, and show a short version above the player's head.
function Test.report(text)
    Test.log(text)
    local player = getPlayer()
    if player then player:Say(text) end
end

-- Run one step so that an error is written to the results file.
function Test.run(name, fn)
    Test.log("--- " .. name)
    local ok, err = pcall(fn)
    if not ok then Test.report("ERROR in " .. name .. ": " .. tostring(err)) end
end

local function state()
    return ModData.getOrCreate(Test.STATE_KEY)
end

local function playerTile()
    local p = getPlayer()
    return math.floor(p:getX()), math.floor(p:getY()), math.floor(p:getZ())
end

local function distanceTo(x, y)
    local p = getPlayer()
    local dx, dy = p:getX() - x, p:getY() - y
    return math.sqrt(dx * dx + dy * dy)
end

local function where(x, y, z)
    return tostring(x) .. "," .. tostring(y) .. "," .. tostring(z)
end

-- Turn \uXXXX into characters. Kahlua strings are Java strings, so
-- string.char should accept codes above 255. TODO(verify-api)
local function decodeEscapes(text)
    return (string.gsub(text, "\\u(%x%x%x%x)", function(hex)
        return string.char(tonumber(hex, 16))
    end))
end

local function samplePages()
    return {
        "PAGE ONE. This should be the first page.\nThis should be on a second line.",
        "PAGE TWO. This should be the second and last page.\n"
            .. decodeEscapes("Accents: caf\\u00e9. Quotes: \\u201cit\\u2019s\\u201d. Dash: \\u2014."),
    }
end

-- The text is stored twice: as the game's own pages, which its window has
-- shown as blank, and in ModData for our window (client/PQ_TestReader.lua).
local function writePages(item, title, pages, keepPageCount)
    item:setName(title)
    item:setCustomName(true)
    item:getModData()[Test.PAGES_KEY] = pages
    if not keepPageCount then
        item:setPageToWrite(#pages)  -- TODO(verify-api): probably the page count
    end
    for i = 1, #pages do
        item:addPage(i, pages[i])    -- TODO(verify-api): first index 0 or 1
    end
end

-- ------------------------------------------- steps 2 and 3: notebooks in loot

local function addNotebook(container, number)
    local before = container:getItems():size()
    local explored = container:isExplored()
    local item = container:AddItem(Test.ITEM_TYPE)
    if not item then return nil end

    -- Two ways of stopping the player from editing, to see which one works
    -- and still lets the text be read. TODO(verify-api)
    local locked = number % 2 == 1
    local title = "PQ Test " .. number .. (locked and " (locked)" or " (no write)")
    writePages(item, title, samplePages())
    if locked then
        item:setLockedBy(PQ.MOD_ID)
    else
        item:setCanBeWrite(false)
    end
    item:getModData()[Test.ITEM_KEY] = "notebook" .. number
    sendAddItemToContainer(container, item)

    if number == 1 then
        for i = 0, 3 do
            Test.log("seePage(" .. i .. ") = " .. tostring(item:seePage(i)))
        end
    end
    return { before = before, explored = explored, title = title }
end

function Test.placeNotebooks()
    local px, py, pz = playerTile()
    local here = getSquare(px, py, pz)
    local building = here and here:getBuilding()
    if not building then
        Test.report("Go inside a building first")
        return
    end
    local found = {}
    for x = px - Test.SEARCH_RADIUS, px + Test.SEARCH_RADIUS do
        for y = py - Test.SEARCH_RADIUS, py + Test.SEARCH_RADIUS do
            local square = getSquare(x, y, pz)
            if square and square:getBuilding() == building then
                local objects = square:getObjects()
                for i = 0, objects:size() - 1 do
                    local object = objects:get(i)
                    for c = 0, object:getContainerCount() - 1 do
                        local container = object:getContainerByIndex(c)
                        -- Most containers are already "explored" with their
                        -- loot in place before the player opens them, so
                        -- include both kinds. The log says which is which.
                        found[#found + 1] = {
                            container = container, x = x, y = y, z = pz,
                            objectIndex = i, containerIndex = c,
                            distance = distanceTo(x, y),
                        }
                    end
                end
            end
        end
    end
    table.sort(found, function(a, b) return a.distance < b.distance end)

    local placed = {}
    for i = 1, math.min(#found, Test.MAX_CONTAINERS) do
        local f = found[i]
        local info = addNotebook(f.container, i)
        if info then
            placed[#placed + 1] = {
                x = f.x, y = f.y, z = f.z, type = f.container:getType(),
                objectIndex = f.objectIndex, containerIndex = f.containerIndex,
                before = info.before,
            }
            Test.log("placed " .. info.title .. " in " .. tostring(f.container:getType())
                .. " at " .. where(f.x, f.y, f.z) .. ", items before: " .. info.before
                .. ", explored: " .. tostring(info.explored))
        else
            Test.log("AddItem returned nil for " .. tostring(f.container:getType()))
        end
    end
    state().containers = placed
    Test.report("Placed " .. #placed .. " notebooks in containers in this building")
end

local function containerAt(entry)
    local square = getSquare(entry.x, entry.y, entry.z)
    if not square then return nil end
    local objects = square:getObjects()
    if entry.objectIndex >= objects:size() then return nil end
    local object = objects:get(entry.objectIndex)
    if entry.containerIndex >= object:getContainerCount() then return nil end
    local container = object:getContainerByIndex(entry.containerIndex)
    if container:getType() ~= entry.type then return nil end
    return container
end

function Test.checkContainers()
    local entries = state().containers or {}
    local withLoot, withNotebook = 0, 0
    for i = 1, #entries do
        local entry = entries[i]
        local label = tostring(entry.type) .. " at " .. where(entry.x, entry.y, entry.z)
        local container = containerAt(entry)
        if not container then
            Test.log(label .. ": not loaded or changed")
        else
            local items = container:getItems()
            local ours, others = 0, {}
            for n = 0, items:size() - 1 do
                local item = items:get(n)
                if item:getModData()[Test.ITEM_KEY] then
                    ours = ours + 1
                else
                    others[#others + 1] = item:getFullType()
                end
            end
            if ours > 0 then withNotebook = withNotebook + 1 end
            if #others > 0 then withLoot = withLoot + 1 end
            Test.log(label .. ": opened: " .. tostring(container:isExplored())
                .. ", notebooks: " .. ours .. ", other items before: " .. entry.before
                .. ", now: " .. #others .. " [" .. table.concat(others, ", ") .. "]")
        end
    end
    Test.report("Of " .. #entries .. " containers: " .. withNotebook
        .. " have a notebook, " .. withLoot .. " have other loot")
end

-- ------------------------------------ step 7: why is the game's window blank?

local function logNotebook(item)
    local pages = item:getModData()[Test.PAGES_KEY]
    Test.log(item:getName() .. ": canBeWrite " .. tostring(item:canBeWrite())
        .. ", lockedBy " .. tostring(item:getLockedBy())
        .. ", pageToWrite " .. tostring(item:getPageToWrite())
        .. ", numberOfPages " .. tostring(item:getNumberOfPages())
        .. ", page 1 " .. (item:seePage(1) and "stored" or "MISSING")
        .. ", page 2 " .. (item:seePage(2) and "stored" or "MISSING")
        .. ", ModData pages " .. (pages and #pages or "MISSING"))
end

-- Each notebook changes one more thing than the one before it, so the first
-- blank one shows which call is to blame.
function Test.giveNotebooks()
    local inventory = getPlayer():getInventory()
    local titles = { "PQ Test A (pages only)", "PQ Test B (page count)", "PQ Test C (count and lock)" }
    for i = 1, #titles do
        local item = inventory:AddItem(Test.ITEM_TYPE)
        writePages(item, titles[i], samplePages(), i == 1)
        if i == 3 then item:setLockedBy(PQ.MOD_ID) end
        item:getModData()[Test.ITEM_KEY] = "variant" .. i
        sendAddItemToContainer(inventory, item)
        logNotebook(item)
    end
    local pen = inventory:AddItem("Base.Pen")
    if pen then sendAddItemToContainer(inventory, pen) end
    Test.report("You now have notebooks A, B and C, and a pen")
end

-- Run after reading them and after loading, to see if the text is still there.
function Test.logNotebooks()
    local items = getPlayer():getInventory():getItems()
    local count = 0
    for i = 0, items:size() - 1 do
        local item = items:get(i)
        if item:getModData()[Test.ITEM_KEY] then
            count = count + 1
            logNotebook(item)
        end
    end
    Test.report("Logged " .. count .. " test notebooks from your main inventory")
end

-- ---------------------------------------- step 4: note delivered while away

function Test.armDelivery()
    local s = state()
    if s.delivery then
        Test.report("Already armed at " .. where(s.delivery.x, s.delivery.y, s.delivery.z))
        return
    end
    local x, y, z = playerTile()
    s.delivery = { x = x, y = y, z = z, placed = false, squareLoads = 0, unloadLogged = false }
    Test.report("Armed here. Walk more than " .. PQ.ARRIVAL_DISTANCE .. " tiles away, then come back")
end

local function tryDeliver()
    local d = state().delivery
    if not d or not getPlayer() then return end
    if d.placed and d.unloadLogged then return end

    local distance = distanceTo(d.x, d.y)
    local square = getSquare(d.x, d.y, d.z)
    if not square then
        if not d.unloadLogged then
            d.unloadLogged = true
            Test.log("target square no longer loaded at distance " .. math.floor(distance))
        end
        return
    end
    if d.placed or distance <= PQ.ARRIVAL_DISTANCE then return end

    local item = square:AddWorldInventoryItem(Test.ITEM_TYPE, 0.5, 0.5, 0.0)
    if not item then
        Test.log("AddWorldInventoryItem returned nil")
        return
    end
    d.placed = true
    writePages(item, "PQ Test Delivered Note", { "This note appeared while you were away." })
    item:setLockedBy(PQ.MOD_ID)
    item:getModData()[Test.ITEM_KEY] = "delivered"
    Test.report("Note delivered from " .. math.floor(distance) .. " tiles away")
end

function Test.checkDelivery()
    local d = state().delivery
    if not d then
        Test.report("Delivery was never armed")
        return
    end
    local count = 0
    for x = d.x - 1, d.x + 1 do
        for y = d.y - 1, d.y + 1 do
            local square = getSquare(x, y, d.z)
            if square then
                local objects = square:getWorldObjects()
                for i = 0, objects:size() - 1 do
                    local item = objects:get(i):getItem()
                    if item and item:getModData()[Test.ITEM_KEY] == "delivered" then
                        count = count + 1
                    end
                end
            end
        end
    end
    Test.report("Delivered notes on the ground: " .. count .. " (expected "
        .. (d.placed and 1 or 0) .. "), LoadGridsquare fired " .. d.squareLoads .. " times")
end

-- ------------------------------------------- step 5: read and unseal a file

function Test.unsealExample()
    local negative = -133
    Test.log("-133 % 256 = " .. tostring(negative % 256) .. " (standard Lua gives 123)")
    local reader = getFileReader(Test.SEAL_FILE, false)
    if not reader then
        Test.report("FAIL: could not open Zomboid/Lua/" .. Test.SEAL_FILE)
        return
    end
    local lines = {}
    local line = reader:readLine()
    while line do
        lines[#lines + 1] = line
        line = reader:readLine()
    end
    reader:close()
    local text = table.concat(lines, "\n")

    -- The real JSON parser comes in Phase 4; this file is simple enough.
    local function field(name)
        return string.match(text, '"' .. name .. '": "([^"]*)"')
    end
    local plain = PQ.Seal.unseal(field("blob"), field("campaign_id"), field("path"))
    local hex = field("plaintext_hex")
    local matches = plain ~= nil and #plain * 2 == #hex
    if matches then
        for i = 1, #plain do
            if string.byte(plain, i) ~= tonumber(string.sub(hex, i * 2 - 1, i * 2), 16) then
                matches = false
                Test.log("first difference at byte " .. i)
                break
            end
        end
    end
    Test.report(matches and "PASS: unsealed text matches" or "FAIL: unsealed text differs")
    if matches then
        -- This is the fixed example, not story data, so it is safe to show.
        Test.report(decodeEscapes(string.match(plain, '"text":"([^"]*)"')))
    end
end

-- ------------------------------------------------- step 6: zombie and body

local function freeSquare(minDistance, maxDistance)
    local px, py, pz = playerTile()
    for r = minDistance, maxDistance do
        for dx = -r, r do
            for dy = -r, r do
                if math.max(math.abs(dx), math.abs(dy)) == r then
                    local square = getSquare(px + dx, py + dy, pz)
                    if square and square:isSolidFloor() and square:isFree(false) then
                        return square
                    end
                end
            end
        end
    end
    return nil
end

function Test.spawnBody()
    local square = freeSquare(2, 6)
    if not square then
        Test.report("No free square nearby")
        return
    end
    local body = createRandomDeadBody(square, 5)
    Test.report("Body at " .. where(square:getX(), square:getY(), square:getZ())
        .. ": " .. (body and "created" or "nil returned"))
end

function Test.spawnZombie()
    local square = freeSquare(7, 12)
    if not square then
        Test.report("No free square nearby")
        return
    end
    local zombies = addZombiesInOutfit(square:getX(), square:getY(), square:getZ(), 1, "Farmer", 0)
    Test.report("Zombie at " .. where(square:getX(), square:getY(), square:getZ())
        .. ": " .. (zombies and zombies:size() or "nil") .. " created")
end

-- ------------------------------------------------------------------- events

-- Fires for every square, so do as little as possible.
Events.LoadGridsquare.Add(function(square)
    local d = Test.delivery
    if d and square:getX() == d.x and square:getY() == d.y and square:getZ() == d.z then
        d.squareLoads = d.squareLoads + 1
    end
end)

Events.EveryOneMinute.Add(function()
    if isClient() then return end
    Test.delivery = state().delivery
    local ok, err = pcall(tryDeliver)
    if not ok and not Test.deliveryErrorLogged then
        Test.deliveryErrorLogged = true
        Test.report("ERROR in delivery: " .. tostring(err))
    end
end)

-- Squares around the player load before OnGameStart, so pick up the target
-- as soon as saved data is available.
Events.OnInitGlobalModData.Add(function()
    Test.delivery = state().delivery
end)

Events.OnGameStart.Add(function()
    Test.log("=== game started, version " .. tostring(getCore():getVersionNumber())
        .. ", ProceduralQuests loaded: " .. tostring(PQ.MOD_ID ~= nil and PQ.Seal ~= nil))
    if PQ.Seal and not isClient() then
        Test.run("5. Read and unseal the example (automatic)", Test.unsealExample)
    end
end)
