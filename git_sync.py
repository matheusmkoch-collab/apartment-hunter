"""Commits and pushes the bot's own state files, retrying on conflicts.

Several workflows (Tier 1, Tier 2, Discovery) can push to the same repository
at nearly the same time. Without rebase+retry here, those pushes collide and
a run that did real work shows up as a red "failed" run in Actions.
"""
import subprocess
import time

MAX_RETRIES = 6
RETRY_PAUSE_SECONDS = 10


def _run(args):
    return subprocess.run(args, capture_output=True, text=True)


def commit_and_push(paths, message):
    status = _run(["git", "status", "--porcelain", *paths])
    if not status.stdout.strip():
        return False  # nothing changed, nothing to push

    _run(["git", "add", *paths])
    commit = _run(["git", "commit", "-m", message])
    if commit.returncode != 0 and "nothing to commit" not in commit.stdout:
        raise RuntimeError(f"git commit failed: {commit.stdout}\n{commit.stderr}")

    for attempt in range(1, MAX_RETRIES + 1):
        pull = _run(["git", "pull", "--rebase"])
        if pull.returncode != 0:
            time.sleep(RETRY_PAUSE_SECONDS)
            continue
        push = _run(["git", "push"])
        if push.returncode == 0:
            return True
        time.sleep(RETRY_PAUSE_SECONDS)

    raise RuntimeError(f"git push failed after {MAX_RETRIES} attempts")
