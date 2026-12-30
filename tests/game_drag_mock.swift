import CoreGraphics

// Exercise only the planner and mock sink. No window lookup or OS events.
@main
struct MockDrag {
    @MainActor static func main() {
        let target = GameDrag.Window(pid: 42, number: 11, launchMillis: 1,
            executable: "/mock/wine", frame: CGRect(x: -200,y: 100,width: 1024,height: 800),
            content: CGRect(x: 12,y: 40,width: 1000,height: 740))
        let points = [CGPoint(x: 100,y: 80), CGPoint(x: 102,y: 85), CGPoint(x: 105,y: 81)]
        var sent: [(CGEventType, CGPoint, Int64, Int64)] = []
        var checks = 0
        func attempt(_ path: [CGPoint], revoke: Int = -1, fail: Int = -1) -> GameDrag.Outcome {
            checks = 0
            sent.removeAll()
            return GameDrag.perform(target, path: path, current: {
                checks += 1
                return checks != revoke
            }, send: {
                if checks == fail { return false }
                sent.append(($0,$1,$2,$3))
                return true
            })
        }
        precondition(attempt(points) == .posted && checks == 4)
        precondition(sent.map{$0.0} == [.leftMouseDown,.leftMouseDragged,.leftMouseDragged,.leftMouseUp])
        precondition(sent.map{$0.2} == [0,2,3,0] && sent.map{$0.3} == [0,5,-4,0])
        precondition(sent.first!.1 == CGPoint(x: -100,y: 180) && sent.last!.1 == CGPoint(x: -95,y: 181))
        for invalid in [CGPoint(x: 11,y: 88),CGPoint(x: 120,y: 30),CGPoint(x: 1000,y: 100)] {
            precondition(attempt(points + [invalid]) == .denied && checks == 0 && sent.isEmpty)
        }
        precondition(attempt(points,revoke: 1) == .denied && sent.isEmpty)
        for n in 2...4 {
            precondition(attempt(points,revoke: n) == .releaseUnconfirmed && sent.count == n-1)
            precondition(attempt(points,fail: n) == .releaseUnconfirmed && sent.count == n-1)
        }
        print("Mock drag passed")
    }
}
