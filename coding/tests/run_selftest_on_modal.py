"""Run the svloop hook self-test (coding/tests/svloop_selftest.sh) in a Modal sandbox.

    python coding/tests/run_selftest_on_modal.py

Needs the `modal` package and a Modal token; makes no model calls. Prints one PASS/FAIL line per check.
"""
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
app = modal.App.lookup("cs329z-sandbox-smoke", create_if_missing=True)
img = (modal.Image.debian_slim().apt_install("git").pip_install("pytest")
       .add_local_file(HERE.parent / "tooling" / "svloop.py", "/opt/svloop/svloop.py", copy=True)
       .add_local_file(HERE / "svloop_selftest.sh", "/opt/svloop/selftest.sh", copy=True))
sb = modal.Sandbox.create(app=app, image=img, timeout=300)
p = sb.exec("bash", "/opt/svloop/selftest.sh")
print(p.stdout.read())
print(p.stderr.read()[-1500:])
p.wait()
sb.terminate()
