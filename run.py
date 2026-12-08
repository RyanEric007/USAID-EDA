"""Refresh the dashboard's public data, then start Streamlit."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

PROJECT = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("USAID_CACHE", PROJECT / ".usaid-cache")).expanduser().resolve()
OWNER = "kevinnbass"
ANALYSIS = "usaid-files-analysis"
DATA = "usaid-files-data"
SEED = ("fe8d1666158f52fb9ef892b96d2fe444e1f058d0", "4ff51c3ec4a80bb3b843967123325e883c994ea4")
FILES = {
    ANALYSIS: ("activities/activities.tsv", "activities/activity_rows.tsv"),
    DATA: ("usaid_files.sqlite",),
}
SHA = r"[0-9a-f]{40}"


def head(repo):
    result = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{OWNER}/{repo}.git", "HEAD"],
        check=True, capture_output=True, text=True, timeout=25,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    commit, _, _ = result.stdout.partition("\t")
    if not re.fullmatch(SHA, commit):
        raise ValueError(f"Could not determine the latest commit for {repo}.")
    return commit


def fetch(repo, commit, name, root):
    path = root / repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://raw.githubusercontent.com/{OWNER}/{repo}/{commit}/{name}"
    with urlopen(url, timeout=30) as source, path.open("wb") as target:
        shutil.copyfileobj(source, target)
    return path


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def manifest_hashes(path):
    hashes = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        checksum, separator, name = line.partition("  ")
        if separator and re.fullmatch(r"[0-9a-f]{64}", checksum):
            hashes[name] = checksum
    return hashes


def verified_fetch(repo, commit, name, root, hashes):
    path = fetch(repo, commit, name, root)
    if digest(path) != hashes.get(name):
        raise ValueError(f"Checksum mismatch for {repo}/{name}.")
    return path


def snapshot(analysis_commit, data_commit):
    key = f"{analysis_commit}-{data_commit}"
    destination = CACHE / key
    if destination.is_dir():
        return destination

    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        root = Path(temporary) / "snapshot"
        analysis_manifest = fetch(ANALYSIS, analysis_commit, "MANIFEST.sha256", root)
        analysis_hashes = manifest_hashes(analysis_manifest)
        pin = verified_fetch(ANALYSIS, analysis_commit, "DATA_PIN.txt", root, analysis_hashes)
        expected = re.search(
            r"^sha256 of its MANIFEST\.sha256: ([a-f0-9]{64})$",
            pin.read_text(encoding="utf-8"), re.MULTILINE,
        )
        data_manifest = fetch(DATA, data_commit, "MANIFEST.sha256", root)
        if expected is None or digest(data_manifest) != expected[1]:
            raise ValueError("The analysis and data revisions do not match the upstream data pin.")
        for repo, commit, hashes in [
            (ANALYSIS, analysis_commit, analysis_hashes),
            (DATA, data_commit, manifest_hashes(data_manifest)),
        ]:
            for name in FILES[repo]:
                verified_fetch(repo, commit, name, root, hashes)

        try:
            root.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
    return destination


def last_verified():
    pointer = CACHE / "current"
    if pointer.is_file():
        key = pointer.read_text(encoding="utf-8").strip()
        if re.fullmatch(f"{SHA}-{SHA}", key) and (CACHE / key).is_dir():
            return CACHE / key
    return None


def refresh():
    CACHE.mkdir(parents=True, exist_ok=True)
    try:
        current = snapshot(head(ANALYSIS), head(DATA))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Upstream refresh unavailable: {error}", file=sys.stderr, flush=True)
        current = last_verified()
        if current is None:
            print("Trying the known compatible upstream revisions.", flush=True)
            current = snapshot(*SEED)
        message = "Live refresh unavailable. Showing a verified snapshot."
    else:
        message = "Verified against the current upstream revisions."

    with tempfile.TemporaryDirectory(dir=CACHE) as temporary:
        pointer = Path(temporary) / "current"
        pointer.write_text(current.name, encoding="utf-8")
        pointer.replace(CACHE / "current")
    return current, message


def main():
    environment = os.environ.copy()
    if not environment.get("USAID_ROOT"):
        try:
            root, message = refresh()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Could not prepare the dashboard data: {error}", file=sys.stderr)
            return 1
        print(message, flush=True)
        environment.update(USAID_ROOT=str(root), USAID_UPDATE_STATUS=message)
    return subprocess.call(
        [sys.executable, "-m", "streamlit", "run", str(PROJECT / "app.py"),
         "--server.address", "127.0.0.1", *sys.argv[1:]],
        env=environment,
    )


if __name__ == "__main__":
    sys.exit(main())
