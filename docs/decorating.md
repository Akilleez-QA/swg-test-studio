# Decorating in SWG Test Studio

The designer saves local files. It never grants items or changes a game world.
Run the examples from the Studio folder with Python 3.10 or newer. The windows require Tk.

## Try the workshop

Run `python swg-tests.py gui` and choose **Decorate…** beside the source folder.
To open the designer directly, run `python swg-tests.py decorate gui`.

1. In the sample workshop, select **Square table** on the plan or in **In room**.
   Enable **Move and copy assembly**. Drag the table to move its two seats,
   bottle and dish with it. Try **Undo**.
2. Select the bottle. Open **Height view** and use **Focus piece**. The list
   lets you pick a piece hidden behind another one. **Tilt** changes the view.
   The readout compares the bottom of the box with its support or room floor.
   This read-only view shows bounds. Verify real tabletop shapes, door swings,
   overhead clearance and walkable paths independently. Reopen after an edit.
3. Choose **Review** to inspect every room. Select a room check to locate its
   piece. Investigate errors such as missing supports, blocked reserved areas
   and footprints beyond the room. Review overlap and overhang notes, including
   deliberate overlaps. **Save full review…** writes a report.
4. Use **Save as…** for the editable design. Choose a fresh name for each
   revision. **Export room** saves just the current room and leaves unsaved
   changes in a multi-room book. **Open…** accepts room, book and editor scene
   JSON. **Scene + edits…** takes the original scene and matching proposal.

| Where | Controls |
| --- | --- |
| Designer | Ctrl+O opens, Ctrl+S saves as, Ctrl+Z undoes, Ctrl+Y redoes |
| Plan | Drag a piece to move it, drag empty space to pan, use the wheel or +/− to zoom, F to fit, Esc to cancel a drag |
| Inspector | Enter or **Apply** commits typed values. **Cancel** restores the selection. Finish pending edits before switching rooms or saving |
| Height view | Drag to pan, wheel to zoom, ←/→ to turn 30°, F to fit, Esc to close |

## Find a room in a large book

Open **Review** or press **Ctrl+G**. Type a room name, a building/room key,
an item name, a group or part of a template path. Words can appear in any
order. Filter to **Added or moved** to inspect new work, or **Errors or notes**
to check flagged rooms. Press Enter to open the selected room.
**Save full review…** always includes every room in the book.

To start at a particular room, use its exact key from the review.

```sh
python swg-tests.py decorate gui book.json --room studio/room2
```

The rest of the book stays open in its original order. A mistyped key stops
the command before it opens a window.

## Place a lamp and copy its table

Choose **New…**. In **Catalog**, use **Add piece** to add a square table,
then a lamp. Each starts at the view centre. Select hidden pieces in **In room**.
X increases right, Z up. Y is elevation in metres. Yaw turns clockwise from +Z
in degrees. Coordinates locate the pivot, which can be off-centre. **Snap**
controls drag increments.

Position the lamp over the table in X and Z. Choose **Set down…** on the lamp
and pick the table. This links the support and moves the stack vertically.
The table's highest point determines the suggested height. Check the result
in **Height view**. To move both pieces together, give each the same
**Assembly** name, applying each change, then enable **Move and copy assembly**.

**Repeat…** makes additional copies. Copy one starts one X step away. A new
row starts at the same first column and advances by the Z step. Each copy adds
another turn about the selected pivot. **Add design…** brings a saved group
or whole design into the current room. It centres the source footprint at
your X/Z, adjusts for the floor difference and assigns fresh keys. Include all
supports in the source group. Protected pieces, surveyed originals and editor
copies stay in their source room. Recheck the destination floor and exits.

This example copies the five-piece work table twice. The first table gets
room key `d1`. Expect ten pieces, zero errors and ten missing-template notes
for the study blocks.

```text
python swg-tests.py decorate example --out sample.json
python swg-tests.py decorate new --width 12 --depth 8 --out hall.json
python swg-tests.py decorate add hall.json sample.json --group "Work table" --x -2.5 --out left.json
python swg-tests.py decorate repeat left.json d1 --group --dx 5 --turn 90 --out pair.json
python swg-tests.py decorate review pair.json --out checks.json
```

Open `pair.json` in the designer. For a book, find the site and room keys in
the review. Use `--room site/room` on `add` to choose a source. To isolate a
destination, run `python swg-tests.py decorate export book.json --room site/room --out one.json`.
Review returns exit code 1 for errors and 0 for warnings alone.

## Import measured parts

Choose **Catalog → Import TSV…**. Try these synthetic files with literal tabs
between fields, saved as UTF-8. The example paths illustrate the schema only.

**parts.tsv**

```tsv
template	label	model	quantity
object/demo/table.iff	Desk	bench.apt	1
object/demo/light.iff	Lamp	lamp.apt	2
```

**bounds.tsv**

