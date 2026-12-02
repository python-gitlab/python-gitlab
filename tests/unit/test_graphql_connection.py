import json
from typing import Any

import httpx
import pytest

import gitlab
from gitlab.graphql import GraphQLConnection

DOCUMENT = """
query($fullPath: ID!, $first: Int, $after: String) {
  project(fullPath: $fullPath) {
    wikiPages(first: $first, after: $after) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        slug
        title
      }
    }
  }
}
"""

DEVICES_DOCUMENT = """
query($after: String, $first: Int) {
  runners {
    nodes {
      id
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""


def devices_response(
    ids: list[int], has_next_page: bool, end_cursor: str | None
) -> dict[str, Any]:
    return {
        "data": {
            "runners": {
                "nodes": [{"id": id_} for id_ in ids],
                "pageInfo": {"hasNextPage": has_next_page, "endCursor": end_cursor},
            }
        }
    }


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


def wiki_pages(gl: gitlab.Gitlab, variables: dict[str, Any], **kwargs: Any) -> Any:
    return GraphQLConnection(
        gl.graphql, DOCUMENT, variables, path=("project", "wikiPages"), **kwargs
    )


def test_gitlab_has_no_graphql_client_by_default(gl: gitlab.Gitlab):
    assert gl._graphql is None


def test_graphql_property_uses_the_token_and_url(gl: gitlab.Gitlab):
    assert gl.graphql._token == "private_token"
    assert gl.graphql._url == "http://localhost/api/graphql"


def test_graphql_property_is_created_once(gl: gitlab.Gitlab):
    assert gl.graphql is gl.graphql


def test_graphql_property_follows_a_changed_token(gl: gitlab.Gitlab):
    first = gl.graphql
    gl.private_token = "other_token"
    assert gl.graphql is not first
    assert gl.graphql._token == "other_token"


def test_graphql_property_uses_the_oauth_token(gl: gitlab.Gitlab):
    gl.private_token = None
    gl.oauth_token = "oauth_token"
    assert gl.graphql._token == "oauth_token"


def test_graphql_property_follows_a_changed_oauth_token(gl: gitlab.Gitlab):
    gl.private_token = None
    gl.oauth_token = "oauth_token"
    first = gl.graphql
    gl.oauth_token = "other_oauth_token"
    assert gl.graphql is not first
    assert gl.graphql._token == "other_oauth_token"


def test_graphql_property_uses_no_token_without_credentials(gl: gitlab.Gitlab):
    gl.private_token = None
    assert gl.graphql._token == ""


def test_closing_the_connection_closes_the_graphql_client(gl: gitlab.Gitlab):
    client = gl.graphql
    gl.__exit__()
    assert gl._graphql is None
    assert client._http_client.is_closed


def test_closing_the_connection_without_a_graphql_client(gl: gitlab.Gitlab):
    gl.__exit__()
    assert gl._graphql is None


def test_connection_iterates_over_all_pages(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    gl = gl_with(FakeServer(wikis))
    pages = list(wiki_pages(gl, {"fullPath": "group/project"}, page_size=2))
    assert [page["slug"] for page in pages] == ["home", "docs/setup", "faq"]


def test_connection_fetches_one_page_per_request(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    gl = gl_with(server)
    list(wiki_pages(gl, {"fullPath": "group/project"}, page_size=2))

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


def test_connection_stops_when_a_page_is_empty(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    class EmptySecondPage(FakeServer):
        def __call__(self, request: httpx.Request) -> httpx.Response:
            response = super().__call__(request)
            if len(self.requests) == 2:
                return httpx.Response(200, json=wiki_pages_response([], True, "3"))
            return response

    gl = gl_with(EmptySecondPage(wikis))
    pages = list(wiki_pages(gl, {"fullPath": "group/project"}, page_size=2))
    assert [page["slug"] for page in pages] == ["home", "docs/setup"]


def test_connection_sends_no_page_size_by_default(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    gl = gl_with(server)
    list(wiki_pages(gl, {"fullPath": "group/project"}))
    assert "first" not in server.requests[0]["variables"]


def test_connection_limits_the_page_size(gl_with: Any, wikis: list[dict[str, Any]]):
    server = FakeServer(wikis)
    gl = gl_with(server)
    wiki_pages(gl, {"fullPath": "group/project"}, page_size=1000).fetch_page()
    assert server.requests[0]["variables"]["first"] == 100


def test_connection_keeps_its_variables(gl_with: Any, wikis: list[dict[str, Any]]):
    server = FakeServer(wikis)
    gl = gl_with(server)
    variables = {"fullPath": "group/project"}
    connection = wiki_pages(gl, variables, page_size=10)
    connection.fetch_page()
    assert variables == {"fullPath": "group/project"}
    assert connection.variables["after"] is None


def test_connection_keeps_the_nodes(gl_with: Any, wikis: list[dict[str, Any]]):
    gl = gl_with(FakeServer(wikis))
    connection = wiki_pages(gl, {"fullPath": "group/project"}, page_size=2)
    list(connection)
    assert len(connection) == 3
    assert [page["slug"] for page in connection.nodes] == ["home", "docs/setup", "faq"]
    assert connection.page_info == {"hasNextPage": False, "endCursor": None}


def test_connection_builds_the_entries(gl_with: Any, wikis: list[dict[str, Any]]):
    gl = gl_with(FakeServer(wikis))
    connection = wiki_pages(
        gl, {"fullPath": "group/project"}, build=lambda page: page["title"].upper()
    )
    assert list(connection) == ["HOME", "DOCS SETUP", "FAQ"]


def test_connection_shows_its_path(gl_with: Any, wikis: list[dict[str, Any]]):
    gl = gl_with(FakeServer(wikis))
    connection = wiki_pages(gl, {"fullPath": "group/project"}, page_size=2)
    connection.fetch_page()
    assert repr(connection) == "<GraphQLConnection project.wikiPages nodes=2>"
    assert connection.path == ("project", "wikiPages")


def test_connection_has_no_entries_before_the_first_page(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    connection = wiki_pages(gl_with(FakeServer(wikis)), {"fullPath": "group/project"})
    assert len(connection) == 0
    assert connection.nodes == []


def test_connection_does_not_refetch_the_last_page(
    gl_with: Any, wikis: list[dict[str, Any]]
) -> None:
    server = FakeServer(wikis)
    connection = wiki_pages(
        gl_with(server), {"fullPath": "group/project"}, page_size=10
    )
    list(connection)
    assert connection.fetch_page() == []
    assert len(server.requests) == 1


def test_connection_raises_when_the_connection_is_missing(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"project": None}})

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabParsingError, match="project.wikiPages"):
        list(wiki_pages(gl, {"fullPath": "group/project"}))


def test_connection_raises_without_nodes(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"data": {"project": {"wikiPages": {"pageInfo": {}}}}}
        )

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabParsingError, match="has to request nodes"):
        list(wiki_pages(gl, {"fullPath": "group/project"}))


def test_connection_raises_without_a_cursor(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=wiki_pages_response([{"slug": "home", "title": "Home"}], True, None),
        )

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabParsingError, match="without a cursor"):
        list(wiki_pages(gl, {"fullPath": "group/project"}))


def test_connection_accepts_a_page_without_page_info(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": {"project": {"wikiPages": {"nodes": [{"slug": "home"}]}}}},
        )

    connection = wiki_pages(gl_with(handler), {"fullPath": "group/project"})
    assert connection.fetch_page() == [{"slug": "home"}]
    assert connection.page_info == {}


def test_connection_raises_on_graphql_errors(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": {"project": None},
                "errors": [{"message": "The resource does not exist"}],
            },
        )

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabGraphQLError) as error:
        list(wiki_pages(gl, {"fullPath": "group/project"}))
    assert error.value.errors == [{"message": "The resource does not exist"}]


def test_connection_raises_on_http_errors(gl_with: Any):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    gl = gl_with(handler)
    with pytest.raises(gitlab.GitlabAuthenticationError):
        list(wiki_pages(gl, {"fullPath": "group/project"}))


def test_connection_serves_any_connection_of_the_schema(gl_with: Any):
    """A connection with no path below a project, selecting entries by name."""
    server = FakeServer([{"slug": "home", "title": "Home"}])
    gl = gl_with(server)
    connection = GraphQLConnection(
        gl.graphql,
        DOCUMENT,
        {"fullPath": "group/project"},
        path=("project", "wikiPages"),
        end_cursor="after",
        page_size_variable="first",
    )
    assert list(connection) == [{"slug": "home", "title": "Home"}]
    assert server.requests[0]["variables"] == {
        "fullPath": "group/project",
        "after": None,
    }


def test_connection_uses_custom_variable_names(gl_with: Any):
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json=devices_response([1, 2], False, None))

    connection = GraphQLConnection(
        gl_with(handler).graphql,
        DEVICES_DOCUMENT,
        path=("runners",),
        page_size=1,
        end_cursor="cursor",
        page_size_variable="limit",
    )
    assert list(connection) == [{"id": 1}, {"id": 2}]
    assert sent[0]["variables"] == {"cursor": None, "limit": 1}


def test_execute_query_returns_the_data(gl: gitlab.Gitlab):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"currentUser": {"name": "Jane"}}})

    client = graphql_client(handler)
    assert client.execute_query("query { currentUser { name } }", {}) == {
        "currentUser": {"name": "Jane"}
    }


def test_execute_query_accepts_a_connection(gl_with: Any, wikis: list[dict[str, Any]]):
    gl = gl_with(FakeServer(wikis))
    connection = wiki_pages(gl, {"fullPath": "group/project"})
    data = gl.graphql.execute_query(connection, connection.variables)
    assert data["project"]["wikiPages"]["nodes"] == wikis


def test_execute_passes_the_document_and_variables(gl: gitlab.Gitlab):
    sent: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"data": {"currentUser": {"name": "Jane"}}})

    client = graphql_client(handler)
    client.execute_query("query($x: Int) { currentUser { name } }", {"x": 1})
    assert sent[0]["query"] == "query ($x: Int) {\n  currentUser {\n    name\n  }\n}"
    assert sent[0]["variables"] == {"x": 1}


def test_execute_query_keeps_fields_named_data_and_errors(gl: gitlab.Gitlab):
    """gql unwraps the envelope, so data and errors are field names of the
    caller's selection and must be left alone."""
    payload = {"data": {"data": {"name": "Jane"}, "errors": [{"message": "field"}]}}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = graphql_client(handler)
    assert client.execute_query("query { data errors }", {}) == payload["data"]


def test_execute_query_raises_when_the_data_is_not_a_mapping(gl: gitlab.Gitlab):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [1, 2, 3]})

    with pytest.raises(gitlab.GitlabParsingError, match="returned no data"):
        graphql_client(handler).execute_query("query { currentUser { name } }", {})
