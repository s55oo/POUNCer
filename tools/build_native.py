"""Build the extension for this Python interpreter."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
env = dict(os.environ, PYO3_PYTHON=sys.executable)
if sys.platform == "darwin":
    env["RUSTFLAGS"] = env.get("RUSTFLAGS", "") + " -C link-arg=-undefined -C link-arg=dynamic_lookup"
build = subprocess.run(["cargo", "build", "--release", "--locked", "-p", "pouncer-native",
                        "--message-format=json-render-diagnostics"],
                       cwd=root, env=env, check=True, stdout=subprocess.PIPE)
messages = map(json.loads, build.stdout.splitlines())
artifact, = (Path(f) for m in messages if m["reason"] == "compiler-artifact"
             and m["target"]["name"] == "_pouncer" for f in m["filenames"]
             if Path(f).suffix in (".dll", ".so", ".dylib"))
dest = root / "pouncer" / ("_pouncer.pyd" if os.name == "nt" else "_pouncer.abi3.so")
# Never overwrite a mapped extension in place (especially on signed macOS builds).
with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
    staging = Path(tmp) / dest.name
    shutil.copyfile(artifact, staging)
    try:
        os.replace(staging, dest)
    except PermissionError as exc:
        if os.name != "nt":
            raise
        raise SystemExit(f"Cannot replace {dest}. Close any POUNCer source instances "
                         f"using the extension, then rebuild. {exc}") from exc
subprocess.run([sys.executable, "-c", "from pouncer._pouncer import Processor"],
               cwd=root, check=True)