```tsv
appearance	profile	mode	xmin	ymin	zmin	xmax	ymax	zmax
bench.apt	35	rigid	-1	-0.1	-0.5	1	0.9	0.5
lamp.apt	35	rigid	0	-0.05	-0.1	0.2	0.35	0.1
```

- A catalog requires a server `template`. Quantity defaults to one. Optional
  `family`, `tags`, `availability` and `flags` help identify and review parts.
  A variant `key` identifies a specific catalog item. A separate variants TSV
  links unique keys to exact templates.
- Match `appearance` to the catalog's `compiledRoot`, `model` or `appearance`,
  in that column order. A blank compiled root stays unresolved. Use signed
  local pivot offsets in metres at unit scale. Only positive-volume `rigid`
  bounds in the selected profile (default `35`) supply measured sizes. Missing
  measurements give an estimated 0.5 m cube. This desk rests on a zero-height
  floor with its pivot at Y = 0.1 m.
- Search, then **Line up…** stages *all* matching rows including quantities,
  even beyond the first 250 displayed. The room limit is 500 pieces. To swap
  a study block, select it, choose a catalog row and click **Use catalog item**.
  This keeps the bottom height. Recheck anything resting on top.

## Take a kit to another room

In **Materials**, choose **Current room** or **Whole book**. **Parts JSON…**
includes unresolved additions and warnings. **Save kit…** requires at least
one addition and a template for each. Existing pieces, including moved ones,
are counted separately. A kit carries identities and quantities. Reimport it
with the matching bounds file to restore measurements. Save the design JSON
to preserve positions and supports. These commands reuse the empty `hall.json`
from the first example.

```text
python swg-tests.py decorate search lamp --catalog parts.tsv --bounds bounds.tsv --profile 35
python swg-tests.py decorate lineup hall.json --catalog parts.tsv --bounds bounds.tsv --x -2 --columns 3 --out display.json
python swg-tests.py decorate review display.json
python swg-tests.py decorate materials display.json --out list.json
python swg-tests.py decorate materials display.json --kit kit.tsv
```

Expect one desk and two lamps. Check variant identity, availability and
placement permissions separately before using any parts in game.

## Fit a library of designs across a book

Use a room of free pieces as a reusable design. Put several such rooms in a
book to rotate styles between destinations. The input can be a new room, a
book or a measured scene. Omit both output options for a preview.

```text
python swg-tests.py decorate example --out workshop.json
python swg-tests.py decorate new --title Gallery --width 12 --depth 10 --out gallery.json
python swg-tests.py decorate batch gallery.json --designs workshop.json --save-layout layout.json
python swg-tests.py decorate batch gallery.json --designs workshop.json --layout layout.json --out fitted.json
python swg-tests.py decorate gui fitted.json
```

In **Fit designs…**, choose a library, then **One per site**, **One per room**
or **Use layout file**. Select **Preview** to check a snapshot of the open
book. Select a row to see the additions in teal or the reason a destination
was skipped. Double-click to inspect the height. **Cancel** stops the search.
**Save book…** creates a separate, editable copy. **Save layout…** saves only
the choices needed for replay. Open the new book to fine-tune the result.

The example adds 14 study blocks. Its 14 template reminders are expected.
A saved layout records exact rooms, turns, floors, centres and the fingerprints
of both input books. Use the same inputs to replay it. The output book contains
all destination rooms, including rooms left as they were. The report gives a
canonical SHA-256 for comparing results. Each save requires a new file name.

By default Studio tries one whole design per site, in room order. Use
`--per-room` for one per room. It tries four orientations and tests the full
footprint envelope against the room outline, keepouts, protected paths, floor
samples and existing pieces with 12 cm of separation. Surveyed rooms require
an editable measured level. Holds and locks are respected. A design needs
complete support chains, bases resting on its own floor and no protected or
surveyed originals. Studio preserves offsets, item variants and supports.

Automatic placement is conservative. A skipped site can have space for a
smaller design or a different angle. Studio lists the skips and leaves those
destinations alone. An empty result exits with code 1 and writes nothing.
Review the plan from above and in **Height view** before using it. Footprints
cannot establish headroom, true mesh clearance, room mood or server permissions.

### Choose a particular design for each room

For art direction, provide a JSON file to `--layout` instead of `--per-room`.
This example places just the five-piece work table from the sample workshop.

```json
{
  "format": "decoration-layout-1",
  "placements": [
    {
      "target": "studio/room1",
      "design": "studio/room1",
      "group": "Work table",
      "x": 0,
      "z": 1,
      "turn": 90,
      "floor": 0
    }
  ]
}
```

Use an exact `site/room` for the design. Omit `group` for a whole room.
`target` accepts either a destination site or an exact `site/room`. With an
exact room you can specify `x` and `z` together for the centre of the original
footprint, and `floor` for a particular level, all in metres. Positive `turn`
rotates clockwise in degrees. Omit coordinates to search. Studio tries rows
in order, including earlier additions as obstacles. A failed row cancels
the entire explicit layout. Each layout accepts up to 1,000 requests.
