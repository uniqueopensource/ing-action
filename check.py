"""Read only explicitly selected, local ING documents. Never execute manifest tasks."""
from __future__ import annotations
import hashlib
import os
import stat
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
import venv
from pathlib import Path

MAX_MANIFEST = 4 * 1024 * 1024
MAX_SNAPSHOT = 64 * 1024 * 1024
RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {
    f"{prefix}{digit}" for prefix in ("com", "lpt") for digit in "123456789¹²³"
}
ACTION_PATH = Path(__file__).resolve().parent
REQUIREMENTS = ACTION_PATH / "requirements.txt"
WHEEL_NAME = "uniqueoss_ing-0.1.2-py3-none-any.whl"
WHEEL_URL = "https://files.pythonhosted.org/packages/f1/db/d4b702ce98ada2d4cca68d6c84e722459323ee92163114ca37b027c4761c/" + WHEEL_NAME
WHEEL_SHA256 = "f48163307302a6386db11196866b06b0d1dabfc4457db69924554188f0e2c9c0"
VERSION = b"ING 0.1.2"

class CheckError(Exception):
    pass

def rejected(st: os.stat_result) -> bool:
    return stat.S_ISLNK(st.st_mode) or bool(
        getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )

def safe_parts(value: str, suffix: str) -> list[str]:
    if not value or len(value) > 512 or unicodedata.normalize("NFC", value) != value:
        raise CheckError("Invalid selected file path")
    parts = value.split("/")
    for component in parts:
        if (
            component in {"", ".", ".."}
            or component.endswith((".", " "))
            or any(ord(c) < 32 or c in '\\:<>|"*?' for c in component)
            or component.split(".")[0].rstrip(" ").casefold() in RESERVED
            or len(component.encode("utf-8")) > 255
            or len(component.encode("utf-16-le")) // 2 > 255
        ):
            raise CheckError("Invalid selected file path")
    if not parts[-1].endswith(suffix):
        raise CheckError("Selected file extension does not match")
    return parts

def read_selected(workspace: Path, value: str, suffix: str, limit: int) -> bytes:
    """Require relative, regular workspace file and reject symlink/reparse components."""
    try:
        parts = safe_parts(value, suffix)
        if not workspace.is_absolute() or rejected(workspace.lstat()):
            raise CheckError("Workspace root is unavailable")
        root = workspace.resolve(strict=True)
        current = root
        for i, part in enumerate(parts):
            current = current / part
            metadata = current.lstat()
            if rejected(metadata):
                raise CheckError("Selected paths must not traverse symlinks or reparse points")
            final = i == len(parts) - 1
            if not final and not stat.S_ISDIR(metadata.st_mode):
                raise CheckError("Selected path contains a non-directory")
            if final and (not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit):
                raise CheckError("Selected document must be a regular file within the byte limit")
        current.resolve(strict=True).relative_to(root)
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(current, flags), "rb") as stream:
            actual = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(actual.st_mode)
                or (actual.st_dev, actual.st_ino) != (metadata.st_dev, metadata.st_ino)
                or actual.st_size > limit
            ):
                raise CheckError("Selected document changed during inspection")
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise CheckError("Selected document exceeds byte limit")
        return data
    except (OSError, UnicodeError, ValueError) as exc:
        raise CheckError("Cannot safely read selected workspace document") from exc

def clean_env(stage: Path) -> dict[str, str]:
    # Do not propagate GitHub tokens, INPUT_* values, Python import paths or user pip settings.
    keys = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "LANG", "LC_ALL")
    env = {k: os.environ[k] for k in keys if k in os.environ}
    env.update({"HOME": str(stage), "USERPROFILE": str(stage), "TMP": str(stage), "TEMP": str(stage),
                "TMPDIR": str(stage), "PIP_CONFIG_FILE": os.devnull})
    # No proxies or other arbitrary inherited environment variables are forwarded to subprocesses.
    return env

def run_quiet(args: list[str], stage: Path, timeout: int) -> subprocess.CompletedProcess[bytes]:
    # Never emit child output: it can contain document content or GitHub workflow-command text.
    return subprocess.run(args, cwd=stage, env=clean_env(stage),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=timeout, check=False)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # The wheel URL is immutable and does not need redirects.
        raise CheckError("Unexpected redirect from the pinned wheel URL")

