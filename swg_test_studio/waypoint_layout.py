"""Build the first-open Datapad layout fixture from a trusted client checkout."""
from pathlib import Path
import re

from .client_routing import read_source


UI = Path("src/external/3rd/library/ui/src/win32")


def section(source: bytes, path: Path, declaration: bytes, end: bytes = rb"\}") -> bytes:
    """Keep one definition, matching the closing brace at the original indentation."""
    openings = list(re.finditer(rb"^([ \t]*)" + declaration + rb"\s*\{", source, re.M))
    if len(openings) != 1:
        raise ValueError(f"Expected a unique declaration in {path.as_posix()}")
    start = openings[0]
    tail = source[start.end():]
    indent = rb"^" + re.escape(start[1])
    close = re.search(indent + end + rb"[ \t]*\r?$", tail, re.M)
    if not close or re.search(indent + rb"//[-=]{20,}[ \t]*\r?$", tail[:close.start()], re.M):
        raise ValueError(f"Incomplete definition in {path.as_posix()}")
    line = source.count(b"\n", 0, start.start()) + 1
    body = source[start.start():start.end() + close.end()]
    return f'#line {line} "{path.as_posix()}"\n'.encode("ascii") + body + b"\n"


def methods(root: Path, filename: str, owner: bytes, names: bytes) -> bytes:
    path = UI / filename
    source = read_source(root, path)
    return b"".join(
        section(source, path, rb"(?:void|long|bool)[ \t]+" + owner + rb"::" + name +
                rb"\s*\([^;\n]*\)\s*(?:const\s*)?")
        for name in names.split()
    )


def prepare_layout(root: Path, stage: Path, panel: Path, populate: bytes) -> None:
    """Build one translation unit using the checkout's actual packing code."""
    header = UI / "UIPacking.h"
    sizes = read_source(root, header)
    sources = {
        "Sizes.inc": b"".join(section(sizes, header, rb"struct\s+" + name, rb"\};")
                              for name in (b"Rational", b"SizeInfo")),
        "Packing.inc": methods(root, "UIPacking.cpp", b"SizeInfo", b"resetInfo performPacking"),
        "Widget.inc": methods(root, "UIWidget.cpp", b"UIWidget",
                              b"SetMinimumSize SetMaximumSize SetSize SetWidth SetScrollExtent "
                              b"ResetPackSizeInfo PackSelfSize"),
        "Page.inc": methods(root, "UIPage.cpp", b"UIPage",
                            b"SetPageAttribute OnSizeChanged SetScrollExtent SetPackDirty "
                            b"SetSizeToParentSize ApplyPacking ApplyPackingToChildWidgets "
                            b"Pack PackIfDirty ForcePackChildren"),
        "Registry.inc": section(read_source(root, panel), panel,
                                rb"if\s*\(m_buttonGuildWaypoint\s*\|\|\s*m_buttonCityWaypoint\)"),
        "Meter.inc": populate,
    }
    for name, source in sources.items():
        (stage / name).write_bytes(source)
    (stage / "capacity.cpp").write_text(HARNESS, encoding="ascii")


