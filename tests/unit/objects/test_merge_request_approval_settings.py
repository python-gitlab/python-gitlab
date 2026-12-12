"""GitLab API: https://docs.gitlab.com/api/merge_request_approval_settings/"""

import pytest
import responses


@pytest.fixture(params=["groups", "projects"])
def approval_settings(request, gl):
    parent = getattr(gl, request.param).get("namespace/name", lazy=True)
    url = (
        f"http://localhost/api/v4/{request.param}/namespace%2Fname"
        "/merge_request_approval_setting"
    )
    return parent.merge_request_approval_settings, url


@responses.activate
def test_get_approval_settings(approval_settings):
    manager, url = approval_settings
    setting = {"value": False, "locked": True, "inherited_from": "group"}
    responses.add(responses.GET, url, json={"allow_author_approval": setting})

    result = manager.get()

    assert result.allow_author_approval == setting
    assert len(responses.calls) == 1


@pytest.mark.parametrize(
    "field",
    [
        "allow_author_approval",
        "allow_committer_approval",
        "allow_overrides_to_approver_list_per_merge_request",
        "retain_approvals_on_push",
        "require_reauthentication_to_approve",
    ],
)
@responses.activate
def test_save_approval_settings(approval_settings, field):
    manager, url = approval_settings
    initial = {"value": True, "locked": False, "inherited_from": None}
    updated = {"value": False, "locked": False, "inherited_from": None}
    responses.add(responses.GET, url, json={field: initial})
    responses.add(
        responses.PUT,
        url,
        json={field: updated},
        match=[responses.matchers.json_params_matcher({field: False})],
    )
    settings = manager.get()

    setattr(settings, field, False)
    settings.save()

    assert getattr(settings, field) == updated


@responses.activate
def test_update_project_code_owner_settings(project):
    data = {"retain_approvals_on_push": False, "selective_code_owner_removals": True}
    responses.add(
        responses.PUT,
        "http://localhost/api/v4/projects/1/merge_request_approval_setting",
        json={},
        match=[responses.matchers.json_params_matcher(data)],
    )

    project.merge_request_approval_settings.update(new_data=data)
