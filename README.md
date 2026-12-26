# Source and artwork notes
# Mystic Endless — Portals, Potion Powers & God Mode

One Pygame game combining Mystic World's mouse controls, magic, shields,
fire bats, lightning casters and multi-phase Pharaoh with Endless Dungeon's
procedural exploration, sword attacks, frost, healing, loot and hero ranks.
Your supplied artwork is included. Run **play.py** in this folder.

The game now starts with a mouse-operated menu. Click the large **GOD MODE**
button to switch it ON/OFF, then click a level or **Continue / Play**. Locked
levels become selectable while God mode is ON. Click **Next >** for more levels.
Click one of the three animated character portraits in this menu: **Mystic**,
**Sorceress**, or **Blue Guardian**. Your selection is highlighted, stays selected
when changing levels, and is retained when the adventure is saved. All three
characters can use the full spell set. You can switch again through MENU during
play without losing health, loot, experience or cleared areas.

A **MENU** button and **God mode: ON/OFF** switch remain at the top right while
playing, including during pause or defeat. No function keys are required.

This version loads the previous combined game’s save automatically. The
new portal and power features use that same adventure slot.

## Install on MX Linux / Debian

Extract the whole ZIP first. Keep the assets folder beside the Python files.
Open a terminal inside Mystic_Endless:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python play.py
```

If venv is unavailable, install the python3-venv package through your package
manager. This uses its own environment and does not change system Python.
After installation, `bash run_linux.sh` starts the game using that environment.

## Windows

Install Python 3.10 or newer, then open a terminal in the extracted folder:

```bat
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe play.py
```

Afterward, double-click run_windows.bat. Linux and Windows use the same game
files. Assets resolve relative to the game, so another working directory is OK.

## Levels without map edges

Each campaign level has its own expanding procedural world. There is no outer
boundary or camera clamp. Travel north, south, east or west into newly generated
sectors, including negative coordinates. Floors, corridors and natural terrain
obstacles are solid where appropriate; you can navigate around them. Connections
between neighboring sectors always align. A map edge never forces a level change.

| Campaign level | Theme | Encounters |
| --- | --- | --- |
| 1 | Mystic Halls | Dungeon creatures, brutes, fire bats and lightning casters |
| 2 | Stormwilds | Open grasslands, bats, runners, casters |
| 3 | Desert Ruins | Charging scarabs, sand wraiths, stone sentinels |
| 4 | Frost Caverns | Icy halls, casters, brutes and wraiths |
| 5 | Ancient Gardens | Your level5.webp grass and stone textures, garden encounters |
| 6 onward | Themes repeat with increasing difficulty | More enemies and stronger bosses |

These are newly generated layouts, using character assets and sampled ground
textures from the originals. The old finite map images are not pasted together
as repeated arenas. In the garden, grass and stone crops from your new artwork
are used for the terrain. The full source images are retained in assets.

### Advancing

1. Leave the starting sector and defeat all its resident enemies. The HUD
   records one cleared sector. Clear three sectors on the current level.
2. The Sunken Pharaoh appears. Follow the BOSS direction marker if he is offscreen.
3. Dodge his marked attacks. He changes attacks at 65% and 30% health.
4. Defeating him opens a violet portal beside you. Stand within 100 pixels and
   press **F** to choose the next level or revisit an unlocked earlier level.
5. Every level also has a permanent blue return portal near its entrance. Press
   **G** to recall there for 20 mana, then **F** to open the portal network.
   Click a level or press 1–8 to select a row; left/right arrows change pages.
   Return trips restore your last departure position on that level.

Campaign level and **hero rank** are separate. Kills earn experience; hero rank
increases the power of every attack. Going to another level retains your rank,
gold, potions and shield uses. Defeat restores health and mana on respawn without
removing earned progression. The portal network lets
you revisit any unlocked earlier level without resetting it.

## Mouse and keyboard

The default mouse layout is **hold left-click to FIRE energy balls** and
**right-click to walk**. Walking routes go around obstacles; WASD cancels them.
Use the startup menu’s **MOUSE** button to switch to the alternate layout:
left-click walking and right-click firing. That preference is saved.
The camera follows without stopping at edges. The bottom **Fire Energy** button
also fires in your facing direction; hold it for repeated shots.

**Space is a close-range sword strike**, shown as a gold ring. It hits nearby
enemies in front of you; it is not the ranged energy-ball spell.

| Input | Action | Mana / cooldown |
| --- | --- | --- |
| WASD / arrow keys | Move | Free |
| Hold left-click / hold 1 | Fire blue energy balls | 4 / 0.18 seconds |
| Right-click | Walk to pointer | Free |
| Click MENU / God mode at top right | Mouse menu / toggle God mode | Free |
| Space | Directional sword strike | Free / 0.38 seconds |
| 2 | Explosive fireball | 18 / 0.7 seconds |
| 3 | Frost nova; slows enemies for 4 seconds | 30 / 5 seconds |
| 4 / middle-click | Mystic damage nova | 35 / 4 seconds |
| 5 | Chain lightning; up to four targets | 28 / 2.8 seconds |
| E / Shift | Collision-safe dash with brief protection | 12 / 2 seconds |
| Q | Shield for five seconds | One shield charge |
| H | Drink healing potion; restores up to 45 health | One healing potion |
| C | Switch among the three animated characters | Free |
| M | Toggle nearby-sector map | Free |
| F | Portal menu near a blue or violet gate | Free |
| G | Recall to the blue entrance gate | 20 mana / 8 seconds |
| T | Teleport toward pointer while Transport tonic is active | Free / 1.5 seconds |
| F6 | Toggle God mode | Cannot die; unlimited mana |
| F7 in God mode | Browse and visit any level from anywhere | Free |
| F1 | Help with abilities and controls | Pauses action |
| F5 | Save | Anytime |
| Esc | Pause / resume | Pauses action |
| Q while paused | Save and quit | — |
| N while paused, then Y | Start a new adventure | Replaces slot on next save |
| R after defeat | Return to this level's entrance | Keeps progression |

Click any bottom ability button to activate it. The button shows mana cost or
remaining cooldown. Ability buttons cast in your current facing direction.
Keyboard attacks aim toward the pointer; move the pointer toward your target.
The new female and blue characters share the same abilities. Only the original
character has a separate attack sheet; the others use their normal sprite with
the visible strike effect.

## Health, mana, shields and loot

- Mana regenerates at 12 per second.
- Red bottles restore up to 30 health; blue bottles restore up to 40 mana.
- Green bottles add a healing potion to your inventory.
- Purple shield bottles activate protection immediately (8 seconds) and add
  one stored shield charge, up to two. Q still uses a stored charge for five
  seconds; pressing it during active protection wastes nothing.
- Gold coins and enemy kills award gold. Clearing a sector restores 10 health;
  ranking up restores 20. Defeating a boss restores up to 40 and refills mana.
  Returning through portals does not award free health, loot or XP.
- Solid terrain blocks attacks. Enemies navigate around obstacles. Faster enemies
  chase, bats spit fire, dark casters fire lightning, scarabs charge, golems slam,
  and the Pharaoh uses aimed spreads and radial shockwaves.


## Potion powers: walk over a bottle to activate

Five labeled power bottles appear throughout the world, with a demonstration
set in each level’s entrance sector. Effects count down during active play and
pause in help, pause and portal menus. A second matching bottle extends the
effect, up to twice its normal duration. The HUD shows remaining time.

| Bottle | Duration | Effect |
| --- | --- | --- |
| Cyan I — Invisibility | 18 seconds | Enemies stop tracking you; your own sprite stays faintly visible. Attacking reveals you for two seconds. Existing projectiles and area attacks can still hurt. |
| Green T — Transport | 25 seconds | T or the Blink button teleports toward the pointer, up to 420 pixels, every 1.5 seconds. Can cross walls, but never lands inside solid terrain. |
| Magenta D — Illusions | 14 seconds | Creates two visible decoys. Nearby enemies attack them; decoys absorb shots and contact/slam damage until their 45 health or duration runs out. |
| Gold E — Energy surge | 20 seconds | Arcane energy balls and fireballs split into three damaging projectiles. |
| Orange H — Haste | 18 seconds | 50% faster walking with normal terrain collision. |
| Purple S — Shield | 8 seconds | Immediate protection, plus one charge for later Q use. Collecting more can extend active protection up to 20 seconds. |

Hold **left mouse** to throw visible blue energy balls toward the pointer, or
hold **1**. In the alternate mouse layout, hold right mouse instead. All characters can use this spell. Fireballs remain on 2; the other
original spells remain available. These attacks damage enemies and give normal
XP/gold on kills. Overcharge is a temporary spread-shot upgrade.

## God mode for exploring

Click **GOD MODE** in the startup menu, or **God mode: ON/OFF** at the top
right during play. **F6** still toggles it too, including after defeat. It restores health,
prevents all damage, and keeps mana full. Attack cooldowns still apply so you
can see normal attack behavior. T teleport works without a Transport tonic in
God mode. F6 again restores normal damage and mana use.

Click **MENU** during play to select a level with the mouse. God mode allows
you to preview locked levels. Alternatively, **F7** while God mode is on opens
the portal browser from anywhere.
Select any level on the page; press the right arrow for further levels. The
five world themes repeat, so later numbered levels increase the challenge.
You can watch encounters and boss attacks without dying. God mode does not
kill enemies automatically: fight normally to see their phases and unlock
boss portals. Levels visited with God mode remain accessible afterward.

God mode is visibly indicated above the ability buttons and is saved with your
adventure. Turn it off with F6 when you want the normal challenge.

## Save / continue

A new save location keeps your two original games' saves untouched:

- Linux: `~/.config/mystic_endless/adventure.json`
- Windows: `%APPDATA%\mystic_endless\adventure.json`

The game continues automatically from that file. F5 saves manually; closing the
window saves; an autosave runs every 45 seconds of active play. Copy this file to
transfer your adventure between computers. One adventure slot is supported.

Saves retain campaign level, position, hero rank, XP, gold, health, mana, potions,
shield charges and remaining shield time, defeated enemies, cleared/visited
sectors, collected fixed loot and unlocked portals. Layouts regenerate from the
seed. Defeated enemies never respawn or award XP again on revisiting.

Partially damaged enemies now retain their health and position across sector
unloading, level travel and saves. Boss health, phase and attack state are also
preserved. Uncollected enemy drops are recorded and restored when you revisit;
collected loot and defeated enemies do not reappear. Level layouts, visited
areas, cleared sectors, portals and your last departure position stay saved.
The timers on potion powers and God mode's on/off setting are saved too.

Old saves are compatible. Older files did not record partial enemy damage,
left-behind drops or departure positions on previous levels, so that information
cannot be recovered retroactively. It is retained from this update onward.
Transient projectiles are cleared on level travel, and pathfinding routes are
rebuilt. Cooldowns for ordinary attacks are not saved. Illusion decoys reform
at the player on level travel/reload if their potion duration is still active.
New levels continue repeating the five themes; there is no final victory screen.

The terrain cache keeps at most 96 sectors, and simulation keeps nearby enemies.
Long-term visited/defeated records grow as you explore, so 'endless' means there
is no fixed world edge, not unlimited computer memory or disk space.

## Optional starts and checks

```bash
python play.py --seed 12345
python play.py --level 5
python play.py --smoke-test
python -m unittest discover -s . -p 'test_*.py' -v
```

`--seed` starts a fresh repeatable world without loading the slot. `--level`
starts that theme (or changes the loaded adventure's level); save only if you
want to retain it. Smoke testing does not load or save your adventure. Headless
Linux checks can use `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy` before Python.

## Files for future additions

- game.py: shared combat, progression, interface, input and enemies.
- powers.py: active potion powers, return portals, persistent encounters and God mode.
- world.py: seed-based sectors, collision, infinite coordinates and pathfinding.
- desert_combat.py: retained Mystic World boss phases, telegraphs and desert sprites.
- assets: original character and monster sheets, source maps and new garden art.
- test_combined.py and test_portals_powers.py: terrain, combat, persistence,
  return travel, potion effects, targeting and God mode checks.

See CREDITS.md for the supplied asset sources. No audio is included.
Combined from the user's supplied/saved projects:

- Mystic_World_Mouse_Controls.zip: Mystic World / Mystic War controls and combat
  behavior, count / countattack / g / force / bat02 / dark_nme2 character artwork,
  indoor, outdoor and desert source maps. desert_combat.py is retained for its
  desert enemies, sprite drawing, telegraphs and multi-phase Pharaoh behavior.
- Endless_Dungeoneer_Combat.zip: endless exploration model, female_player,
  monster01 and monster2 sheets, melee, frost, healing and experience concepts.
- level5.webp: supplied by the user for the garden terrain.

We obtained most artwork from OpenGameArt.org.
 https://opengameart.org/content/antifareas-rpg-sprite-set-1-enlarged-w-transparent-background
 Antifarea's RPG sprite set 1, enlarged w/ transparent background