# The hierarchy and dimensions reproduce the supported template. Widget sizing,
# page packing, registry sizing and the meter method come from the checkout.
HARNESS = r"""
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#define UI_MEMORY_BLOCK_MANAGER_INTERFACE
#define UI_UNREF(x) ((void)(x))
#define UI_IGNORE_RETURN(x) ((void)(x))
#define UI_ASOBJECT(type, p) static_cast<type *>(p)
#define DEBUG_DESTROYED()
#define SendCallback(callback, name) ((void)0)
#define WARNING(condition, args) std::abort()
#define NOT_NULL(p) do { if (!(p)) std::abort(); } while (false)
#define NON_NULL(p) (p)
#define safe_cast static_cast
#if defined(_MSC_VER) && _MSC_VER < 1900
#define snprintf _snprintf
#endif

namespace UIPacking
{
#include "Sizes.inc"
#include "Packing.inc"
}

struct UIPoint
{
	long x, y;
	UIPoint(long x = 0, long y = 0) : x(x), y(y) {}
	bool operator!=(UIPoint const & p) const { return x != p.x || y != p.y; }
};
typedef UIPoint UISize;
struct UIRect { long right; };
struct Boundary { void onSizeChange(UISize const &, UISize const &) { std::abort(); } };
enum { TUIWidget };

// Only ordinary pages participate. There is no diagonal lock, scroll offset,
// shrink-wrap, user modification, or horizontal relocation of either fill.
struct UIWidget
{
	UIWidget * parent;
	UISize mSize, mMinimumSize, mMaximumSize, mSizeIncrement;
	UIPoint mLocation, mScrollLocation, mScrollExtent, mMinimumScrollExtent;
	bool mLockDiagonal;
	Boundary * mBoundaries;
	UIPacking::SizeInfo sizeRule;
	UIPacking::SizeInfo * mPackSizes[2];
	UIPacking::SizeInfo * mPackLocations[2];

	UIWidget(UIWidget * p, long width, long x, UIPacking::SizeInfo::Type rule)
	: parent(p), mSize(width, 1), mMaximumSize(4096, 4096), mLocation(x, 0),
	  mScrollExtent(mSize), mLockDiagonal(false), mBoundaries(0)
	{
		sizeRule.m_type = rule;
		mPackSizes[0] = &sizeRule;
		mPackSizes[1] = mPackLocations[0] = mPackLocations[1] = 0;
		ResetPackSizeInfo();
	}

	UIWidget * GetParent() const { return parent; }
	bool IsA(int) const { return true; }
	bool IsVisible() const { return true; }
	UISize GetSize() const { return mSize; }
	UISize GetMinimumSize() const { return mMinimumSize; }
	long GetWidth() const { return mSize.x; }
	UIPoint const & GetLocation() const { return mLocation; }
	UIRect GetRect() const { UIRect rect = { mLocation.x + mSize.x }; return rect; }
	void GetScrollExtent(UISize & extent) const { extent = mScrollExtent; }
	void SetScrollLocation(UIPoint const & loc) { mScrollLocation = loc; }
	virtual void OnSizeChanged(UISize const &, UISize const &) {}
	virtual void SetScrollExtent(UISize const &);
	void SetMinimumSize(UISize const &);
	void SetMaximumSize(UISize const &);
	void SetSize(UISize const &);
	void SetWidth(long);
	void ResetPackSizeInfo();
	bool PackSelfSize();
	bool PackSelfLocation() { return false; }
};
#include "Widget.inc"

struct UIPage : UIWidget
{
	typedef std::vector<UIPage *> UIObjectList;
	UIObjectList children;
	UIObjectList * mObjects;
	enum PageAttributeFlags
	{
		PA_PackDirty = 2, PA_DoNotPackChildren = 4, PA_IsPacking = 8,
		PA_PackIgnoresHiddenObjects = 16, PA_ParentSize = 32
	};
	mutable int mPageAttributeFlags;

	UIPage(UIPage * p, long width, long x = 0,
		UIPacking::SizeInfo::Type rule = UIPacking::SizeInfo::Absolute)
	: UIWidget(p, width, x, rule), mObjects(&children), mPageAttributeFlags(0)
	{
		if (p)
			p->children.push_back(this);
	}

	bool SetPageAttribute(PageAttributeFlags, bool) const;
	bool HasPageAttribute(PageAttributeFlags flag) const { return (mPageAttributeFlags & flag) != 0; }
	void OnSizeChanged(UISize const &, UISize const &);
	void SetScrollExtent(UISize const &);
	void SetPackDirty(bool) const;
	void SetSizeToParentSize();
	void ApplyPacking(UIWidget *) const;
	void ApplyPackingToChildWidgets();
	bool GetShrinkWrap() const { return false; }
	bool IsUserModifying() const { return false; }
	void WrapChildren() { std::abort(); }
	void Pack();
	void PackIfDirty();
	void ForcePackChildren();

	// Visit each dirty page top-down as it would be reached for display.
	void visit()
	{
		PackIfDirty();
		for (size_t i = 0; i < children.size(); ++i)
			children[i]->visit();
	}
};
#include "Page.inc"

namespace Unicode { std::string narrowToWide(char const * s) { return s; } }
struct UIText
{
	std::string label;
	void SetPreLocalized(bool enabled) { if (!enabled) std::abort(); }
	void SetLocalText(std::string const & value) { label = value; }
};
struct PlayerObject
{
	int count;
	int getTotalWaypoints() const { return count; }
};
namespace Game
{
	PlayerObject player;
	PlayerObject const * getPlayerObject() { return &player; }
}
namespace ConfigClientGame { int limit; int getMaxWaypoints() { return limit; } }
struct VolumeContainer
{
	int current, total;
	int getCurrentVolume() const { return current; }
	int getTotalVolume() const { return total; }
};
struct ClientObject { VolumeContainer data; };
namespace ContainerInterface
{
	VolumeContainer const * getVolumeContainer(ClientObject const & o) { return &o.data; }
}
struct Inventory
{
	ClientObject object;
	ClientObject const * getContainerObject() const { return &object; }
};

struct SwgCuiDataStorage
{
	Inventory * m_containerData;
	UIPage * m_capacityBar;
	UIText * m_capacityLabel;
	UIPage * m_capacityBarWp;
	UIText * m_capacityLabelWp;
	void populate();
};
#include "Meter.inc"

static void configure(UIPage & page, UIPage * p, UIWidget * m_waypointsCurrentPlanetOnly,
	UIWidget * m_buttonGuildWaypoint, UIWidget * m_buttonCityWaypoint)
{
#include "Registry.inc"
}

// Widths and offsets from the DataPad / Container / target / wps|data /
// capacity / bar / current path in ui/ui_pda_data_storage.inc.
struct Meter
{
	UIPage tab, capacity, track, fill;
	UIText text;
	explicit Meter(UIPage & target)
	: tab(&target, 276), capacity(&tab, 262, 6), track(&capacity, 251, 6),
	  fill(&track, 47, 5, UIPacking::SizeInfo::Proportional) {}
};

static int failures = 0;
static int cases = 0;

static void check(char const * name, char const * stage, Meter const & meter,
	long track, long fill, char const * text)
{
	if (meter.track.GetWidth() != track || meter.fill.GetWidth() != fill ||
		meter.text.label != text || meter.fill.GetLocation().x != 5)
	{
		std::fprintf(stderr, "%s %s expected track=%ld fill=%ld '%s' got track=%ld fill=%ld '%s'\n",
			name, stage, track, fill, text, meter.track.GetWidth(), meter.fill.GetWidth(),
			meter.text.label.c_str());
		++failures;
	}
}

static void verify(int buttons, int count, int limit, long wp, char const * label)
{
	++cases;
	UIPage page(0, 519);
	page.SetMinimumSize(UISize(384, 1));
	UIPage container(&page, 274, 235);
	UIPage target(&container, 276);
	Meter waypoints(target), data(target);
	UIPage checkbox(&waypoints.tab, 270, 8, UIPacking::SizeInfo::Fixed);
	UIPage guild(&waypoints.tab, 100, 280, UIPacking::SizeInfo::Fixed);
	UIPage city(&waypoints.tab, 100, 280, UIPacking::SizeInfo::Fixed);
	configure(page, &waypoints.tab, &checkbox, (buttons & 1) ? &guild : 0, (buttons & 2) ? &city : 0);
	Inventory inventory = { { { 1, 250 } } };
	Game::player.count = count;
	ConfigClientGame::limit = limit;
	SwgCuiDataStorage storage = { &inventory, &data.fill, &data.text, &waypoints.fill, &waypoints.text };
	long const track = buttons ? 363 : 251;
	long const dataFill = buttons ? 1 : 0;
	storage.populate(); // constructor setContainerObject
	storage.populate(); // activation setContainerObject
	storage.populate(); // explicit activation refresh
	page.visit();
	check("Waypoints", "first", waypoints, track, wp, label);
	check("Data", "first", data, track, dataFill, "  0% (1/250)");
	long const first = waypoints.fill.GetWidth();
	long const firstData = data.fill.GetWidth();
	storage.populate();
	page.visit();
	check("Waypoints", "reopen", waypoints, track, wp, label);
	check("Data", "reopen", data, track, dataFill, "  0% (1/250)");
	std::printf("buttons=%d count=%d/%d track=%ld wp=%ld->%ld data=%ld->%ld\n", buttons,
		count, limit, waypoints.track.GetWidth(), first, waypoints.fill.GetWidth(), firstData, data.fill.GetWidth());
	if (page.GetWidth() != (buttons ? 631 : 519) || page.GetMinimumSize().x != (buttons ? 631 : 384) ||
		guild.GetRect().right != 380 || city.GetRect().right != 380 || checkbox.GetLocation().x != 8 ||
		waypoints.tab.GetWidth() != (buttons ? 388 : 276))
	{
		std::fprintf(stderr, "Unexpected page or registry geometry\n");
		++failures;
	}

	// Ordinary later resize still uses the template's proportional rule.
	long const expandedTrack = track + 100;
	page.SetWidth(page.GetWidth() + 100);
	page.visit();
	check("Waypoints", "expand", waypoints, expandedTrack, wp * expandedTrack / track, label);
	check("Data", "expand", data, expandedTrack, dataFill * expandedTrack / track, "  0% (1/250)");
	page.SetWidth(page.GetWidth() - 100);
	page.visit();
	check("Waypoints", "restore", waypoints, track, wp, label);
	check("Data", "restore", data, track, dataFill, "  0% (1/250)");
	inventory.object.data.current = 3;
	inventory.object.data.total = 7;
	storage.populate();
	page.visit();
	check("Waypoints", "volume refresh", waypoints, track, wp, label);
	check("Data", "volume refresh", data, track, buttons ? 151 : 103, " 42% (3/7)");
}

int main()
{
	verify(3, 1, 250, 1, "  0% (1/250)");
	verify(1, 1, 250, 1, "  0% (1/250)");
	verify(2, 1, 250, 1, "  0% (1/250)");
	verify(0, 1, 250, 0, "  0% (1/250)");
	verify(0, 1, 100, 2, "  1% (1/100)");
	verify(3, 1, 100, 3, "  1% (1/100)");
	verify(3, 0, 250, 0, "  0% (0/250)");
	verify(3, 1, 0, 0, "  0% (1/0)");
	verify(3, 2, 250, 2, "  0% (2/250)");
	verify(3, 125, 250, 176, " 50% (125/250)");
	verify(3, 249, 250, 351, " 99% (249/250)");
	verify(3, 250, 250, 353, "100% (250/250)");
	if (failures)
		return 1;
	std::printf("First-open layout: %d cases passed on both meters\n", cases);
	return 0;
}
"""
