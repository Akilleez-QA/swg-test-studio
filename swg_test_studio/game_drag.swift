// Compile into the authorized Mac tester host. No executable or focus controls.
import AppKit
import ApplicationServices

@MainActor
enum GameDrag {
    struct Window {
        let pid: pid_t
        let number: CGWindowID
        let launchMillis: Int64
        let executable: String
        let frame: CGRect     // Quartz screen points, top-left origin
        let content: CGRect   // previously verified game client area, window-local
    }

    enum Outcome: Equatable { case denied, releaseUnconfirmed, posted }

    // The caller already holds exclusive foreground input for this exact window
    // throughout the gesture. An active process alone cannot prove that lease.
    static func post(_ window: Window, path: [CGPoint],
                     ownsForegroundInput: (Window) -> Bool) -> Outcome {
        perform(window, path: path, current: {
            ownsForegroundInput(window) && matches(window)
        }, send: { kind, point, dx, dy in
            guard let event = CGEvent(mouseEventSource: nil, mouseType: kind,
                                      mouseCursorPosition: point, mouseButton: .left) else { return false }
            event.flags = []
            for field: CGEventField in [.mouseEventWindowUnderMousePointer,
                                        .mouseEventWindowUnderMousePointerThatCanHandleThisEvent] {
                event.setIntegerValueField(field, value: Int64(window.number))
            }
            event.setIntegerValueField(.mouseEventDeltaX, value: dx)
            event.setIntegerValueField(.mouseEventDeltaY, value: dy)
            event.setIntegerValueField(.mouseEventClickState, value: 1)
            event.postToPid(window.pid)
            return true
        })
    }

    private static func matches(_ window: Window) -> Bool {
        guard CGPreflightPostEventAccess(), AXIsProcessTrusted(),
              let app = NSRunningApplication(processIdentifier: window.pid),
              app.isActive, !app.isTerminated, app.executableURL?.path == window.executable,
              let launch = app.launchDate,
              Int64(launch.timeIntervalSince1970 * 1000) == window.launchMillis,
              let info = CGWindowListCopyWindowInfo(.optionIncludingWindow, window.number)
                as? [[String: Any]], info.count == 1 else { return false }
        let row = info[0]
        guard row[kCGWindowNumber as String] as? UInt32 == window.number,
              row[kCGWindowOwnerPID as String] as? Int32 == window.pid,
              row[kCGWindowOwnerName as String] as? String == "wine",
              row[kCGWindowName as String] as? String == "Star Wars Galaxies",
              row[kCGWindowIsOnscreen as String] as? Bool == true,
              row[kCGWindowLayer as String] as? Int == 0,
              let bounds = row[kCGWindowBounds as String] as? [String: Any],
              CGRect(dictionaryRepresentation: bounds as CFDictionary) == window.frame
        else { return false }
        return true
    }

    // Validate the entire gesture before pressing. Only issue up while still
    // authorized, never send recovery events to a replacement window.
    static func perform(_ window: Window, path: [CGPoint], current: () -> Bool,
                        send: (CGEventType, CGPoint, Int64, Int64) -> Bool) -> Outcome {
        let size = window.frame.size
        guard window.pid > 0, window.number > 0, window.launchMillis > 0,
              window.executable.hasPrefix("/"),
              ["wine","wine64","wine-preloader","wine64-preloader"].contains(
                (window.executable as NSString).lastPathComponent.lowercased()),
              window.frame.origin.x.isFinite, window.frame.origin.y.isFinite,
              abs(size.width - 1024) <= 2, abs(size.height - 800) <= 3,
              window.content.size.width > 0, window.content.size.height > 0,
              CGRect(origin: .zero, size: size).contains(window.content),
              (2...512).contains(path.count), path.first != path.last,
              zip(path, path.dropFirst()).allSatisfy({ abs($0.x - $1.x) <= 800 && abs($0.y - $1.y) <= 700 }),
              path.allSatisfy({ window.content.contains($0) &&
                  (10...1014).contains($0.x) && (37...790).contains($0.y) &&
                  $0.x.rounded() == $0.x && $0.y.rounded() == $0.y })
        else { return .denied }
        var previous = path[0]
        for i in 0...path.count {
            let next = i == path.count ? previous : path[i]
            let kind: CGEventType = i == 0 ? .leftMouseDown :
                (i == path.count ? .leftMouseUp : .leftMouseDragged)
            let point = CGPoint(x: window.frame.minX + next.x, y: window.frame.minY + next.y)
            guard current(), send(kind, point, Int64(next.x-previous.x), Int64(next.y-previous.y))
            else { return i == 0 ? .denied : .releaseUnconfirmed }
            previous = next
        }
        return .posted
    }
}
