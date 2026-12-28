"""Check waypoint defaults and Datapad display calculations in a trusted checkout.

    python -m swg_test_studio.waypoint_capacity --client-checkout /path/to/client-tools

This compiles and runs native code from the checkout with your privileges.
Review the source and toolchain first. Configure CXX with one executable or
use a Visual Studio Developer Command Prompt for MSVC.

The real client configuration and display code runs with test inputs and
widget doubles. Add --first-open to exercise deferred layout with the checkout's UI library.
Check rendering, creation limits and persistence in game.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from .client_routing import compiler, read_source


GAME = Path("src/engine/client/library/clientGame/src/shared")
PLAYER = GAME / "object/PlayerObject.cpp"
PANEL = Path("src/game/client/library/swgClientUserInterface/src/shared/page/SwgCuiDataStorage.cpp")
STUBS = (
    "clientGame/FirstClientGame", "clientGame/CreatureObject", "clientGame/Game",
    "clientGame/PlayerObject", "sharedDebug/DebugFlags", "sharedDebug/InstallTimer",
    "sharedFoundation/ConfigFile", "sharedFoundation/ExitChain", "sharedFoundation/Production",
    "sharedMath/Vector", "sharedUtility/LocalMachineOptionManager",
)


def method(root: Path, path: Path, signature: str) -> bytes:
    """Extract one complete method from the client's section-delimited layout."""
    source = read_source(root, path)
    starts = list(re.finditer(rb"^" + re.escape(signature.encode("ascii")) + rb"\s*\{", source, re.M))
    if len(starts) != 1:
        raise ValueError(f"Expected one definition of {signature}")
    start = starts[0].start()
    body = source[start:]
    # Never consume the next definition to repair an incomplete method.
    divider = re.search(rb"^[ \t]*//-{20,}[ \t]*\r?$", body, re.M)
    close = re.search(rb"^\}[ \t]*\r?$", body, re.M)
    if not divider or not close or close.end() > divider.start() or body[close.end():divider.start()].strip():
        raise ValueError(f"Expected a complete {signature} before a section divider")
    line = source.count(b"\n", 0, start) + 1
    return f'#line {line} "{path.as_posix()}"\n'.encode("ascii") + body[:divider.start()]


def prepare(root: Path, stage: Path) -> None:
    for name in STUBS:
        header = stage / (name + ".h")
        header.parent.mkdir(exist_ok=True)
        header.touch()
    for name in ("ConfigClientGame.h", "ConfigClientGame.cpp"):
        (stage / "clientGame" / name).write_bytes(read_source(root, GAME / "core" / name))
    methods = method(root, PLAYER, "int PlayerObject::getTotalWaypoints() const")
    methods += method(root, PANEL, "void SwgCuiDataStorage::populate()")
    (stage / "WaypointMethods.inc").write_bytes(methods)
    (stage / "capacity.cpp").write_text(HARNESS, encoding="ascii")


def run(checkout: Path, sanitize: bool = False, *, layout: bool = False) -> int:
    with tempfile.TemporaryDirectory(prefix="studio-waypoints-") as folder:
        stage = Path(folder)
        root = checkout.resolve()
        if layout:
            from .waypoint_layout import prepare_layout
            prepare_layout(root, stage, PANEL, method(root, PANEL, "void SwgCuiDataStorage::populate()"))
        else:
            prepare(root, stage)
        cxx = compiler()
        exe = stage / ("capacity.exe" if os.name == "nt" else "capacity")
        if Path(cxx).stem.lower() in {"cl", "clang-cl"}:
            if sanitize:
                raise ValueError("Sanitizers require the Clang or GCC driver")
            args = ["/nologo", "/EHsc", "/I.", "capacity.cpp", "/Fe" + exe.name]
        else:
            args = ["-std=c++11", "-I.", "capacity.cpp", "-o", exe.name]
            if sanitize:
                args += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
        subprocess.run([cxx, *args], cwd=stage, check=True, timeout=60)
        result = subprocess.run([str(exe)], cwd=stage, timeout=10)
        if result.returncode not in (0, 1):
            raise ValueError("Waypoint executable terminated abnormally")
        return result.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--client-checkout", required=True, type=Path, help="Trusted client-tools checkout root")
    parser.add_argument("--sanitize", action="store_true", help="Use Clang/GCC ASan and UBSan")
    parser.add_argument("--first-open", action="store_true",
                        help="Also compile the UI library's packing methods and compare first open with reopen")
    args = parser.parse_args(argv)
    try:
        result = run(args.client_checkout, args.sanitize)
        if args.first_open and result == 0:
            return run(args.client_checkout, args.sanitize, layout=True)
        return result
    except ValueError as exc:
        print(exc, file=sys.stderr)
    except subprocess.CalledProcessError:
        print("Waypoint harness compilation failed", file=sys.stderr)
    except subprocess.TimeoutExpired:
        print("Waypoint check timed out", file=sys.stderr)
    except OSError as exc:
        print(f"Cannot run waypoint check ({exc.strerror})", file=sys.stderr)
    return 2


