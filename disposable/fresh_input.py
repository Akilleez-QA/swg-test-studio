"""One real foreground Enter World action on the assigned fresh client."""
import re
import time
from types import FunctionType

import enter616
from swg_test_studio.pull_board import fingerprint, require


MODES = {"Controller-P03-727":"medic725", "Controller-P01-77":"palace723",
         "W3-1002-scout":"scout1002", "Controller-P02-89":"jedi89"}
FIELDS = ("id", "tester", "slot", "attempt", "scope", "generation", "digest", "actor_binding")
ERR = "Use one current foreground Enter World action for this fresh actor."


def select(task, guard):
    """No daemon, pipe, confirmation by proxy or legacy role. No approval grant."""
    case = task.get("id")
    standard = case in MODES and task["mode"] == MODES[case]
    paired = (case == "Controller-P09-400" and task["mode"] == "burst400"
              and task["tester"] == "W2" and task.get("role") in ("actor", "partner"))
    solo = (case == "Controller-P09-68" and task["mode"] in ("cache68imperial", "cache68rebel")
            and task["tester"] == "W7" and task.get("role") == "actor")
    require((standard or paired or solo) and task["scope766"] == "C766AUTO" and task["kind"] == "ordinary"
            and task["plan_kind"] == "protocol" and task["scene"] == "tatooine"
            and task["tester"] in ("W2", "W3", "W7", "W8") and re.fullmatch("qa(0[1-9]|10)", task["slot"])
            and type(task["expires"]) is int and re.fullmatch("[0-9a-f]{32}", task["attempt"])
            and int(task["attempt"], 16) and all(re.fullmatch("[0-9a-f]{64}", task[k]) and int(task[k], 16)
            for k in ("scope", "generation", "digest", "actor_binding")), ERR)
    pin = fingerprint(task)

    def current():
        require(guard() is not False and task["expires"] > time.time() and fingerprint(task) == pin, ERR)
        return True

    # Retain the verified foreground and signal controls. Replace only the
    # old W3 prompt in a private function namespace, never process globals.
    prompt = ("{} {} | Enter World for {}. Press Return within 20 seconds. Any other key cancels.\n"
              .format(task["tester"], task["slot"], task["id"])).encode("ascii")
    enter = FunctionType(enter616.enter.__code__, dict(vars(enter616), _PROMPT=prompt))
    enter("tester", current)
    processed = time.time_ns() // 1_000_000
    current()
    return dict({k: task[k] for k in FIELDS}, control="enter-world", event="keypress",
                source="tester", processed=processed)
