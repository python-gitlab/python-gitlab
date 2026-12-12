import pytest
import responses

from gitlab import exceptions


@pytest.fixture
def group(gl):
    return gl.groups.get("parent/group", lazy=True)


@pytest.fixture
def integration_data():
    return {
        "id": 75,
        "slug": "external-wiki",
        "title": "External wiki",
        "active": True,
        "external_wiki_url": "https://wiki.example.com",
    }


@responses.activate
def test_group_integrations_list(group, integration_data):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/groups/parent%2Fgroup/integrations",
        json=[integration_data],
    )
    integrations = group.integrations.list()
    assert integrations[0].slug == "external-wiki"
    assert integrations[0].active is True


@responses.activate
def test_group_integration_get_save(group, integration_data):
    url = "http://localhost/api/v4/groups/parent%2Fgroup/integrations/external-wiki"
    responses.add(responses.GET, url, json=integration_data)
    responses.add(
        responses.PUT,
        url,
        json={**integration_data, "external_wiki_url": "https://new-wiki.example.com"},
        match=[
            responses.matchers.json_params_matcher(
                {"external_wiki_url": "https://new-wiki.example.com"}
            )
        ],
    )
    integration = group.integrations.get("external-wiki")
    integration.external_wiki_url = "https://new-wiki.example.com"
    integration.save()
    assert integration.external_wiki_url == "https://new-wiki.example.com"


@responses.activate
def test_group_integration_activate_lazy(group, integration_data):
    data = {"external_wiki_url": "https://wiki.example.com"}
    responses.add(
        responses.PUT,
        "http://localhost/api/v4/groups/parent%2Fgroup/integrations/external-wiki",
        json=integration_data,
        match=[responses.matchers.json_params_matcher(data)],
    )
    integration = group.integrations.get("external-wiki", lazy=True)
    integration.external_wiki_url = data["external_wiki_url"]
    integration.save()
    assert integration.active is True


@responses.activate
def test_group_integration_update(group, integration_data):
    data = {"use_inherited_settings": True}
    responses.add(
        responses.PUT,
        "http://localhost/api/v4/groups/parent%2Fgroup/integrations/external-wiki",
        json=integration_data,
        match=[responses.matchers.json_params_matcher(data)],
    )
    assert group.integrations.update("external-wiki", data)["slug"] == "external-wiki"


@pytest.mark.parametrize("via_object", [True, False])
@responses.activate
def test_group_integration_delete(group, via_object):
    responses.add(
        responses.DELETE,
        "http://localhost/api/v4/groups/parent%2Fgroup/integrations/external-wiki",
        status=204,
    )
    if via_object:
        group.integrations.get("external-wiki", lazy=True).delete()
    else:
        group.integrations.delete("external-wiki")


@responses.activate
def test_group_integration_get_error(group):
    responses.add(
        responses.GET,
        "http://localhost/api/v4/groups/parent%2Fgroup/integrations/external-wiki",
        status=404,
    )
    with pytest.raises(exceptions.GitlabGetError):
        group.integrations.get("external-wiki")
