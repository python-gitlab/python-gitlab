############################
Using the GraphQL API (beta)
############################

python-gitlab provides basic support for executing GraphQL queries and mutations,
providing both a synchronous and asynchronous client.

.. danger::

   The GraphQL client is experimental and only provides basic support.
   It obeys rate limits and retries, and supports cursor pagination with
   :meth:`~gitlab.GraphQL.paginate`, but you may have to build more complex
   queries and mutations yourself.

   It is currently unstable and its implementation may change. You can expect a more
   mature client in one of the upcoming versions.

The ``gitlab.GraphQL`` and ``gitlab.AsyncGraphQL`` classes
==========================================================

As with the REST client, you connect to a GitLab instance by creating a ``gitlab.GraphQL``
(for synchronous code) or ``gitlab.AsyncGraphQL`` instance (for asynchronous code):

.. code-block:: python

   import gitlab

   # anonymous read-only access for public resources (GitLab.com)
   gq = gitlab.GraphQL()

   # anonymous read-only access for public resources (self-hosted GitLab instance)
   gq = gitlab.GraphQL('https://gitlab.example.com')

   # personal access token or OAuth2 token authentication (GitLab.com)
   gq = gitlab.GraphQL(token='glpat-JVNSESs8EwWRx5yDxM5q')

   # personal access token or OAuth2 token authentication (self-hosted GitLab instance)
   gq = gitlab.GraphQL('https://gitlab.example.com', token='glpat-JVNSESs8EwWRx5yDxM5q')

   # or the async equivalents
   async_gq = gitlab.AsyncGraphQL()
   async_gq = gitlab.AsyncGraphQL('https://gitlab.example.com')
   async_gq = gitlab.AsyncGraphQL(token='glpat-JVNSESs8EwWRx5yDxM5q')
   async_gq = gitlab.AsyncGraphQL('https://gitlab.example.com', token='glpat-JVNSESs8EwWRx5yDxM5q')
  
Sending queries
===============

Get the result of a query:

.. code-block:: python

    query = """
    {
        currentUser {
            name
        }
    }
    """

    result = gq.execute(query)

Get the result of a query using the async client:

.. code-block:: python

    query = """
    {
        currentUser {
            name
        }
    }
    """

    result = await async_gq.execute(query)

.. _graphql-errors:

Errors
======

Errors returned by the server are raised as
:class:`~gitlab.exceptions.GitlabGraphQLError`, with the errors of the server in
its ``errors`` attribute. It is a :class:`~gitlab.exceptions.GitlabError`, so it
can be handled together with the other exceptions of the library.

.. _graphql-pagination:

Pagination
==========

The client does not paginate automatically. Connections in the schema return
one page at a time, so the query has to select the ``pageInfo`` of the
connection and the cursor of its last entry as a variable:

.. code-block:: python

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

Pass the query and the keys that lead to the connection to
:meth:`~gitlab.GraphQL.paginate`, which fetches a page, yields its entries and
repeats with the cursor of the last one until the server reports that there are
no more:

.. code-block:: python

    for page in gq.paginate(
        query, {'fullPath': 'group/project', 'first': 100}, path=('project', 'wikiPages')
    ):
        print(page['title'])

The async client yields the same entries:

.. code-block:: python

    async for page in async_gq.paginate(
        query, {'fullPath': 'group/project', 'first': 100}, path=('project', 'wikiPages')
    ):
        print(page['title'])

The cursor variable is ``after`` by default; pass ``cursor_variable`` when the
query names it differently, and the cursor in the variables to resume from a
saved position. A connection that reports more entries without a new cursor,
or a page without ``nodes`` and ``pageInfo``, raises
:class:`~gitlab.exceptions.GitlabGraphQLParsingError`, which is both a
:class:`~gitlab.exceptions.GitlabGraphQLError` and a
:class:`~gitlab.exceptions.GitlabParsingError`.

A resource that does not exist or is not accessible returns no connection at
the requested path, so the same error is raised for it.