# Keep the fixture in the application ZIP without bundling any checkout sources.
HARNESS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

// Engine dependencies for the unmodified ConfigClientGame translation unit.
#define PRODUCTION 1
typedef float real;
typedef unsigned short uint16;
typedef unsigned int uint32;
struct Vector { Vector(float, float, float) {} };
struct InstallTimer { explicit InstallTimer(char const *) {} };
namespace MemoryManager { int getLimit() { return 512; } }
namespace DebugFlags
{
	void registerFlag(bool &, char const *, char const *) {}
	void unregisterFlag(bool &) {}
}
namespace LocalMachineOptionManager
{
	template <typename T> void registerOption(T &, char const *, char const *) {}
}
namespace ExitChain { void add(void (*)(), char const *, int, bool) {} }

struct PlayerObject
{
	std::vector<int> const * m_waypoints;
	int getTotalWaypoints() const;
};

namespace Game
{
	PlayerObject const * player;
	PlayerObject const * getPlayerObject() { return player; }
	bool isHudSceneTypeSpace() { return false; }
}

namespace ConfigFile
{
	int overrideValue;
	int reads;
	int fallback;

	int getKeyInt(char const * section, char const * key, int value)
	{
		if (std::strcmp(section, "ClientGame") || std::strcmp(key, "maxWaypoints"))
			return value;
		++reads;
		fallback = value;
		return overrideValue < 0 ? value : overrideValue;
	}

	bool getKeyBool(char const *, char const *, bool value) { return value; }
	float getKeyFloat(char const *, char const *, float value) { return value; }
	char const * getKeyString(char const *, char const *, char const * value) { return value; }
}

#include "clientGame/ConfigClientGame.cpp"

// Capture the arguments sent to the widgets, before clipping or rendering.
#define WARNING(condition, args) std::abort()
#define NOT_NULL(p) do { if (!(p)) std::abort(); } while (false)
#define NON_NULL(p) (p)
#define safe_cast static_cast
#if defined(_MSC_VER) && _MSC_VER < 1900
#define snprintf _snprintf
#endif

namespace Unicode { std::string narrowToWide(char const * text) { return text; } }

struct UIPoint { long x; };
struct UIWidget
{
	UIWidget * parent;
	UIPoint location;
	long width;
	UIWidget * GetParent() const { return parent; }
	UIPoint const & GetLocation() const { return location; }
	long GetWidth() const { return width; }
	void SetWidth(long value) { width = value; }
};

struct UIText
{
	bool localized;
	std::string label;
	void SetPreLocalized(bool value) { localized = value; }
	void SetLocalText(std::string const & value) { label = value; }
};

struct VolumeContainer
{
	int current;
	int total;
	int getCurrentVolume() const { return current; }
	int getTotalVolume() const { return total; }
};
struct ClientObject { VolumeContainer volume; };
struct Inventory
{
	ClientObject object;
	ClientObject const * getContainerObject() const { return &object; }
};
namespace ContainerInterface
{
	VolumeContainer const * getVolumeContainer(ClientObject const & obj) { return &obj.volume; }
}

struct SwgCuiDataStorage
{
	Inventory * m_containerData;
	UIWidget * m_capacityBar;
	UIText * m_capacityLabel;
	UIWidget * m_capacityBarWp;
	UIText * m_capacityLabelWp;
	void populate();
};

#include "WaypointMethods.inc"

// ======================================================================

