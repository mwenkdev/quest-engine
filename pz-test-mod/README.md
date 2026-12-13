# Phase 0 in-game test

A throwaway mod that checks the Project Zomboid features `ProceduralQuests`
depends on (spec section 14, Phase 0). Single player only. **Use a new save you
don't care about.**

## Install

From the repository root, on the computer with Project Zomboid (Build 42). On
Windows, `~/Zomboid` is `C:\Users\<you>\Zomboid`.

```bash
mkdir -p ~/Zomboid/mods ~/Zomboid/Lua/PQTest
cp -r pz-mod      ~/Zomboid/mods/ProceduralQuests
cp -r pz-test-mod ~/Zomboid/mods/ProceduralQuestsTest
cp engine/tests/fixtures/seal_example.json ~/Zomboid/Lua/PQTest/
```

If you copy again later, delete the two old mod folders first.

## Run

Every step is in the right-click menu under **PQ Test**. Low or no zombies makes
this easier.

1. **Mod list.** Check that both mods appear, enable both, and start a new game
   inside a furnished house. Don't open any containers yet.
2. **Notebooks.** Choose *2. Place notebooks in containers*. It uses up to five
   containers in the building you are in, on your floor.
3. **Loot.** Open those containers (the results file lists where they are) but
   leave everything in them. Choose *3. Check containers*. Then take and read a
   "(locked)" and a "(no write)" notebook. For each, note:
   - Can you read it, and do both pages show, in the right order?
   - Do the accent, curly quotes and long dash on page two look right?
   - With a pen or pencil in your inventory, can you change the text?
4. **Delivered note.** Stand somewhere open and choose *4a. Deliver a note to this
   spot*. Walk more than 40 tiles away until your character says the note was
   delivered, then go further (100 tiles or more) and come back. Look for one
   note, leave it there, and choose *4b*. Save, quit to the main menu, load, and
   choose *4b* again. It should still be exactly one.
5. **Sealed file.** Choose *5. Read and unseal the example*. It should say PASS and
   then: Café — “it’s working”
6. **Scene.** Choose *6a* and *6b* outdoors, and check that a body and a zombie in
   farmer clothes appear. Open and close the map once, choose *6c*, and look for a
   red exclamation mark on the map.

7. **Reading.** The game's own window has shown our notebooks as blank. Choose
   *7a. Give me notebooks A, B and C*. For each one, use the game's normal read or
   write option and note whether the text shows and can be changed. Then
   right-click it and choose *PQ: Read*, which opens our own window. Finish with
   *7b*, then save, load, and try *PQ: Read* and *7b* once more.

Step 5 also runs by itself each time a game starts.

## Report back

- `~/Zomboid/Lua/PQTest/results.txt`
- Your answers for step 3, and anything that looked wrong in the other steps
- If something failed or the menu is missing: `~/Zomboid/console.txt`
