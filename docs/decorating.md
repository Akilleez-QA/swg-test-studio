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
