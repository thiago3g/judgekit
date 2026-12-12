"""Runs *inside* the sandbox subprocess. Not imported by the parent.

Protocol: stdin = one JSON line {"nonce", "entrypoint", "calls", "case_timeout"}.
It contains call arguments only; expected values never enter the sandbox.
Results are printed to the real stdout as ``<nonce> <json>`` after the solution is imported.
The nonce is read before the solution is imported and is not stored in a module global.
"""

import io
import json
import os
import signal
import sys
import traceback
from typing import Any


def _alarm(_signum: int, _frame: Any) -> None:
    raise TimeoutError("case timed out")


def main() -> None:
    real_stdout = sys.stdout
    request = json.loads(sys.stdin.readline())
    nonce = request["nonce"]
    del request["nonce"]
    sys.stdout = io.StringIO()  # swallow prints from the solution
    sys.stdin = io.StringIO()

    outputs: list[dict[str, Any]] = []
    sys.path.insert(0, os.getcwd())  # -I drops cwd from sys.path
    try:
        import solution  # type: ignore[import-not-found]

        fn = getattr(solution, request["entrypoint"])
    except SyntaxError:
        print(nonce + " " + json.dumps({"fatal": "syntax_error"}), file=real_stdout)
        return
    except BaseException:
        err = traceback.format_exc(limit=3)[-500:]
        print(nonce + " " + json.dumps({"fatal": "import_error", "error": err}), file=real_stdout)
        return

    signal.signal(signal.SIGALRM, _alarm)
    for args in request["calls"]:
        signal.setitimer(signal.ITIMER_REAL, request["case_timeout"])
        try:
            value = fn(*args)
            json.dumps(value)  # must be JSON-serialisable
            outputs.append({"ok": True, "value": value})
        except TimeoutError:
            outputs.append({"ok": False, "error": "timeout"})
        except BaseException as exc:  # solutions may raise anything
            outputs.append({"ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    print(nonce + " " + json.dumps({"outputs": outputs}), file=real_stdout)


if __name__ == "__main__":
    main()
