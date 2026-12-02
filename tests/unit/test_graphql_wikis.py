import json
from typing import Any

import httpx
import pytest

import gitlab
from gitlab.v4.objects.graphql import WikiPage, WikiPagesConnection


def wiki_pages_response(
    nodes: list[dict[str, Any]], has_next_page: bool, end_cursor: str | None
) -> dict[str, Any]:
    return {
        "data": {
            "project": {
                "wikiPages": {
                    "pageInfo": {"hasNextPage": has_next_page, "endCursor": end_cursor},
                    "nodes": nodes,
                }
            }
        }
    }


class FakeServer:
    """Answers wikiPages requests by slicing a list of pages by ``after``."""

    def __init__(self, pages: list[dict[str, Any]]) -> None:
        self.pages = pages
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        variables = body["variables"]
        start = 0 if variables["after"] is None else int(variables["after"])
        size = variables.get("first") or len(self.pages) or 1
        end = start + size
        has_next_page = end < len(self.pages)
        return httpx.Response(
            200,
            json=wiki_pages_response(
                self.pages[start:end],
                has_next_page,
                str(end) if has_next_page else None,
            ),
        )


def graphql_client(handler: Any) -> gitlab.GraphQL:
    return gitlab.GraphQL(
        "https://gitlab.example.com",
        token="private_token",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


@pytest.fixture
def wikis() -> list[dict[str, Any]]:
    return [
        {"slug": "home", "title": "Home"},
        {"slug": "docs/setup", "title": "Docs setup"},
        {"slug": "faq", "title": "FAQ"},
    ]


@pytest.fixture
def gl_with(monkeypatch: pytest.MonkeyPatch, gl: gitlab.Gitlab) -> Any:
    def _install(handler: Any) -> gitlab.Gitlab:
        monkeypatch.setattr(gl, "_graphql", graphql_client(handler))
        monkeypatch.setattr(gl, "_graphql_token", "private_token")
        return gl

    return _install


def test_wikis_iterates_over_all_pages(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    gl = gl_with(FakeServer(wikis))
    pages = list(gl.wikis("group/project", page_size=2))
    assert [page.slug for page in pages] == ["home", "docs/setup", "faq"]
    assert all(isinstance(page, WikiPage) for page in pages)


def test_wikis_is_a_wiki_pages_connection(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    gl = gl_with(FakeServer(wikis))
    connection = gl.wikis("group/project")
    assert isinstance(connection, WikiPagesConnection)
    assert connection.path == ("project", "wikiPages")


def test_wikis_fetches_one_page_per_request(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    gl = gl_with(server)
    list(gl.wikis("group/project", page_size=2))

    assert len(server.requests) == 2
    assert server.requests[0]["variables"] == {
        "fullPath": "group/project",
        "first": 2,
        "after": None,
    }
    assert server.requests[1]["variables"] == {
        "fullPath": "group/project",
        "first": 2,
        "after": "2",
    }


def test_wikis_sends_no_page_size_by_default(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    gl = gl_with(server)
    list(gl.wikis("group/project"))
    assert "first" not in server.requests[0]["variables"]


def test_wikis_requests_optional_fields(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    gl = gl_with(server)
    gl.wikis("group/project", content=True, web_url=True).fetch_page()
    document = " ".join(server.requests[0]["query"].split())
    assert "slug title content webUrl" in document
    assert document.count("slug") == 1


def test_wikis_exposes_the_page_fields(gl_with: Any, wikis: list[dict[str, Any]]):
    pages = [dict(wikis[0], content="# Home", webUrl="https://example.com/home")]
    pages.extend(wikis[1:])
    gl = gl_with(FakeServer(pages))
    first = next(iter(gl.wikis("group/project", content=True, web_url=True)))
    assert first.slug == "home"
    assert first.title == "Home"
    assert first.content == "# Home"
    assert first.web_url == "https://example.com/home"
    assert first.asdict()["title"] == "Home"
    assert "WikiPage" in repr(first)


def test_wikis_raises_when_the_project_is_missing(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"project": None}})

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabParsingError, match="project.wikiPages"):
        list(gl.wikis("group/project"))


def test_wikis_raises_without_the_graphql_dependencies(
    monkeypatch: pytest.MonkeyPatch, gl: gitlab.Gitlab
):
    monkeypatch.setattr(gitlab.client, "_GQL_INSTALLED", False)
    with pytest.raises(ImportError, match="python-gitlab\\[graphql\\]"):
        gl.wikis("group/project")
