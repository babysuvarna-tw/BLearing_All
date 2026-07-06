from __future__ import annotations

import asyncio
from typing import Optional

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from remidio_v1 import config


def _default_headers() -> dict[str, str]:
    headers: dict[str, str] = {
        "X-MCP-Toolsets": "repos",
        "X-MCP-Readonly": "true",
    }
    if config.GIT_MCP_TOKEN:
        headers["Authorization"] = f"Bearer {config.GIT_MCP_TOKEN}"
    return headers


def _rest_token() -> str:
    return config.GITHUB_TOKEN or config.GIT_MCP_TOKEN


class GitHubMCPClient:
    def __init__(self, url: str) -> None:
        self.url = url
        self.headers = _default_headers()
        self._cache: dict[tuple[str, str, str, Optional[str]], str] = {}

    def get_file_contents(
        self,
        *,
        owner: str,
        repo: str,
        path: str,
        ref: Optional[str] = None,
    ) -> Optional[str]:
        key = (owner, repo, path, ref)
        if key in self._cache:
            return self._cache[key]

        try:
            text = asyncio.run(
                self._get_file_contents_async(owner=owner, repo=repo, path=path, ref=ref)
            )
        except Exception:
            text = None

        if not text:
            text = self._get_file_contents_rest(owner=owner, repo=repo, path=path, ref=ref)

        if text is not None:
            self._cache[key] = text
        return text

    async def _get_file_contents_async(
        self,
        *,
        owner: str,
        repo: str,
        path: str,
        ref: Optional[str],
    ) -> Optional[str]:
        args = {"owner": owner, "repo": repo, "path": path}
        if ref:
            args["ref"] = ref

        async with streamablehttp_client(self.url, headers=self.headers) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool("get_file_contents", args)

        if not result or not result.content:
            return None

        text_parts = []
        for item in result.content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(item.get("text", ""))
        return "".join(text_parts).strip() if text_parts else None

    def _get_file_contents_rest(
        self,
        *,
        owner: str,
        repo: str,
        path: str,
        ref: Optional[str],
    ) -> Optional[str]:
        token = _rest_token()
        if not token:
            return None
        url = f"https://api.github.com/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref} if ref else None
        headers = {
            "Accept": "application/vnd.github.raw",
            "Authorization": f"Bearer {token}",
        }
        try:
            response = httpx.get(url, headers=headers, params=params, timeout=20)
        except Exception:
            return None
        if response.status_code == 404 and ref:
            default_branch = self._get_repo_default_branch_rest(owner=owner, repo=repo)
            if default_branch and default_branch != ref:
                params = {"ref": default_branch}
                try:
                    response = httpx.get(url, headers=headers, params=params, timeout=20)
                except Exception:
                    return None
        if response.status_code != 200:
            return None
        return response.text.strip()

    def _get_repo_default_branch_rest(self, *, owner: str, repo: str) -> Optional[str]:
        token = _rest_token()
        if not token:
            return None
        url = f"https://api.github.com/repos/{owner}/{repo}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
        }
        try:
            response = httpx.get(url, headers=headers, timeout=20)
        except Exception:
            return None
        if response.status_code != 200:
            return None
        data = response.json()
        branch = data.get("default_branch")
        return branch if isinstance(branch, str) and branch.strip() else None

    def list_repo_tree_paths(
        self,
        *,
        owner: str,
        repo: str,
        ref: Optional[str],
        limit: int = 500,
    ) -> list[str]:
        token = _rest_token()
        if not token:
            return []
        branch = ref or self._get_repo_default_branch_rest(owner=owner, repo=repo)
        if not branch:
            return []
        url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
        }
        params = {"recursive": "1"}
        try:
            response = httpx.get(url, headers=headers, params=params, timeout=20)
        except Exception:
            return []
        if response.status_code != 200:
            return []
        data = response.json()
        tree = data.get("tree", [])
        paths: list[str] = []
        for item in tree:
            if not isinstance(item, dict):
                continue
            path = item.get("path")
            if isinstance(path, str) and path:
                paths.append(path)
            if len(paths) >= limit:
                break
        return paths
