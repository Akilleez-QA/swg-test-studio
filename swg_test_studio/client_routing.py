"""Offline client system-message routing check for developers.

    python -m swg_test_studio.client_routing --client-checkout /path/to/client-tools

Only use a trusted, reviewed checkout and toolchain. This compiles and runs
native code from the checkout with your privileges. There is no sandbox.
Run from Studio with a C++ compiler on PATH or set CXX to one executable.
For MSVC, use a Developer Command Prompt. Use a second checkout to compare
revisions. No client sources, compiler or server are needed for normal CI.

The real receiver and message header run against a small UI test double.
This checks routing, write count and formatted translated text. It does
not exercise a running game, the message sender or the rendered chat UI.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


CHAT = Path("src/game/client/library/swgClientUserInterface/src/shared/page/SwgCuiChatWindow.cpp")
HEADER = Path("src/engine/client/library/clientUserInterface/src/shared/core/CuiSystemMessageManagerData.h")


def receiver(source: bytes) -> bytes:
    """Require one definition in the client's section-delimited source layout."""
    starts = list(re.finditer(rb"^([ \t]*)void\s+SwgCuiChatWindow::onSystemMessageReceived\s*\(", source, re.M))
    if len(starts) != 1:
        raise ValueError("Expected one onSystemMessageReceived definition")
    start = starts[0]
    body = source[start.start():]
    divider = re.search(rb"^[ \t]*//-{20,}[ \t]*\r?$", body, re.M)
    # Match the first outer closing brace, never a later method's divider.
    close = re.search(rb"^" + start[1] + rb"}[ \t]*\r?$", body, re.M)
    if (not divider or not close or close.end() > divider.start()
            or body[close.end():divider.start()].strip()
            or not re.match(rb"[^;{}]*\)\s*\{", body)):
        raise ValueError("Expected a complete receiver followed by a section divider")
    return body[:divider.start()]


def read_source(root: Path, relative: Path) -> bytes:
    path = root / relative
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"Expected a regular checkout file at {relative.as_posix()}")
    return path.read_bytes()


def compiler() -> str:
    override = os.environ.get("CXX")
    for name in ([override] if override else ["c++", "g++", "clang++", "cl", "clang-cl"]):
        program = shutil.which(name)
        if program:
            return os.path.abspath(program)
    raise ValueError("Set CXX to a C++ compiler executable without flags")


def run(checkout: Path) -> int:
    root = checkout.resolve()
    method = receiver(read_source(root, CHAT))
    header = read_source(root, HEADER)
    cxx = compiler()
    with tempfile.TemporaryDirectory(prefix="studio-routing-") as folder:
        stage = Path(folder)
        (stage / "receiver.inc").write_bytes(method)
        (stage / HEADER.name).write_bytes(header)
        (stage / "Unicode.h").touch()  # The harness supplies the text types.
        (stage / "routing.cpp").write_text(HARNESS, encoding="ascii")
        exe = stage / ("routing.exe" if os.name == "nt" else "routing")
        if Path(cxx).stem.lower() in {"cl", "clang-cl"}:
            args = ["/nologo", "/EHsc", "/W4", "routing.cpp", "/Fe" + exe.name]
        else:
            args = ["-std=c++98", "-Wall", "-Wextra", "-pedantic-errors", "routing.cpp", "-o", exe.name]
        subprocess.run([cxx, *args], cwd=stage, check=True, timeout=60)
        result = subprocess.run([str(exe)], cwd=stage, timeout=10)
        if result.returncode not in (0, 1):
            raise ValueError("Routing executable terminated abnormally")
        return result.returncode


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--client-checkout", required=True, type=Path, help="Trusted client-tools checkout root")
    args = parser.parse_args(argv)
    try:
        return run(args.client_checkout)
    except ValueError as exc:
        print(exc, file=sys.stderr)
    except subprocess.CalledProcessError:
        print("Routing harness compilation failed", file=sys.stderr)
    except subprocess.TimeoutExpired:
        print("Routing check timed out", file=sys.stderr)
    except OSError as exc:
        print(f"Cannot run routing check ({exc.strerror})", file=sys.stderr)
    return 2


