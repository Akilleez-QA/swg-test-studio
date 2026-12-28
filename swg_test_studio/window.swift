// macOS 14+. Capture one previously approved Wine window only. No input,
// display-wide fallback, window enumeration output or permission prompts.
import AppKit
import ScreenCaptureKit
import ImageIO
import CryptoKit

struct Binding: Decodable {
    let pid: Int32
    let window: UInt32
    let launch_ms: Int64
    let width: Int
    let height: Int
    let executable: String
    let title_sha256: String
}

enum Denied: Error { case mismatch }

@main
struct ScopedCapture {
    @MainActor static func locate(_ expected: Binding) async throws -> SCWindow {
        guard CGPreflightScreenCaptureAccess(), expected.pid > 0, expected.window > 0,
              (64...4096).contains(expected.width), (64...4096).contains(expected.height),
              let app = NSRunningApplication(processIdentifier: expected.pid),
              let date = app.launchDate, !app.isTerminated, app.isActive,
              Int64(date.timeIntervalSince1970 * 1000) == expected.launch_ms,
              app.executableURL?.path == expected.executable else { throw Denied.mismatch }
        let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
        let matches = content.windows.filter { $0.windowID == expected.window &&
            $0.owningApplication?.processID == expected.pid && $0.isOnScreen && $0.windowLayer == 0 }
        guard matches.count == 1, let win = matches.first, let title = win.title, !title.isEmpty,
              SHA256.hash(data: Data(title.utf8)).map({String(format:"%02x", $0)}).joined() == expected.title_sha256,
              win.frame.width == CGFloat(expected.width), win.frame.height == CGFloat(expected.height)
            else { throw Denied.mismatch }
        return win
    }

    @MainActor static func main() async {
        do {
            let input = FileHandle.standardInput.readDataToEndOfFile()
            let frame: CGImage
            let offline = CommandLine.arguments.dropFirst().first == "decode"
            if offline {
                guard input.count <= 50331648, let source = CGImageSourceCreateWithData(input as CFData, nil),
                      CGImageSourceGetCount(source) == 1,
                      let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
                      let w = props[kCGImagePropertyPixelWidth] as? Int, w > 0, w <= 4096,
                      let h = props[kCGImagePropertyPixelHeight] as? Int, h > 0, h <= 4096,
                      (props[kCGImagePropertyOrientation] as? Int ?? 1) == 1,
                      let decoded = CGImageSourceCreateImageAtIndex(source, 0, nil),
                      decoded.width == w, decoded.height == h
                      else { throw Denied.mismatch }
                frame = decoded
                var size = [UInt32(w).bigEndian, UInt32(h).bigEndian]
                size.withUnsafeMutableBytes { FileHandle.standardOutput.write(Data($0)) }
            } else {
                guard input.count <= 4096 else { throw Denied.mismatch }
                let b = try JSONDecoder().decode(Binding.self, from: input)
                let win = try await locate(b)
                let filter = SCContentFilter(desktopIndependentWindow: win)
                let config = SCStreamConfiguration()
                config.width = b.width
                config.height = b.height
                config.showsCursor = false
                config.ignoreShadowsSingleWindow = true
                frame = try await SCScreenshotManager.captureImage(contentFilter: filter, configuration: config)
                let after = try await locate(b)
                guard win.frame == after.frame, frame.width == b.width, frame.height == b.height
                    else { throw Denied.mismatch }
            }
            let b = frame
            guard let space = CGColorSpace(name: CGColorSpace.sRGB) else { throw Denied.mismatch }
            var rgb = Data(capacity: b.width * b.height * 3)
            var pixels = [UInt8](repeating: 0, count: b.width * b.height * 4)
            try pixels.withUnsafeMutableBytes { ptr in
                guard let ctx = CGContext(data: ptr.baseAddress, width: b.width, height: b.height,
                    bitsPerComponent: 8, bytesPerRow: b.width * 4, space: space,
                    bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue)
                    else { throw Denied.mismatch }
                ctx.draw(frame, in: CGRect(x: 0, y: 0, width: b.width, height: b.height))
            }
            for i in stride(from: 0, to: pixels.count, by: 4) { rgb.append(contentsOf: pixels[i..<(i+3)]) }
            FileHandle.standardOutput.write(rgb)
        } catch { exit(1) }
    }
}
