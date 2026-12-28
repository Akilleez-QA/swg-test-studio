"""Small blockout library in metres. No game content or grantable objects."""
from . import decor_plan as plan


def blocks():
    rows = [
        ("Square table", "Surfaces", 1.8, .78, 1.1, "workbench counter dining"),
        ("Low seat", "Seating", .55, .5, .58, "stool ottoman chair"),
        ("Long bench", "Seating", 1.65, .58, .6, "lounge sofa"),
        ("Tall divider", "Architecture", 1.4, 2.1, .18, "curtain screen wall"),
        ("Tool case", "Storage", .76, .55, .5, "trunk brick hearth"),
        ("Travel bag", "Props", .42, .26, .3, "log pack"),
        ("Lamp", "Lights", .28, .46, .28, "light candle"),
        ("Planter", "Props", .62, 1.25, .62, "tree"),
        ("Counter", "Surfaces", 1.45, 1.05, .68, "desks bar"),
        ("Shallow dish", "Props", .35, .08, .35, "plate food"),
        ("Bottle", "Props", .16, .35, .16, "beverage vase"),
        ("Frame", "Architecture", 1.1, .75, .05, "poster sign"),
    ]
    return [{"template": "", "family": group, "label": name, "model": "Study block", "tags": tags,
             "flags": "Blockout only", "quantity": 1, "box": [-x/2, 0, -z/2, x/2, y, z/2]}
            for name, group, x, y, z, tags in rows]


def example():
    plan_data = plan.blank("Market workshop", 10, 8)
    plan_data["keepouts"] = [[[-1, -4], [1, -4], [1, -2.8], [-1, -2.8]]]
    catalog = blocks()

    def add(index, x, z, angle, group, support=None):
        height = 0.0
        if support:
            table = plan.find(plan_data, support)
            height = table["pose"][1] + table["box"][4]
        p = plan.piece(catalog[index], x, z, height, angle)
        p.update(key=f"p{len(plan_data['items'])+1}", group=group)
        if support:
            p["support"] = support
        plan_data["items"].append(p)
        return p["key"]

    table = add(0, -1.7, .45, 0, "Work table")
    add(9, -2.12, .55, 0, "Work table", table)
    add(10, -1.34, .63, 0, "Work table", table)
    add(1, -1.7, -.63, 0, "Work table")
    add(1, -1.7, 1.53, 180, "Work table")
    add(2, -.3, 3.3, 180, "Alcove")
    add(7, -1.94, 3.32, -18, "Alcove")
    add(7, 1.34, 3.32, 28, "Alcove")
    add(3, 3.6, 2.65, -40, "Stall")
    side = add(8, 2.75, 1.05, 0, "Stall")
    add(6, 2.4, 1, 0, "Stall", side)
    add(4, 3.9, -2.74, 15, "Packing")
    add(4, 3.05, -2.39, -8, "Packing")
    add(5, 3.42, -1.59, -27, "Packing")
    return plan_data
