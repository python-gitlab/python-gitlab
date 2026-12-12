############
Issue boards
############

Boards
======

Boards are a visual representation of existing issues for a project or a group.
Issues can be moved from one list to the other to track progress and help with
priorities.

Reference
---------

* v4 API:

  + :class:`gitlab.v4.objects.ProjectBoard`
  + :class:`gitlab.v4.objects.ProjectBoardManager`
  + :attr:`gitlab.v4.objects.Project.boards`
  + :class:`gitlab.v4.objects.GroupBoard`
  + :class:`gitlab.v4.objects.GroupBoardManager`
  + :attr:`gitlab.v4.objects.Group.boards`

* GitLab API:

  + https://docs.gitlab.com/api/boards
  + https://docs.gitlab.com/api/group_boards

Examples
--------

Get the list of existing boards for a project or a group::

    # item is a Project or a Group
    boards = project_or_group.boards.list(get_all=True)

Get a single board for a project or a group::

    board = project_or_group.boards.get(board_id)

Create a board::

    board = project_or_group.boards.create({'name': 'new-board'})

.. note:: Board creation is not supported in the GitLab CE edition.

Delete a board::

    board.delete()
    # or
    project_or_group.boards.delete(board_id)

.. note:: Board deletion is not supported in the GitLab CE edition.

Board lists
===========

Boards are made of lists of issues. Each list is associated to a label, and
issues tagged with this label automatically belong to the list.

Reference
---------

* v4 API:

  + :class:`gitlab.v4.objects.ProjectBoardList`
  + :class:`gitlab.v4.objects.ProjectBoardListManager`
  + :attr:`gitlab.v4.objects.ProjectBoard.lists`
  + :class:`gitlab.v4.objects.GroupBoardList`
  + :class:`gitlab.v4.objects.GroupBoardListManager`
  + :attr:`gitlab.v4.objects.GroupBoard.lists`

* GitLab API:

  + https://docs.gitlab.com/api/boards
  + https://docs.gitlab.com/api/group_boards

Examples
--------

List the issue lists for a board::

    b_lists = board.lists.list(get_all=True)

Get a single list::

    b_list = board.lists.get(list_id)

Create a new list::

    # First get a ProjectLabel
    label = get_or_create_label()
    # Then use its ID to create the new board list
    b_list = board.lists.create({'label_id': label.id})

Change a list position. The first list is at position 0. Moving a list will
set it at the given position and move the following lists up a position::

    b_list.position = 2
    b_list.save()

Delete a list::

    b_list.delete()

Group epic boards
=================

Epic boards show the epics of a group, organized in lists. Only read access
is available through the API.

Reference
---------

* v4 API:

  + :class:`gitlab.v4.objects.GroupEpicBoard`
  + :class:`gitlab.v4.objects.GroupEpicBoardManager`
  + :attr:`gitlab.v4.objects.Group.epicboards`
  + :class:`gitlab.v4.objects.GroupEpicBoardList`
  + :class:`gitlab.v4.objects.GroupEpicBoardListManager`
  + :attr:`gitlab.v4.objects.GroupEpicBoard.lists`

* GitLab API: https://docs.gitlab.com/api/group_epic_boards

Examples
--------

List the epic boards of a group::

    boards = group.epicboards.list(get_all=True)

Get a single epic board::

    board = group.epicboards.get(board_id)

List the lists of an epic board, or get a single list::

    b_lists = board.lists.list(get_all=True)
    b_list = board.lists.get(list_id)
