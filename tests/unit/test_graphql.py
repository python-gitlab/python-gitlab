import json
import pickle

import httpx2 as httpx
import httpx2_respx as respx
import pytest

import gitlab


@pytest.fixture(scope="module")
def api_url() -> str:
    return "https://gitlab.example.com/api/graphql"


@pytest.fixture
def gl_gql() -> gitlab.GraphQL:
    return gitlab.GraphQL("https://gitlab.example.com")


@pytest.fixture
def gl_async_gql() -> gitlab.AsyncGraphQL:
    return gitlab.AsyncGraphQL("https://gitlab.example.com")


def test_import_error_includes_message(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(gitlab.client, "_GQL_INSTALLED", False)
    with pytest.raises(ImportError, match="GraphQL client could not be initialized"):
        gitlab.GraphQL()


@pytest.mark.anyio
async def test_async_import_error_includes_message(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(gitlab.client, "_GQL_INSTALLED", False)
    with pytest.raises(ImportError, match="GraphQL client could not be initialized"):
        gitlab.AsyncGraphQL()


def test_graphql_as_context_manager_exits():
    with gitlab.GraphQL() as gl:
        assert isinstance(gl, gitlab.GraphQL)


@pytest.mark.anyio
async def test_async_graphql_as_context_manager_aexits():
    async with gitlab.AsyncGraphQL() as gl:
        assert isinstance(gl, gitlab.AsyncGraphQL)


def test_graphql_retries_on_429_response(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    url = "https://gitlab.example.com/api/graphql"
    responses = [
        httpx.Response(429, headers={"retry-after": "1"}),
        httpx.Response(
            200, json={"data": {"currentUser": {"id": "gid://gitlab/User/1"}}}
        ),
    ]
    respx_mock.post(url).mock(side_effect=responses)
    gl_gql.execute("query {currentUser {id}}")


@pytest.mark.anyio
async def test_async_graphql_retries_on_429_response(
    api_url: str, gl_async_gql: gitlab.AsyncGraphQL, respx_mock: respx.MockRouter
):
    responses = [
        httpx.Response(429, headers={"retry-after": "1"}),
        httpx.Response(
            200, json={"data": {"currentUser": {"id": "gid://gitlab/User/1"}}}
        ),
    ]
    respx_mock.post(api_url).mock(side_effect=responses)
    await gl_async_gql.execute("query {currentUser {id}}")


def test_graphql_raises_when_max_retries_exceeded(
    api_url: str, respx_mock: respx.MockRouter
):
    responses = [httpx.Response(502), httpx.Response(502), httpx.Response(502)]
    respx_mock.post(api_url).mock(side_effect=responses)

    gl_gql = gitlab.GraphQL(
        "https://gitlab.example.com", max_retries=1, retry_transient_errors=True
    )
    with pytest.raises(gitlab.GitlabHttpError):
        gl_gql.execute("query {currentUser {id}}")


@pytest.mark.anyio
async def test_async_graphql_raises_when_max_retries_exceeded(
    api_url: str, respx_mock: respx.MockRouter
):
    responses = [httpx.Response(502), httpx.Response(502), httpx.Response(502)]
    respx_mock.post(api_url).mock(side_effect=responses)

    gl_async_gql = gitlab.AsyncGraphQL(
        "https://gitlab.example.com", max_retries=1, retry_transient_errors=True
    )
    with pytest.raises(gitlab.GitlabHttpError):
        await gl_async_gql.execute("query {currentUser {id}}")


def test_graphql_raises_on_401_response(
    api_url: str, gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(api_url).mock(return_value=httpx.Response(401))
    with pytest.raises(gitlab.GitlabAuthenticationError):
        gl_gql.execute("query {currentUser {id}}")


@pytest.mark.anyio
async def test_async_graphql_raises_on_401_response(
    api_url: str, gl_async_gql: gitlab.AsyncGraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(api_url).mock(return_value=httpx.Response(401))
    with pytest.raises(gitlab.GitlabAuthenticationError):
        await gl_async_gql.execute("query {currentUser {id}}")


def test_graphql_raises_on_server_errors(
    api_url: str, gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(api_url).mock(
        return_value=httpx.Response(
            200,
            json={"data": None, "errors": [{"message": "The resource does not exist"}]},
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLError) as error:
        gl_gql.execute("query {currentUser {id}}")
    assert error.value.errors == [{"message": "The resource does not exist"}]
    assert "The resource does not exist" in str(error.value)


@pytest.mark.anyio
async def test_async_graphql_raises_on_server_errors(
    api_url: str, gl_async_gql: gitlab.AsyncGraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(api_url).mock(
        return_value=httpx.Response(
            200,
            json={"data": None, "errors": [{"message": "The resource does not exist"}]},
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLError) as error:
        await gl_async_gql.execute("query {currentUser {id}}")
    assert error.value.errors == [{"message": "The resource does not exist"}]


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

NESTED_DOCUMENT = """
query($fullPath: ID!, $first: Int, $after: String) {
  project(fullPath: $fullPath) {
    mergeRequest(iid: "1") {
      discussions(first: $first, after: $after) {
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          id
          notes(first: 1) {
            nodes {
              body
            }
          }
        }
      }
    }
  }
}
"""

WIKI_VARIABLES = {"fullPath": "group/project", "first": 2}


def wiki_pages_response(
    nodes: list[dict[str, str]], has_next_page: bool, end_cursor: str | None
) -> dict[str, object]:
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


def page(request: httpx.Request) -> httpx.Response:
    variables = json.loads(request.content)["variables"]
    size = variables["first"] or 2
    cursor = variables.get("after", variables.get("cursor"))
    start = int(cursor or 0)
    end = start + size
    nodes = [
        {"slug": slug, "title": slug.title()}
        for slug in ("home", "docs/setup", "faq")[start:end]
    ]
    has_next_page = end < 3
    return httpx.Response(
        200,
        json=wiki_pages_response(
            nodes, has_next_page, str(end) if has_next_page else None
        ),
    )


def paginate(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
) -> list[dict[str, str]]:
    respx_mock.post(gl_gql._url).mock(side_effect=page)
    return list(
        gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages"))
    )


def test_paginate_fetches_every_page(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    assert [entry["slug"] for entry in paginate(gl_gql, respx_mock)] == [
        "home",
        "docs/setup",
        "faq",
    ]


def test_paginate_requests_one_page_per_call(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    route = respx_mock.post(gl_gql._url).mock(side_effect=page)
    paginate(gl_gql, respx_mock)

    assert route.call_count == 2
    assert [json.loads(call.request.content)["variables"] for call in route.calls] == [
        {"fullPath": "group/project", "first": 2, "after": None},
        {"fullPath": "group/project", "first": 2, "after": "2"},
    ]


def test_paginate_keeps_the_variables_of_the_caller(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    variables = {"fullPath": "group/project", "first": 10}
    respx_mock.post(gl_gql._url).mock(side_effect=page)
    list(gl_gql.paginate(DOCUMENT, variables, path=("project", "wikiPages")))
    assert variables == {"fullPath": "group/project", "first": 10}


def test_paginate_without_variables(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "currentUser": {
                        "groups": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"name": "g"}],
                        }
                    }
                }
            },
        )
    )
    nodes = gl_gql.paginate(
        "query($after: String) { currentUser { groups(first: 100, after: $after) "
        "{ pageInfo { hasNextPage endCursor } nodes { name } } } }",
        path=("currentUser", "groups"),
    )
    assert list(nodes) == [{"name": "g"}]


def test_paginate_continues_after_an_empty_page(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    calls = 0

    def empty_first_page(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(200, json=wiki_pages_response([], True, "0"))
        return page(request)

    route = respx_mock.post(gl_gql._url).mock(side_effect=empty_first_page)
    entries = gl_gql.paginate(
        DOCUMENT,
        {"fullPath": "group/project", "first": 1},
        path=("project", "wikiPages"),
    )
    assert [entry["slug"] for entry in entries] == ["home", "docs/setup", "faq"]
    assert route.call_count == 4


def test_paginate_resumes_from_a_saved_cursor(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    route = respx_mock.post(gl_gql._url).mock(side_effect=page)
    entries = gl_gql.paginate(
        DOCUMENT,
        {"fullPath": "group/project", "first": 2, "after": "2"},
        path=("project", "wikiPages"),
    )
    assert [entry["slug"] for entry in entries] == ["faq"]
    assert json.loads(route.calls[0].request.content)["variables"]["after"] == "2"


def test_paginate_with_a_custom_cursor_variable(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    document = DOCUMENT.replace("$after: String", "$cursor: String").replace(
        "after: $after", "after: $cursor"
    )
    route = respx_mock.post(gl_gql._url).mock(side_effect=page)
    list(
        gl_gql.paginate(
            document,
            {"fullPath": "group/project", "first": 2},
            path=("project", "wikiPages"),
            cursor_variable="cursor",
        )
    )
    assert json.loads(route.calls[1].request.content)["variables"]["cursor"] == "2"


def test_paginate_follows_a_nested_connection(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    def nested_page(request: httpx.Request) -> httpx.Response:
        variables = json.loads(request.content)["variables"]
        index = 0 if variables["after"] is None else int(variables["after"])
        has_next_page = index == 0
        return httpx.Response(
            200,
            json={
                "data": {
                    "project": {
                        "mergeRequest": {
                            "discussions": {
                                "pageInfo": {
                                    "hasNextPage": has_next_page,
                                    "endCursor": "1" if has_next_page else None,
                                },
                                "nodes": [
                                    {
                                        "id": f"discussion/{index}",
                                        "notes": {"nodes": [{"body": "note"}]},
                                    }
                                ],
                            }
                        }
                    }
                }
            },
        )

    respx_mock.post(gl_gql._url).mock(side_effect=nested_page)
    nodes = list(
        gl_gql.paginate(
            NESTED_DOCUMENT,
            {"fullPath": "group/project", "first": 1},
            path=("project", "mergeRequest", "discussions"),
        )
    )
    assert [node["id"] for node in nodes] == ["discussion/0", "discussion/1"]
    assert nodes[0]["notes"]["nodes"] == [{"body": "note"}]


def test_paginate_raises_when_the_connection_is_missing(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(200, json={"data": {"project": None}})
    )
    with pytest.raises(gitlab.GitlabGraphQLParsingError, match="project.wikiPages"):
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))


@pytest.mark.parametrize(
    "connection",
    [
        {},
        {"nodes": [{"slug": "home"}]},
        {"pageInfo": {}},
        {"pageInfo": {"hasNextPage": True, "endCursor": None}, "nodes": []},
    ],
)
def test_paginate_raises_on_a_page_without_nodes_or_page_info(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter, connection: dict[str, object]
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(
            200, json={"data": {"project": {"wikiPages": connection}}}
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLParsingError):
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))


def test_paginate_raises_on_a_cursor_that_does_not_advance(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(
            200,
            json=wiki_pages_response([{"slug": "home", "title": "Home"}], True, "0"),
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLParsingError, match="new cursor"):
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))


def test_paginate_raises_on_graphql_errors(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {"project": None},
                "errors": [{"message": "The resource does not exist"}],
            },
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLError) as error:
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))
    assert error.value.errors == [{"message": "The resource does not exist"}]


def test_paginate_raises_on_http_errors(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(return_value=httpx.Response(401))
    with pytest.raises(gitlab.GitlabAuthenticationError):
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))


@pytest.mark.anyio
async def test_async_paginate_fetches_every_page(
    gl_async_gql: gitlab.AsyncGraphQL, respx_mock: respx.MockRouter
):
    route = respx_mock.post(gl_async_gql._url).mock(side_effect=page)
    pages = [
        entry
        async for entry in gl_async_gql.paginate(
            DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")
        )
    ]
    assert [entry["slug"] for entry in pages] == ["home", "docs/setup", "faq"]
    assert route.call_count == 2


@pytest.mark.anyio
async def test_async_paginate_raises_on_a_cursor_that_does_not_advance(
    gl_async_gql: gitlab.AsyncGraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_async_gql._url).mock(
        return_value=httpx.Response(
            200,
            json=wiki_pages_response([{"slug": "home", "title": "Home"}], True, "0"),
        )
    )
    with pytest.raises(gitlab.GitlabGraphQLParsingError, match="new cursor"):
        [
            entry
            async for entry in gl_async_gql.paginate(
                DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")
            )
        ]


def test_paginate_parsing_error_is_a_graphql_and_parsing_error(
    gl_gql: gitlab.GraphQL, respx_mock: respx.MockRouter
):
    respx_mock.post(gl_gql._url).mock(
        return_value=httpx.Response(200, json={"data": {"project": None}})
    )
    with pytest.raises(gitlab.GitlabGraphQLParsingError) as error:
        list(gl_gql.paginate(DOCUMENT, WIKI_VARIABLES, path=("project", "wikiPages")))
    assert isinstance(error.value, gitlab.GitlabGraphQLError)
    assert isinstance(error.value, gitlab.GitlabParsingError)
    assert error.value.path == ("project", "wikiPages")


@pytest.mark.parametrize(
    "error,attributes",
    [
        (gitlab.GitlabGraphQLError([{"message": "Something went wrong"}]), ("errors",)),
        (
            gitlab.GitlabGraphQLParsingError(
                "Missing connection", path=("project", "wikiPages")
            ),
            ("path",),
        ),
    ],
)
def test_graphql_errors_can_be_pickled(error: Exception, attributes: tuple[str, ...]):
    restored = pickle.loads(pickle.dumps(error))

    assert type(restored) is type(error)
    assert str(restored) == str(error)
    for attribute in attributes:
        assert getattr(restored, attribute) == getattr(error, attribute)


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"token": "private_token"},
        {"timeout": 5},
        {"ssl_verify": False},
        {"user_agent": "python-gitlab-test"},
    ],
)
def test_graphql_client_options(overrides: dict[str, object]):
    client = gitlab.GraphQL("https://gitlab.example.com", **overrides)
    headers = client._get_client_opts()["headers"]
    assert headers["User-Agent"] == overrides.get("user_agent", gitlab.const.USER_AGENT)
    if "token" in overrides:
        assert headers["Authorization"] == "Bearer private_token"
    else:
        assert "Authorization" not in headers
