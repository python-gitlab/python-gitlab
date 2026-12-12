import pytest
import responses

from gitlab.exceptions import GitlabUpdateError


@pytest.mark.parametrize("enabled", [True, False])
@responses.activate
def test_update_group_security_settings(gl, enabled):
    group = gl.groups.get("parent/group", lazy=True)
    data = {"secret_push_protection_enabled": enabled, "projects_to_exclude": [1, 2]}
    result = {"secret_push_protection_enabled": enabled, "errors": []}
    responses.add(
        responses.PUT,
        "http://localhost/api/v4/groups/parent%2Fgroup/security_settings",
        json=result,
        match=[responses.matchers.json_params_matcher(data)],
    )

    assert group.security_settings.update(new_data=data) == result


@responses.activate
def test_get_and_save_project_security_settings(project):
    url = "http://localhost/api/v4/projects/1/security_settings"
    responses.add(
        responses.GET,
        url,
        json={"project_id": 1, "secret_push_protection_enabled": False},
    )
    responses.add(
        responses.PUT,
        url,
        json={"project_id": 1, "secret_push_protection_enabled": True},
        match=[
            responses.matchers.json_params_matcher(
                {"secret_push_protection_enabled": True}
            )
        ],
    )

    settings = project.security_settings.get()
    assert settings.secret_push_protection_enabled is False
    settings.secret_push_protection_enabled = True
    settings.save()

    assert settings.secret_push_protection_enabled is True


@pytest.mark.parametrize("resource", ["groups", "projects"])
def test_security_settings_require_enabled(gl, resource):
    parent = getattr(gl, resource).get(1, lazy=True)

    with pytest.raises(AttributeError, match="Missing attributes.*secret_push"):
        parent.security_settings.update(new_data={})


@responses.activate
def test_update_security_settings_error(project):
    responses.add(
        responses.PUT,
        "http://localhost/api/v4/projects/1/security_settings",
        status=403,
        json={"message": "403 Forbidden"},
    )

    with pytest.raises(GitlabUpdateError, match="403 Forbidden"):
        project.security_settings.update(
            new_data={"secret_push_protection_enabled": True}
        )
