"""Build the extension for this Python interpreter."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
env = dict(os.environ, PYO3_PYTHON=sys.executable)
if sys.platform == "darwin":
    env["RUSTFLAGS"] = env.get("RUSTFLAGS", "") + " -C link-arg=-undefined -C link-arg=dynamic_lookup"
subprocess.run(["cargo", "build", "--release", "--locked", "-p", "pouncer-native"],
               cwd=root, env=env, check=True)
name = {"win32": "_pouncer.dll", "darwin": "lib_pouncer.dylib"}.get(sys.platform, "lib_pouncer.so")
target = Path(env.get("CARGO_TARGET_DIR", "target"))
dest = root / "pouncer" / ("_pouncer.pyd" if os.name == "nt" else "_pouncer.abi3.so")
shutil.copyfile(root / target / "release" / name, dest)
subprocess.run([sys.executable, "-c", "from pouncer._pouncer import Processor"],
               cwd=root, check=True)
