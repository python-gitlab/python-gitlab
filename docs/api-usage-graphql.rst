############################
Using the GraphQL API (beta)
############################

python-gitlab provides basic support for executing GraphQL queries and mutations,
providing both a synchronous and asynchronous client.

.. danger::

   The GraphQL client is experimental and only provides basic support.
   It does not currently support pagination, obey rate limits,
   or attempt complex retries. You can use it to build simple queries and mutations.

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

The client does not paginate automatically. Connections of the GraphQL API
return one page at a time, with a ``pageInfo`` that tells whether there are more
entries and the cursor of the last one.

:class:`gitlab.graphql.GraphQLConnection` wraps a document that selects one
connection and follows the cursor until the server reports that there are no
more entries. It fetches one page per round-trip, so the page size does not have
to divide the number of entries exactly. The connection can be nested anywhere
in the result, and the path tells it where:

.. code-block:: python

    from gitlab.graphql import GraphQLConnection

    document = """
    query($fullPath: ID!, $after: String) {
      project(fullPath: $fullPath) {
        wikiPages(first: 50, after: $after) {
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

    wiki_pages = GraphQLConnection(
        gl.graphql,
        document,
        {'fullPath': 'group/project'},
        path=('project', 'wikiPages'),
        end_cursor='after',
    )
    for page in wiki_pages:
        print(page['slug'], page['title'])

The pages fetched so far stay available in :attr:`~gitlab.graphql.GraphQLConnection.nodes`.
A page size is only sent to the server when a connection is created with one,
and it is capped at 100 entries.

A connection nested deeper in the result is addressed the same way: give the
path to it, for example ``path=('project', 'mergeRequest', 'diffs')`` for a
connection below the merge request of a project.

Wikis
-----

The wiki list endpoint of the REST API is not paginated, so the wiki pages of a
project are fetched through a connection of the API:
:meth:`gitlab.Gitlab.wikis` builds a :class:`gitlab.v4.objects.WikiPagesConnection`
for a project path, with the content and the web URL of the pages on request::

    for page in gl.wikis('group/project', page_size=50):
        print(page.slug, page.title)

