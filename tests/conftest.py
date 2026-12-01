import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "private_addon_sync" / "app"))


def git(*args, cwd=None):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd, check=True, capture_output=True,
    )


class Remote:
    """A bare repo at <root>/<owner>/<name>.git plus a working copy to push from."""

    def __init__(self, root: Path, repo: str):
        self.bare = root / f"{repo}.git"
        self.work = root / "work" / repo
        self.bare.parent.mkdir(parents=True, exist_ok=True)
        git("init", "--quiet", "--bare", "-b", "main", str(self.bare))
        self.work.mkdir(parents=True)
        git("init", "--quiet", "-b", "main", cwd=self.work)
        git("remote", "add", "origin", self.bare.as_uri(), cwd=self.work)

    def commit(self, files: dict[str, str | None], message="change"):
        for name, content in files.items():
            path = self.work / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
        git("add", "-A", cwd=self.work)
        git("commit", "--quiet", "-m", message, cwd=self.work)
        git("push", "--quiet", "origin", "HEAD:main", cwd=self.work)
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.work, check=True, capture_output=True, text=True
        ).stdout.strip()


@pytest.fixture
def remotes(tmp_path):
    root = tmp_path / "remote"
    made = {}

    def make(repo):
        made[repo] = Remote(root, repo)
        return made[repo]

    make.base = root.as_uri()
    return make
