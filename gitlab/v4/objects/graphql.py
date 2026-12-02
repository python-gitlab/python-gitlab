from __future__ import annotations

from typing import Any

from gitlab.graphql import GraphQLConnection

__all__ = ["WikiPage", "WikiPagesConnection"]

WIKI_PAGES = """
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
        __optional_fields__
      }
    }
  }
}
"""


class WikiPage:
    """A wiki page, as returned by :class:`WikiPagesConnection`."""

    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data

    @property
    def slug(self) -> str | None:
        """The URL slug of the page."""
        return self._data.get("slug")

    @property
    def title(self) -> str:
        """The title of the page."""
        title: str = self._data["title"]
        return title

    @property
    def content(self) -> str | None:
        """The content of the page, when it was requested."""
        return self._data.get("content")

    @property
    def web_url(self) -> str | None:
        """The web URL of the page, when it was requested."""
        return self._data.get("webUrl")

    def asdict(self) -> dict[str, Any]:
        """The fields returned by the server."""
        return dict(self._data)

    def __repr__(self) -> str:
        return f"<WikiPage slug={self.slug!r} title={self.title!r}>"


class WikiPagesConnection(GraphQLConnection[WikiPage]):
    """The wiki pages of a project, cursor-paginated.

    The REST wiki list returns every page of a wiki in a single response, which
    can take long enough on a large wiki to time out and fail as a whole. This
    connection fetches the pages in batches instead::

        gl = gitlab.Gitlab('https://gitlab.example.com', private_token=token)
        for page in gl.wikis(project_path='group/project', page_size=50):
            print(page.slug, page.title)

    Args:
        graphql: The GraphQL client to send the queries with.
        project_path: The full path of the project.
        page_size: The number of pages requested per round-trip.
        content: Whether to request the content of the pages.
        web_url: Whether to request the web URL of the pages.
    """

    def __init__(
        self,
        graphql: Any,
        project_path: str,
        page_size: int | None = None,
        *,
        content: bool = False,
        web_url: bool = False,
    ) -> None:
        # ``slug`` and ``title`` are always requested, the optional fields are
        # appended after them.
        fields = ["content"] if content else []
        if web_url:
            fields.append("webUrl")
        super().__init__(
            graphql,
            WIKI_PAGES.replace("__optional_fields__", " ".join(fields)),
            {"fullPath": project_path},
            path=("project", "wikiPages"),
            page_size=page_size,
            build=WikiPage,
        )
