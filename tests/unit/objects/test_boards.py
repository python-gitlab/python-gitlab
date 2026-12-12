"""
GitLab API: https://docs.gitlab.com/api/group_epic_boards
"""

import responses

epic_board_content = {
    "id": 1,
    "name": "Development",
    "group": {"id": 1, "name": "my-group"},
    "labels": [],
    "lists": [],
}

epic_board_list_content = {
    "id": 2,
    "list_type": "label",
    "label": {"id": 3, "name": "bug"},
    "position": 0,
}


@responses.activate
def test_list_group_epic_boards(group):
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards",
        json=[epic_board_content],
        content_type="application/json",
        status=200,
    )
    boards = group.epicboards.list()
    assert boards[0].id == 1
    assert boards[0].name == "Development"


@responses.activate
def test_get_group_epic_board(group):
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards/1",
        json=epic_board_content,
        content_type="application/json",
        status=200,
    )
    board = group.epicboards.get(1)
    assert board.id == 1
    assert board.name == "Development"


@responses.activate
def test_list_group_epic_board_lists(group):
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards/1",
        json=epic_board_content,
        content_type="application/json",
        status=200,
    )
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards/1/lists",
        json=[epic_board_list_content],
        content_type="application/json",
        status=200,
    )
    board = group.epicboards.get(1)
    lists = board.lists.list()
    assert lists[0].id == 2
    assert lists[0].position == 0


@responses.activate
def test_get_group_epic_board_list(group):
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards/1",
        json=epic_board_content,
        content_type="application/json",
        status=200,
    )
    responses.add(
        method=responses.GET,
        url="http://localhost/api/v4/groups/1/epic_boards/1/lists/2",
        json=epic_board_list_content,
        content_type="application/json",
        status=200,
    )
    board = group.epicboards.get(1)
    board_list = board.lists.get(2)
    assert board_list.id == 2
    assert board_list.list_type == "label"