static void install(int setting, int expected)
{
	ConfigFile::overrideValue = setting;
	ConfigFile::reads = 0;
	ConfigClientGame::install();
	int const actual = ConfigClientGame::getMaxWaypoints();
	if (ConfigFile::reads != 1 || ConfigFile::fallback != 250 || actual != expected)
	{
		std::fprintf(stderr, "ClientGame.maxWaypoints setting=%d reads=%d default=%d expected=%d actual=%d\n",
			setting, ConfigFile::reads, ConfigFile::fallback, expected, actual);
		std::exit(1);
	}
}

static void check(char const * meter, UIText const & text, UIWidget const & bar,
	char const * expected, long width)
{
	if (!text.localized || text.label != expected || bar.width != width)
	{
		std::fprintf(stderr, "%s expected '%s' width=%ld, got '%s' width=%ld prelocalized=%d\n",
			meter, expected, width, text.label.c_str(), bar.width, int(text.localized));
		std::exit(1);
	}
}

static int cases = 0;

static void display(int count, char const * expected, long width)
{
	// Negative cases exercise the absent player and absent waypoint list.
	std::vector<int> entries(count > 0 ? count : 0);
	PlayerObject const player = { count == -2 ? 0 : &entries };
	Game::player = count == -1 ? 0 : &player;
	Inventory inventory = { { { 3, 7 } } };
	UIWidget dataParent = { 0, { 0 }, 93 };
	UIWidget dataBar = { &dataParent, { 5 }, -1 };
	UIWidget waypointParent = { 0, { 0 }, 273 };
	UIWidget waypointBar = { &waypointParent, { 8 }, -1 };
	UIText dataText = { false, "" };
	UIText waypointText = { false, "" };
	SwgCuiDataStorage storage = { &inventory, &dataBar, &dataText, &waypointBar, &waypointText };
	storage.populate();
	check("Waypoints", waypointText, waypointBar, expected, width);
	check("Data", dataText, dataBar, " 42% (3/7)", 35);
	// Refresh the same widgets after changing only the volume capacity.
	inventory.object.volume.current = 0;
	inventory.object.volume.total = 0;
	storage.populate();
	check("Data", dataText, dataBar, "  0% (0/0)", 0);
	check("Waypoints", waypointText, waypointBar, expected, width);
	if (count == 1 && ConfigClientGame::getMaxWaypoints() == 250)
	{
		// Exercise a full-to-nearly-empty transition on the same widgets.
		entries.resize(250);
		storage.populate();
		check("Waypoints", waypointText, waypointBar, "100% (250/250)", 257);
		entries.resize(1);
		storage.populate();
		check("Waypoints", waypointText, waypointBar, "  0% (1/250)", 1);
		entries.clear();
		storage.populate();
		check("Waypoints", waypointText, waypointBar, "  0% (0/250)", 0);
		check("Data", dataText, dataBar, "  0% (0/0)", 0);
	}
	Game::player = 0;
	++cases;
}

int main()
{
	// Literal display expectations. The two insets leave 257 pixels for
	// Waypoints and 83 for Data. Percent and width truncate independently.
	install(-1, 250);
	display(-1,  "  0% (0/250)",     0);
	display(-2,  "  0% (0/250)",     0);
	display(0,   "  0% (0/250)",     0);
	display(1,   "  0% (1/250)",     1);
	display(2,   "  0% (2/250)",     2);
	display(3,   "  1% (3/250)",     3);
	display(99,  " 39% (99/250)",  101);
	display(100, " 40% (100/250)", 102);
	display(101, " 40% (101/250)", 103);
	display(124, " 49% (124/250)", 127);
	display(125, " 50% (125/250)", 128);
	display(126, " 50% (126/250)", 129);
	display(247, " 98% (247/250)", 253);
	display(248, " 99% (248/250)", 254);
	display(249, " 99% (249/250)", 255);
	display(250, "100% (250/250)", 257);
	// Injected data only. The meter neither clamps nor authorizes creation.
	display(251, "100% (251/250)", 258);

	install(100, 100);
	display(1,   "  1% (1/100)",     2);
	display(99,  " 99% (99/100)",  254);
	display(100, "100% (100/100)", 257);
	display(101, "101% (101/100)", 259);
	install(17, 17);
	display(16,  " 94% (16/17)",   241);
	install(337, 337);
	display(336, " 99% (336/337)", 256);
	install(0, 0);
	display(5,   "  0% (5/0)",       0);

	std::printf("Waypoint capacity: %d display cases passed, including Data and waypoint refresh\n", cases);
	return 0;
}
"""


if __name__ == "__main__":
    raise SystemExit(main())
