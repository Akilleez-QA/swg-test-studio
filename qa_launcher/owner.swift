import Foundation
import LocalAuthentication
import Darwin

// A new system authorization for this operation only. No password handling.
guard CommandLine.arguments.count == 3,
      CommandLine.arguments[2].range(of: "^W1(,W2)?(,W3)?(,W8)?$", options: .regularExpression) != nil,
      CommandLine.arguments[1].range(of: "^[a-f0-9]{16}$", options: .regularExpression) != nil
else { exit(2) }
let context = LAContext()
context.localizedCancelTitle = "Cancel recovery"
var failure: NSError?
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &failure) else { exit(3) }
let reason = "Recover Studio board " + CommandLine.arguments[1] +
    " on this Mac. Replace " + CommandLine.arguments[2] + " workflow selections only. Old access will stop."
context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { ok, _ in
    exit(ok ? 0 : 4)
}
dispatchMain()
