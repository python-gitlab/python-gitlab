import pytest
import responses

from gitlab import exceptions


@pytest.fixture
def protected_environments(gl):
    return gl.groups.get("parent/group", lazy=True).protected_environments


@pytest.fixture
def environment_data():
    return {
        "name": "production",
        "deploy_access_levels": [{"access_level": 40}],
        "approval_rules": [],
    }


@responses.activate
def test_group_protected_environment_list(protected_environments, environment_data):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/groups/parent%2Fgroup/protected_environments",
        json=[environment_data],
    )
    environments = protected_environments.list()
    assert environments[0].name == "production"
    assert environments[0].deploy_access_levels == [{"access_level": 40}]


@responses.activate
def test_group_protected_environment_get_save(protected_environments, environment_data):
    url = "http://localhost/api/v4/groups/parent%2Fgroup/protected_environments/production"
    responses.add(responses.GET, url, json=environment_data)
    rules = [{"id": 38, "_destroy": True}]
    responses.add(
        responses.PUT,
        url,
        json={**environment_data, "approval_rules": []},
        match=[responses.matchers.json_params_matcher({"approval_rules": rules})],
    )
    environment = protected_environments.get("production")
    environment.approval_rules = rules
    environment.save()
    assert environment.approval_rules == []


@responses.activate
def test_group_protected_environment_create(protected_environments, environment_data):
    responses.add(
        responses.POST,
        "http://localhost/api/v4/groups/parent%2Fgroup/protected_environments",
        json=environment_data,
        status=201,
        match=[responses.matchers.json_params_matcher(environment_data)],
    )
    assert protected_environments.create(environment_data).name == "production"


@pytest.mark.parametrize("via_object", [True, False])
@responses.activate
def test_group_protected_environment_delete(protected_environments, via_object):
    responses.add(
        responses.DELETE,
        "http://localhost/api/v4/groups/parent%2Fgroup/protected_environments/production",
        status=200,
    )
    if via_object:
        protected_environments.get("production", lazy=True).delete()
    else:
        protected_environments.delete("production")


@responses.activate
def test_group_protected_environment_get_error(protected_environments):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/groups/parent%2Fgroup/protected_environments/production",
        status=404,
    )
    with pytest.raises(exceptions.GitlabGetError):
        protected_environments.get("production")
