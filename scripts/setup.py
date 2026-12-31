#!/usr/bin/env python3
"""One-time setup for /ramble. Safe to run again: it only does what is missing.

  python3 setup.py            check tools, make ~/ramble, download the best speech model (1.6 GB)
  python3 setup.py --small    same, with a smaller, faster, less accurate English model (490 MB)
  python3 setup.py --check    only report what is missing, change nothing
"""
import hashlib, os, platform, shutil, subprocess, sys, venv
from pathlib import Path

HOME = Path(os.environ.get("RAMBLE_HOME", "~/ramble")).expanduser()
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
MODELS = {   # name: (bytes, sha256)
    "ggml-large-v3-turbo.bin": (1624555275, "1fc70f774d38eb169993ac391eea357ef47c88757ef72ee5943879b7e8e2bc69"),
    "ggml-small.en.bin": (487614201, "c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d"),
}
HOW = {
    "Darwin": {"ffmpeg": "brew install ffmpeg", "whisper-cli": "brew install whisper-cpp"},
    "Windows": {"ffmpeg": "winget install Gyan.FFmpeg", "whisper-cli": "download whisper-bin-x64.zip from https://github.com/ggml-org/whisper.cpp/releases, unzip it, and add that folder to PATH"},
    "Linux": {"ffmpeg": "install ffmpeg 7.1 or newer", "whisper-cli": "build whisper.cpp: https://github.com/ggml-org/whisper.cpp"},
}.get(platform.system(), {})

check, small = "--check" in sys.argv, "--small" in sys.argv
if sys.version_info < (3, 9): sys.exit("needs Python 3.9 or newer")
missing = []

for tool in ("ffmpeg", "ffprobe", "whisper-cli"):
    if shutil.which(tool): print(f"ok       {tool}")
    else: missing.append(tool); print(f"MISSING  {tool}   ->  {HOW.get('ffmpeg' if tool == 'ffprobe' else tool, 'install it')}")
if shutil.which("ffmpeg"):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-h", "filter=scale"], capture_output=True, text=True).stdout
    if "out_transfer" not in out: print("WARNING  this ffmpeg is too old for iPhone HDR video. Update it to 7.1 or newer.")

py = HOME / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
def has_libs(): return py.exists() and subprocess.run([str(py), "-c", "import numpy, PIL"], capture_output=True).returncode == 0
if has_libs(): print("ok       python packages")
elif check: missing.append("packages"); print("MISSING  python packages  ->  run setup.py")
else:
    HOME.mkdir(parents=True, exist_ok=True)
    print("...      installing numpy and pillow into", HOME / ".venv")
    venv.create(HOME / ".venv", with_pip=True)
    subprocess.run([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "numpy", "pillow"], check=True)

have = [m for m in MODELS if (HOME / "models" / m).exists()]
if have and not (small and "ggml-small.en.bin" not in have): print("ok       speech model", ", ".join(have))
elif check: missing.append("model"); print("MISSING  speech model  ->  run setup.py")
else:
    name = "ggml-small.en.bin" if small else "ggml-large-v3-turbo.bin"; size, sha = MODELS[name]
    d = HOME / "models"; d.mkdir(parents=True, exist_ok=True); part = d / (name + ".part")
    if shutil.disk_usage(d).free < size * 1.2: sys.exit(f"not enough free disk space for the speech model ({size / 1e9:.1f} GB)")
    print(f"...      downloading {name} ({size / 1e9:.1f} GB), one time only", flush=True)
    subprocess.run(["curl", "-fL", "--retry", "3", "-C", "-", "-sS", "-o", str(part), URL + name], check=True)
    h = hashlib.sha256()
    with open(part, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    if h.hexdigest() != sha: part.unlink(); sys.exit("the download came through damaged, so I removed it. Run setup.py again.")
    part.rename(d / name); print("ok       speech model", name)

if missing: sys.exit("\nNot ready yet. Missing: " + ", ".join(missing))
print(f"\nReady. Your sessions and settings live in {HOME}")
print(f"Run it with: \"{py}\" \"{Path(__file__).resolve().parent / 'ramble.py'}\" --help")
