import pytest
from aiohttp import web

from addonsync.web import create_app

PULL = {
    "number": 7,
    "title": "Add streaks",
    "body": "Adds streak badges.\n<script>alert(1)</script>",
    "user": {"login": "someone"},
    "draft": False,
    "state": "open",
    "merged": False,
    "mergeable": True,
    "head": {"ref": "feature"},
    "base": {"ref": "main"},
    "updated_at": "2026-11-20T10:00:00Z",
    "html_url": "https://github.com/me/private/pull/7",
    "additions": 3,
    "deletions": 1,
    "changed_files": 1,
}


@pytest.fixture
async def github(aiohttp_server):
    calls = []

    async def handler(request):
        calls.append((request.method, request.path, await request.text()))
        path = request.path
        if request.headers.get("Authorization") != "Bearer tok":
            return web.json_response({"message": "Bad credentials"}, status=401)
        if path == "/user":
            return web.json_response({"login": "me"})
        if path == "/repos/me/private":
            return web.json_response({"default_branch": "main"})
        if path.startswith("/repos/me/private/commits/"):
            return web.json_response({"sha": "f" * 40})
        if path == "/repos/me/private/pulls":
            return web.json_response([PULL])
        if path == "/repos/me/private/pulls/7" and request.method == "GET":
            return web.json_response(PULL)
        if path == "/repos/me/private/pulls/7/files":
            return web.json_response([{
                "filename": "demo/app.py", "status": "modified", "additions": 3, "deletions": 1,
                "patch": "@@ -1,2 +1,4 @@\n-a\n+b\n+c\n+d\n e",
            }])
        if path == "/repos/me/private/pulls/7/reviews":
            return web.json_response({"id": 1})
        if path == "/repos/me/private/pulls/7/merge":
            return web.json_response({"sha": "a" * 40, "merged": True})
        if path == "/repos/me/private/pulls/7" and request.method == "PATCH":
            return web.json_response({**PULL, "state": "closed"})
        if path.startswith("/repos/me/broken"):
            return web.json_response({"message": "Not Found"}, status=404)
        return web.json_response({"message": "unexpected"}, status=500)

    app = web.Application()
    app.router.add_route("*", "/{tail:.*}", handler)
    server = await aiohttp_server(app)
    server.calls = calls
    return server


@pytest.fixture
async def client(aiohttp_client, github, tmp_path, remotes):
    remotes("me/private").commit({"demo/config.yaml": 'name: Demo\nversion: "1.0.0"\nslug: demo\n'})
    options = {
        "github_token": "tok",
        "repositories": [{"repo": "me/private"}, {"repo": "me/broken", "branch": "main"}],
        "sync_interval_minutes": 0,
    }
    app = create_app(
        options, tmp_path / "data", tmp_path / "addons",
        api=str(github.make_url("")), remote_base=remotes.base, background_sync=False,
    )
    c = await aiohttp_client(app)
    c.tmp_path = tmp_path
    return c


async def test_state_lists_repos_pulls_and_errors(client):
    resp = await client.get("/api/state")
    assert resp.status == 200
    data = await resp.json()
    assert data["login"] == "me"
    good, broken = data["repos"]
    assert good["branch"] == "main"
    assert good["remote_sha"] == "f" * 40
    assert good["installed_sha"] is None
    assert good["pulls"][0]["number"] == 7
    assert good["pulls"][0]["author"] == "someone"
    assert broken["github_error"] == "Not Found"


async def test_pull_detail_includes_files(client):
    resp = await client.get("/api/repos/me/private/pulls/7")
    data = await resp.json()
    assert data["files"][0]["patch"].startswith("@@")
    assert data["is_own"] is False
    assert data["body"] == PULL["body"]


async def test_unconfigured_repo_is_rejected(client, github):
    resp = await client.get("/api/repos/other/repo/pulls/1")
    assert resp.status == 404
    resp = await client.post("/api/repos/other/repo/pulls/1/merge", json={})
    assert resp.status == 404
    assert not any("/other/" in path for _, path, _ in github.calls)


async def test_approve_merge_close(client, github):
    assert (await client.post("/api/repos/me/private/pulls/7/approve", json={})).status == 200
    resp = await client.post("/api/repos/me/private/pulls/7/merge", json={"method": "squash"})
    assert (await resp.json())["sha"] == "a" * 40
    assert (await client.post("/api/repos/me/private/pulls/7/close", json={})).status == 200

    sent = [(m, p, b) for m, p, b in github.calls if m != "GET"]
    assert sent[0] == ("POST", "/repos/me/private/pulls/7/reviews", '{"event": "APPROVE"}')
    assert sent[1] == ("PUT", "/repos/me/private/pulls/7/merge", '{"merge_method": "squash"}')
    assert sent[2] == ("PATCH", "/repos/me/private/pulls/7", '{"state": "closed"}')


async def test_bad_merge_method(client):
    resp = await client.post("/api/repos/me/private/pulls/7/merge", json={"method": "yolo"})
    assert resp.status == 400


async def test_github_errors_become_502(client):
    resp = await client.get("/api/repos/me/broken/pulls/1")
    assert resp.status == 502
    assert (await resp.json())["error"] == "Not Found"


async def test_sync_selected(client):
    resp = await client.post("/api/sync", json={"repos": ["me/private"]})
    data = await resp.json()
    assert data["results"]["me/private"]["addons"] == ["demo"]
    assert (client.tmp_path / "addons" / "demo" / "config.yaml").exists()

    state = await (await client.get("/api/state")).json()
    assert state["repos"][0]["addons"] == ["demo"]


async def test_sync_rejects_unconfigured(client):
    resp = await client.post("/api/sync", json={"repos": ["evil/repo"]})
    assert resp.status == 404


async def test_index_served(client):
    resp = await client.get("/")
    assert resp.status == 200
    assert "Add-on Sync" in await resp.text()
    assert (await client.get("/static/app.js")).status == 200
