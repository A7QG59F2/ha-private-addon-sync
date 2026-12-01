from addonsync.sync import MARKER, Syncer

ADDON = 'name: Demo\nversion: "1.0.0"\nslug: demo\n'


def make_syncer(tmp_path, remotes, reloads=None):
    async def reload_store():
        if reloads is not None:
            reloads.append(1)

    return Syncer(
        "secret-token",
        tmp_path / "data" / "repos",
        tmp_path / "addons",
        tmp_path / "data" / "state.json",
        remote_base=remotes.base,
        reload_store=reload_store,
    )


async def test_installs_addon_folders_and_reloads(tmp_path, remotes):
    remote = remotes("me/private")
    sha = remote.commit({"demo/config.yaml": ADDON, "demo/Dockerfile": "FROM x\n", "README.md": "hi"})
    reloads = []
    syncer = make_syncer(tmp_path, remotes, reloads)

    results = await syncer.sync([{"repo": "me/private"}])

    assert results["me/private"] == {"ok": True, "changed": True, "addons": ["demo"], "skipped": []}
    dest = tmp_path / "addons" / "demo"
    assert (dest / "config.yaml").read_text() == ADDON
    assert (dest / MARKER).read_text().strip() == "me/private"
    assert not (tmp_path / "addons" / "README.md").exists()
    assert syncer.state["me/private"]["sha"] == sha
    assert reloads == [1]


async def test_second_sync_without_changes_does_not_reload(tmp_path, remotes):
    remotes("me/private").commit({"demo/config.yaml": ADDON})
    reloads = []
    syncer = make_syncer(tmp_path, remotes, reloads)
    await syncer.sync([{"repo": "me/private"}])

    results = await syncer.sync([{"repo": "me/private"}])

    assert results["me/private"]["changed"] is False
    assert reloads == [1]


async def test_update_mirrors_changes_and_deletions(tmp_path, remotes):
    remote = remotes("me/private")
    remote.commit({"demo/config.yaml": ADDON, "demo/old.txt": "x", "demo/sub/a.txt": "a"})
    syncer = make_syncer(tmp_path, remotes)
    await syncer.sync([{"repo": "me/private"}])

    new = ADDON.replace("1.0.0", "1.1.0")
    sha = remote.commit({"demo/config.yaml": new, "demo/old.txt": None, "demo/sub/a.txt": "b"})
    results = await syncer.sync([{"repo": "me/private"}])

    dest = tmp_path / "addons" / "demo"
    assert results["me/private"]["changed"] is True
    assert (dest / "config.yaml").read_text() == new
    assert not (dest / "old.txt").exists()
    assert (dest / "sub" / "a.txt").read_text() == "b"
    assert (dest / MARKER).exists()
    assert syncer.state["me/private"]["sha"] == sha


async def test_root_level_addon_named_after_repo(tmp_path, remotes):
    remotes("me/solo-addon").commit({"config.yaml": ADDON})
    syncer = make_syncer(tmp_path, remotes)

    results = await syncer.sync([{"repo": "me/solo-addon"}])

    assert results["me/solo-addon"]["addons"] == ["solo-addon"]
    assert (tmp_path / "addons" / "solo-addon" / "config.yaml").exists()
    assert not (tmp_path / "addons" / "solo-addon" / ".git").exists()


async def test_leaves_hand_copied_folder_alone(tmp_path, remotes):
    remotes("me/private").commit({"demo/config.yaml": ADDON})
    manual = tmp_path / "addons" / "demo"
    manual.mkdir(parents=True)
    (manual / "config.yaml").write_text("mine")
    syncer = make_syncer(tmp_path, remotes)

    results = await syncer.sync([{"repo": "me/private"}])

    assert results["me/private"]["addons"] == []
    assert "already exists" in results["me/private"]["skipped"][0]
    assert (manual / "config.yaml").read_text() == "mine"


async def test_same_folder_name_from_two_repos(tmp_path, remotes):
    remotes("me/one").commit({"demo/config.yaml": ADDON})
    remotes("me/two").commit({"demo/config.yaml": "other"})
    syncer = make_syncer(tmp_path, remotes)

    results = await syncer.sync([{"repo": "me/one"}, {"repo": "me/two"}])

    assert results["me/two"]["skipped"] == ["demo: already installed from me/one"]
    assert (tmp_path / "addons" / "demo" / "config.yaml").read_text() == ADDON


async def test_missing_repo_reports_error(tmp_path, remotes):
    syncer = make_syncer(tmp_path, remotes)

    results = await syncer.sync([{"repo": "me/nope"}])

    assert results["me/nope"]["ok"] is False
    assert syncer.state["me/nope"]["error"]
    assert "secret-token" not in results["me/nope"]["error"]


async def test_branch_option(tmp_path, remotes):
    remote = remotes("me/private")
    remote.commit({"demo/config.yaml": ADDON})
    from conftest import git

    git("checkout", "--quiet", "-b", "dev", cwd=remote.work)
    (remote.work / "demo" / "config.yaml").write_text("dev")
    git("commit", "--quiet", "-am", "dev", cwd=remote.work)
    git("push", "--quiet", "origin", "dev", cwd=remote.work)
    syncer = make_syncer(tmp_path, remotes)

    await syncer.sync([{"repo": "me/private", "branch": "dev"}])

    assert (tmp_path / "addons" / "demo" / "config.yaml").read_text() == "dev"
