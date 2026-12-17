#!/usr/bin/env python3
"""Restricted SSH command on the website server for reviewed directory patches."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SITE = Path("/srv/ltrc/website")
CONFIG = Path.home() / ".local/lib/ltrc-profiles"
REMOTE = "git@github.com:ltrc/ltrc.github.io.git"
PEOPLE = "content/people.yaml"


def run(*args, cwd, **kwargs):
    return subprocess.run(args, cwd=cwd, check=True, text=True, **kwargs)


def publish(request, work):
    number = request["id"]
    if not re.fullmatch(r"[0-9]+", number):
        raise ValueError("Invalid submission ID")
    title = f"Apply reviewed LTRC profile request {number}"
    run("git", "clone", "--quiet", "--single-branch", "--branch", "main", REMOTE, ".", cwd=work)
    previous = run("git", "log", "--fixed-strings", "--grep=" + title, "--format=%s",
                   "--", PEOPLE, cwd=work, capture_output=True)
    if title not in previous.stdout.splitlines():
        roster = work / PEOPLE
        if hashlib.sha256(roster.read_bytes()).hexdigest() != request["base"]:
            print("Roster changed. Review the new diff before approving again.")
            return 42
        run("git", "apply", "--include=" + PEOPLE, "--whitespace=error", "-",
            input=request["patch"], cwd=work)
        if not roster.is_file() or roster.is_symlink():
            raise ValueError("Expected a regular directory file")
        run("npm", "ci", "--no-audit", "--no-fund", cwd=work)
        run("npm", "run", "build", cwd=work)
        run("git", "-c", "user.name=LTRC Profile Publisher", "-c",
            "user.email=profile-publisher@users.noreply.github.com",
            "commit", "-m", title, "--", PEOPLE, cwd=work)
        run("git", "push", "origin", "HEAD:main", cwd=work)
    run("bash", "scripts/deploy-server.sh", cwd=SITE)
    return 0


def main():
    os.environ["GIT_SSH_COMMAND"] = (
        f"ssh -i {CONFIG}/github -o IdentitiesOnly=yes -o BatchMode=yes "
        f"-o UserKnownHostsFile={CONFIG}/known_hosts -o StrictHostKeyChecking=yes"
    )
    request = json.loads(sys.stdin.buffer.read(1048576))
    with (CONFIG / "publish.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory() as directory:
            return publish(request, Path(directory))


if __name__ == "__main__":
    sys.exit(main())
