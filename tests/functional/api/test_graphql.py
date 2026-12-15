"""
GitLab API:
https://docs.gitlab.com/ee/api/graphql.html
"""

import pytest

import gitlab


@pytest.fixture
def gl_gql(gitlab_url: str, gitlab_token: str) -> gitlab.GraphQL:
    return gitlab.GraphQL(gitlab_url, token=gitlab_token)


@pytest.fixture
def gl_async_gql(gitlab_url: str, gitlab_token: str) -> gitlab.AsyncGraphQL:
    return gitlab.AsyncGraphQL(gitlab_url, token=gitlab_token)


@pytest.fixture
def wiki_pages(project):
    pages = [
        {"title": "Home", "content": "one"},
        {"title": "Setup", "content": "two"},
        {"title": "FAQ", "content": "three"},
    ]
    slugs = []
    for page in pages:
        created = project.wikis.create(page)
        slugs.append(created.slug)

    yield slugs

    for slug in slugs:
        project.wikis.get(slug).delete()


def test_query_returns_valid_response(gl_gql: gitlab.GraphQL):
    query = "query {currentUser {active}}"

    response = gl_gql.execute(query)
    assert response["currentUser"]["active"] is True


@pytest.mark.anyio
async def test_async_query_returns_valid_response(gl_async_gql: gitlab.AsyncGraphQL):
    query = "query {currentUser {active}}"

    response = await gl_async_gql.execute(query)
    assert response["currentUser"]["active"] is True


def test_paginate_fetches_every_page_of_a_connection(
    gl_gql: gitlab.GraphQL, project, wiki_pages: list[str]
):
    query = """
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
    nodes = list(
        gl_gql.paginate(
            query,
            {"fullPath": project.path_with_namespace, "first": 1},
            path=("project", "wikiPages"),
        )
    )
    assert {node["title"] for node in nodes} == {"Home", "Setup", "FAQ"}
    assert len(nodes) == len(wiki_pages)


def test_paginate_fetches_a_nested_connection(
    gl_gql: gitlab.GraphQL, project, merge_request
):
    merge_request.discussions.create({"body": "first note"})
    merge_request.discussions.create({"body": "second note"})

    query = """
    query($fullPath: ID!, $first: Int, $after: String) {
      project(fullPath: $fullPath) {
        mergeRequests(first: $first, after: $after) {
          pageInfo {
            hasNextPage
            endCursor
          }
          nodes {
            iid
            discussions(first: 1) {
              pageInfo {
                hasNextPage
                endCursor
              }
              nodes {
                notes {
                  nodes {
                    body
                  }
                }
              }
            }
          }
        }
      }
    }
    """
    nodes = list(
        gl_gql.paginate(
            query,
            {"fullPath": project.path_with_namespace, "first": 1},
            path=("project", "mergeRequests"),
        )
    )

    merge_requests = {node["iid"]: node for node in nodes}
    discussions = merge_requests[str(merge_request.iid)]["discussions"]
    assert discussions["pageInfo"]["hasNextPage"] is True
    end_cursor = discussions["pageInfo"]["endCursor"]
    assert end_cursor

    discussions_query = """
    query($fullPath: ID!, $iid: String!, $after: String) {
      project(fullPath: $fullPath) {
        mergeRequest(iid: $iid) {
          discussions(first: 1, after: $after) {
            pageInfo {
              hasNextPage
              endCursor
            }
            nodes {
              notes {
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
    # The merge request can also hold discussions of system notes, so the
    # inner connection is followed to its end instead of for exactly one page.
    remaining = list(
        gl_gql.paginate(
            discussions_query,
            {
                "fullPath": project.path_with_namespace,
                "iid": str(merge_request.iid),
                "after": end_cursor,
            },
            path=("project", "mergeRequest", "discussions"),
        )
    )

    bodies = [
        note["body"]
        for discussion in discussions["nodes"] + remaining
        for note in discussion["notes"]["nodes"]
    ]
    assert {"first note", "second note"}.issubset(bodies)
