-- This Source Code Form is subject to the terms of the Mozilla Public
-- License, v. 2.0. If a copy of the MPL was not distributed with this
-- file, You can obtain one at https://mozilla.org/MPL/2.0/.

--[[
    ProceduralQuests Phase 0 test - our own reading window
    The fallback from ENGINEERING_SPEC.md section 13.2: the text comes from the
    item's ModData, and the window is read-only. Right-click a test notebook
    and choose "PQ: Read".
]]

require "ISUI/ISCollapsableWindow"
require "ISUI/ISRichTextPanel"

PQ = PQ or {}
PQ.Test = PQ.Test or {}

local Test = PQ.Test

PQ_TestReader = ISCollapsableWindow:derive("PQ_TestReader")

-- The text panel treats <...> as formatting, so story text can't contain it.
local function toRichText(pages)
    local out = {}
    for i = 1, #pages do
        local page = string.gsub(pages[i], "[<>]", "")
        page = string.gsub(page, "\n", " <LINE> ")
        out[i] = "- " .. i .. " - <LINE> " .. page
    end
    return table.concat(out, " <LINE> <LINE> ")
end

function PQ_TestReader:createChildren()
    ISCollapsableWindow.createChildren(self)
    local top = self:titleBarHeight()
    local panel = ISRichTextPanel:new(0, top, self.width, self.height - top)
    panel:initialise()
    panel.autosetheight = false
    panel.clip = true
    self:addChild(panel)
    panel:addScrollBars()
    panel.text = toRichText(self.pages)
    panel:paginate()
end

function PQ_TestReader:close()
    self:setVisible(false)
    self:removeFromUIManager()
end

function PQ_TestReader:new(title, pages)
    local o = ISCollapsableWindow:new(200, 150, 450, 350)
    setmetatable(o, self)
    self.__index = self
    o.title = title
    o.pages = pages
    o.resizable = false
    return o
end

function Test.openReader(item)
    local window = PQ_TestReader:new(item:getName(), item:getModData()[Test.PAGES_KEY])
    window:initialise()
    window:addToUIManager()
    Test.log("opened our window for " .. item:getName())
end

Events.OnFillInventoryObjectContextMenu.Add(function(playerNum, context, items)
    -- Entries are either items or stacks with an items list.
    local item = items[1]
    if type(item) == "table" then item = item.items and item.items[1] end
    if not item or not item:getModData()[Test.PAGES_KEY] then return end
    context:addOption("PQ: Read", item, function(target)
        Test.run("PQ: Read", function() Test.openReader(target) end)
    end)
end)
