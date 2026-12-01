"""Minimal GitHub REST client for the pull request panel."""

from __future__ import annotations

import json
from typing import Any

import aiohttp


class GitHubError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class GitHub:
    def __init__(self, session: aiohttp.ClientSession, token: str, api: str = "https://api.github.com") -> None:
        self.session = session
        self.token = token
        self.api = api.rstrip("/")
        self._login: str | None = None

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        async with self.session.request(method, self.api + path, headers=headers, **kwargs) as resp:
            text = await resp.text()
            data = json.loads(text) if text else None
            if resp.status >= 400:
                message = data.get("message") if isinstance(data, dict) else None
                raise GitHubError(resp.status, message or resp.reason or "GitHub request failed")
            return data

    async def login(self) -> str:
        if self._login is None:
            self._login = (await self._request("GET", "/user"))["login"]
        return self._login

    async def repo(self, repo: str) -> dict:
        return await self._request("GET", f"/repos/{repo}")

    async def head_sha(self, repo: str, ref: str) -> str:
        return (await self._request("GET", f"/repos/{repo}/commits/{ref}"))["sha"]

    async def pulls(self, repo: str) -> list[dict]:
        return await self._request("GET", f"/repos/{repo}/pulls", params={"state": "open", "per_page": "50"})

    async def pull(self, repo: str, number: int) -> dict:
        return await self._request("GET", f"/repos/{repo}/pulls/{number}")

    async def pull_files(self, repo: str, number: int) -> list[dict]:
        files: list[dict] = []
        for page in range(1, 31):  # GitHub caps this list at 3000 files
            batch = await self._request(
                "GET", f"/repos/{repo}/pulls/{number}/files", params={"per_page": "100", "page": str(page)}
            )
            files += batch
            if len(batch) < 100:
                break
        return files

    async def approve(self, repo: str, number: int, body: str = "") -> dict:
        payload = {"event": "APPROVE"}
        if body:
            payload["body"] = body
        return await self._request("POST", f"/repos/{repo}/pulls/{number}/reviews", json=payload)

    async def merge(self, repo: str, number: int, method: str = "merge") -> dict:
        return await self._request("PUT", f"/repos/{repo}/pulls/{number}/merge", json={"merge_method": method})

    async def close(self, repo: str, number: int) -> dict:
        return await self._request("PATCH", f"/repos/{repo}/pulls/{number}", json={"state": "closed"})
