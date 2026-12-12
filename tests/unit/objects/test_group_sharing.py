import pytest
import responses

from gitlab import exceptions
from gitlab.v4 import objects


@pytest.mark.parametrize(
    "manager,path,class_name",
    [
        ("shared_groups", "groups/shared", "GroupSharedGroup"),
        ("invited_groups", "invited_groups", "GroupInvitedGroup"),
    ],
)
@responses.activate
def test_list_group_sharing(gl, manager, path, class_name):
    group = gl.groups.get("parent/group", lazy=True)
    url = f"http://localhost/api/v4/groups/parent%2Fgroup/{path}"
    responses.add(
        responses.GET,
        url,
        json=[{"id": 2, "name": "first"}],
        headers={"Link": f'<{url}?page=2>; rel="next"'},
        match=[responses.matchers.query_param_matcher({"search": "team"})],
    )
    responses.add(
        responses.GET,
        url,
        json=[{"id": 3, "name": "second"}],
        match=[responses.matchers.query_param_matcher({"page": "2", "search": "team"})],
    )

    groups = getattr(group, manager).list(search="team", get_all=True)

    assert [item.id for item in groups] == [2, 3]
    assert all(isinstance(item, getattr(objects, class_name)) for item in groups)


@pytest.mark.parametrize(
    "manager,path,filters,query",
    [
        (
            "shared_groups",
            "groups/shared",
            {"skip_groups": [2, 3]},
            {"skip_groups[]": ["2", "3"]},
        ),
        (
            "invited_groups",
            "invited_groups",
            {"relation": ["direct", "inherited"]},
            {"relation[]": ["direct", "inherited"]},
        ),
    ],
)
@responses.activate
def test_list_group_sharing_array_filters(gl, manager, path, filters, query):
    group = gl.groups.get(1, lazy=True)
    responses.add(
        responses.GET,
        f"http://localhost/api/v4/groups/1/{path}",
        json=[],
        match=[responses.matchers.query_param_matcher(query)],
    )

    assert getattr(group, manager).list(**filters) == []


@pytest.mark.parametrize(
    "manager,path",
    [("shared_groups", "groups/shared"), ("invited_groups", "invited_groups")],
)
@responses.activate
def test_list_group_sharing_error(gl, manager, path):
    group = gl.groups.get(1, lazy=True)
    responses.add(responses.GET, f"http://localhost/api/v4/groups/1/{path}", status=403)

    with pytest.raises(exceptions.GitlabListError):
        getattr(group, manager).list()