# Keep this optional harness in the Python module so the standard source ZIP,
# wheel and Docker build all use the same fixture without any client files.
HARNESS = r"""
#include <iostream>
#include <string>

typedef unsigned int uint32;
namespace Unicode
{
    typedef std::wstring String;
    String narrowToWide(char const *value)
    {
        std::string const text(value);
        return String(text.begin(), text.end());
    }
}

#include "CuiSystemMessageManagerData.h"

typedef CuiSystemMessageManagerData Message;
typedef Unicode::String Text;

CuiSystemMessageManagerData::CuiSystemMessageManagerData(uint32 f, Text const &raw, Text const &data)
    : flags(f), msg(raw), oob(data), translated(L"Localized notice"), gcwBaseAnnouncement(false)
{}

namespace ClientTextManager
{
    enum TextType { TT_systemMessage };
    Text colorAndFilterText(Text const &text, TextType type, bool filter)
    {
        return type == TT_systemMessage && !filter ? L"styled " + text : Text();
    }
}

struct SwgCuiChatWindow
{
    enum ChannelId { CT_gcw, CT_quest, CT_systemMessage };
    int writes;
    ChannelId channel;
    Text output;

    SwgCuiChatWindow() : writes(0), channel(CT_systemMessage) {}
    void onSystemMessageReceived(Message const &msg);
    void appendTextToChannel(ChannelId id, Text const &value)
    {
        ++writes;
        channel = id;
        output = value;
    }
};

#include "receiver.inc"

typedef SwgCuiChatWindow Window;
int checks = 0;
int failures = 0;

void check(Text const &label, uint32 flags, Text const &raw, Window::ChannelId expected,
           Text const &data = L"", bool base = false)
{
    Message message(flags, raw, data);
    message.gcwBaseAnnouncement = base;
    if (raw.empty())
        message.translated = L"[GCW Leaderboard] Player rank changed";
    Text const expectedText = L"styled " + message.translated;
    Window window;
    window.onSystemMessageReceived(message);
    ++checks;
    if (window.writes != 1 || window.channel != expected || window.output != expectedText)
    {
        std::wcerr << L"FAIL " << label << L'\n';
        ++failures;
    }
}

int main()
{
    Text const prefix = L"[GCW Leaderboard] ";
    Text const factions[] = {L"Imperial", L"Rebel"};
    Text const subjects[] = {L"character", L"guild", L"city"};
    Text const updates[] = {L" entered at #1.", L" moved from #2 to #1."};
    for (int f = 0; f < 2; ++f)
        for (int s = 0; s < 3; ++s)
            for (int u = 0; u < 2; ++u)
            {
                Text const notice = prefix + factions[f] + L" " + subjects[s] + updates[u];
                check(notice, Message::F_personal, notice, Window::CT_gcw);
            }

    Text const rank = prefix + L"Player rank changed";
    Window::ChannelId const normal = Window::CT_systemMessage;
    check(L"ordinary", Message::F_personal, L"Fish caught", normal);
    check(L"untagged", Message::F_personal, L"Player rank changed", normal);
    check(L"misplaced prefix", Message::F_personal, L"News " + rank, normal);
    check(L"missing space", Message::F_personal, L"[GCW Leaderboard]Notice", normal);
    check(L"wrong case", Message::F_personal, L"[gcw Leaderboard] Notice", normal);
    check(L"out of band", Message::F_personal, rank, normal, L"metadata");
    check(L"broadcast", Message::F_broadcast, rank, normal);
    check(L"chat box only", Message::F_chatBoxOnly, rank, normal);
    check(L"quest", Message::F_quest, L"Quest updated", Window::CT_quest);
    check(L"tagged quest", Message::F_quest, rank, Window::CT_quest);
    check(L"public quest", Message::F_quest | Message::F_broadcast, rank, Window::CT_quest);
    check(L"public base", Message::F_broadcast, L"Base notice", Window::CT_gcw, L"data", true);
    check(L"base before quest", Message::F_quest, L"Base notice", Window::CT_gcw, L"", true);
    check(L"translated tag only", Message::F_personal, L"", normal);

    std::cout << "System message routing: " << checks - failures << "/" << checks << " passed\n";
    return failures ? 1 : 0;
}
"""


if __name__ == "__main__":
    raise SystemExit(main())