def download_wheel(stage: Path) -> Path:
    expected = f"uniqueoss-ing @ {WHEEL_URL} --hash=sha256:{WHEEL_SHA256}"
    if REQUIREMENTS.read_text(encoding="utf-8").strip() != expected:
        raise CheckError("Unexpected pinned wheel metadata")
    try:
        # Use the runner's normal HTTPS trust/proxy configuration, without weakening
        # certificate checks. No user-supplied URL, credentials or redirects.
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(WHEEL_URL, timeout=30) as result:
            data = result.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024 or hashlib.sha256(data).hexdigest() != WHEEL_SHA256:
            raise CheckError("Pinned wheel checksum mismatch")
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        raise CheckError("Pinned wheel download failed") from exc
    wheel = stage / WHEEL_NAME
    wheel.write_bytes(data)
    return wheel

def install_engine(stage: Path) -> Path:
    wheel = download_wheel(stage)
    local_requirements = stage / "verified-wheel.txt"
    local_requirements.write_text(f"./{wheel.name} --hash=sha256:{WHEEL_SHA256}\n", encoding="utf-8")
    envdir = stage / "venv"
    # No source package, build isolation, indexes, or transitive dependencies.
    # Install only the already downloaded and SHA256-verified official wheel.
    # ensurepip only installs the Python runtime's own bundled pip.
    proc = run_quiet([sys.executable, "-I", "-m", "venv", str(envdir)], stage, 120)
    if proc.returncode:
        raise CheckError("Could not create the isolated Python environment")
    python = envdir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    proc = run_quiet([str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                      "--no-input", "--no-cache-dir", "install", "--no-index", "--no-deps",
                      "--only-binary=:all:", "--require-hashes", "-r", str(local_requirements)], stage, 180)
    if proc.returncode:
        raise CheckError("Pinned ING wheel installation failed")
    version = run_quiet([str(python), "-I", "-m", "ing.cli", "--version"], stage, 30)
    if version.returncode or version.stdout.strip() != VERSION:
        raise CheckError("Unexpected ING package version")
    return python

def validate_documents(python: Path, stage: Path, manifest: bytes, snapshot: bytes | None) -> None:
    # Copy only the selected documents to a private temporary directory.
    # Commands validate and verify don't traverse manifest source/artifact paths.
    manifest_file = stage / "selected.ing"
    manifest_file.write_bytes(manifest)
    result = run_quiet([str(python), "-I", "-m", "ing.cli", "validate", str(manifest_file)], stage, 60)
    if result.returncode:
        raise CheckError("Selected ING manifest did not pass validation")
    if snapshot is not None:
        snapshot_file = stage / "selected.json"
        snapshot_file.write_bytes(snapshot)
        result = run_quiet([str(python), "-I", "-m", "ing.cli", "verify", str(snapshot_file)], stage, 60)
        if result.returncode:
            raise CheckError("Selected ING snapshot did not pass checksum and structure verification")

def main() -> int:
    try:
        if sys.version_info < (3, 10):
            raise CheckError("Python 3.10 or newer is required")
        workspace = Path(os.environ["GITHUB_WORKSPACE"])
        runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        if not runner_temp.is_dir():
            raise CheckError("Runner temporary directory is unavailable")
        chosen = read_selected(workspace, os.environ.get("ING_SELECTED_MANIFEST", ""), ".ing", MAX_MANIFEST)
        selected_snapshot = os.environ.get("ING_SELECTED_SNAPSHOT", "")
        evidence = read_selected(workspace, selected_snapshot, ".json", MAX_SNAPSHOT) if selected_snapshot else None
        with tempfile.TemporaryDirectory(prefix="ing-action-", dir=runner_temp) as directory:
            stage = Path(directory)
            python = install_engine(stage)
            validate_documents(python, stage, chosen, evidence)
        # GitHub output values are fixed strings only, never document contents or paths.
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as stream:
            stream.write("manifest-status=valid\n")
            stream.write("snapshot-status=" + ("checksum-and-structure-valid" if evidence is not None else "not-checked") + "\n")
        print("ING manifest valid." + (" Snapshot checksum and structure valid; not proof of authenticity." if evidence is not None else " Snapshot not checked."))
        return 0
    except CheckError as exc:
        print(f"ING action failed: {exc}", file=sys.stderr)
        return 1
    except (OSError, KeyError, ValueError, subprocess.TimeoutExpired) as exc:
        # Keep exception strings (which may contain paths or input contents) private.
        print("ING action failed: runner setup, file access, or timeout.", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
