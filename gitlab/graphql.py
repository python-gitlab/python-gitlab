from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any, Generic, TypeVar

from gitlab import exceptions as exc

__all__ = ["GraphQLConnection"]

TObj = TypeVar("TObj")

# The page size of a connection is capped so a typo does not ask the server for
# a page it cannot build. The schema limits the page size of its fields itself,
# so asking for more is safe.
MAX_PAGE_SIZE = 100


class GraphQLConnection(Generic[TObj]):
    """A cursor-paginated connection of the GitLab GraphQL API.

    Connections of the schema are returned one page at a time, with a
    ``pageInfo`` that tells whether there are more entries and the cursor of the
    last one. The connection fetches one page per round-trip and stops when the
    server reports that it has no more entries, so the page size never has to
    divide the number of entries exactly.

    Iterating over the connection fetches the pages one after the other:

    .. code-block:: python

        gl = gitlab.Gitlab('https://gitlab.example.com', private_token=token)

        connection = GraphQLConnection(
            gl.graphql,
            document,
            {'fullPath': 'group/project'},
            path=('project', 'wikiPages'),
        )
        for page in connection:
            print(page['title'])

    Connections nested anywhere in the result are addressed by their path, so
    one class serves every connection of the schema.

    Args:
        graphql: The GraphQL client to send the queries with.
        query: The GraphQL document, selecting one connection with its
            ``pageInfo``, the cursor of the last entry in ``$<end_cursor>`` and
            at most ``$<page_size>`` entries.
        variables: The values of the variables of the document.
        path: The keys to follow in the result to find the connection.

    Keyword Args:
        page_size: The number of entries requested per page. The first page has
            no cursor to send, so the document has to be able to leave the
            cursor out.
        end_cursor: The name of the variable that holds the cursor.
        page_size_variable: The name of the variable that holds the page size.
        build: The callable that builds an entry from the data of the server.
    """

    def __init__(
        self,
        graphql: Any,
        query: str,
        variables: dict[str, Any] | None = None,
        *,
        path: tuple[str, ...],
        page_size: int | None = None,
        end_cursor: str = "after",
        page_size_variable: str = "first",
        build: Callable[[dict[str, Any]], TObj] | None = None,
    ) -> None:
        # ``graphql`` is a :class:`gitlab.GraphQL`, typed loosely here to keep
        # the module importable without the optional graphql dependencies.
        self._graphql: Any = graphql
        self._query = query
        self._variables = dict(variables or {})
        self._path = path
        self._page_size = page_size
        self._end_cursor = end_cursor
        self._page_size_variable = page_size_variable
        self._build = build or self._build_entry
        self._after: str | None = None
        self._has_next_page = True
        self._nodes: list[TObj] = []
        self._page_info: dict[str, Any] = {}

    def __repr__(self) -> str:
        return f"<GraphQLConnection {'.'.join(self._path)} nodes={len(self._nodes)}>"

    @staticmethod
    def _build_entry(entry: dict[str, Any]) -> Any:
        # The default entry is the data of the server, so the connection can be
        # used without a class for it. Generic parameters are invisible at
        # runtime, so the plain dict is what a caller gets.
        return entry

    @property
    def query(self) -> str:
        """The GraphQL document sent to the server."""
        return self._query

    @property
    def path(self) -> tuple[str, ...]:
        """The keys to follow in the result to find the connection."""
        return self._path

    @property
    def variables(self) -> dict[str, Any]:
        """The values of the variables of :attr:`query` for the next page."""
        values = dict(self._variables)
        values[self._end_cursor] = self._after
        if self._page_size is not None:
            values[self._page_size_variable] = min(self._page_size, MAX_PAGE_SIZE)
        return values

    @property
    def nodes(self) -> list[TObj]:
        """The entries of the pages fetched so far, in order."""
        return self._nodes

    @property
    def page_info(self) -> dict[str, Any]:
        """The ``pageInfo`` of the last page fetched."""
        return self._page_info

    def fetch_page(self) -> list[TObj]:
        """Fetch the next page and append its entries to :attr:`nodes`.

        Returns:
            The entries of the page, or an empty list if there is no next page.

        Raises:
            GitlabGraphQLError: If the server returns errors
            GitlabParsingError: If the result does not contain the connection
        """
        if not self._has_next_page:
            return []

        data = self._graphql.execute_query(self._query, self.variables)
        connection: Any = data
        for key in self._path:
            connection = connection.get(key) if isinstance(connection, dict) else None
        if not isinstance(connection, dict):
            raise exc.GitlabParsingError(
                error_message=(
                    f"The query returned no {'.'.join(self._path)}. "
                    f"The resource may not exist or you may not have access to it."
                )
            )

        self._page_info = connection.get("pageInfo") or {}
        entries = connection.get("nodes")
        if entries is None:
            raise exc.GitlabParsingError(
                error_message="The connection has to request nodes"
            )
        nodes = [self._build(entry) for entry in entries]
        self._nodes.extend(nodes)

        self._has_next_page = bool(self._page_info.get("hasNextPage"))
        self._after = self._page_info.get("endCursor")
        if self._has_next_page and not self._after:
            raise exc.GitlabParsingError(
                error_message="The connection reports more entries without a cursor"
            )
        return nodes

    def __iter__(self) -> Iterator[TObj]:
        index = 0
        while True:
            while index < len(self._nodes):
                yield self._nodes[index]
                index += 1
            if not self._has_next_page or not self.fetch_page():
                return

    def __len__(self) -> int:
        return len(self._nodes)
