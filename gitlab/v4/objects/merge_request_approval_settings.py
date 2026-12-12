from __future__ import annotations

from gitlab.base import RESTObject
from gitlab.mixins import GetWithoutIdMixin, SaveMixin, UpdateMixin
from gitlab.types import RequiredOptional

__all__ = [
    "GroupMergeRequestApprovalSettings",
    "GroupMergeRequestApprovalSettingsManager",
    "ProjectMergeRequestApprovalSettings",
    "ProjectMergeRequestApprovalSettingsManager",
]


class GroupMergeRequestApprovalSettings(SaveMixin, RESTObject):
    _id_attr = None


class GroupMergeRequestApprovalSettingsManager(
    GetWithoutIdMixin[GroupMergeRequestApprovalSettings],
    UpdateMixin[GroupMergeRequestApprovalSettings],
):
    _path = "/groups/{group_id}/merge_request_approval_setting"
    _obj_cls = GroupMergeRequestApprovalSettings
    _from_parent_attrs = {"group_id": "id"}
    _update_attrs = RequiredOptional(
        optional=(
            "allow_author_approval",
            "allow_committer_approval",
            "allow_overrides_to_approver_list_per_merge_request",
            "retain_approvals_on_push",
            "require_reauthentication_to_approve",
        )
    )


class ProjectMergeRequestApprovalSettings(SaveMixin, RESTObject):
    _id_attr = None


class ProjectMergeRequestApprovalSettingsManager(
    GetWithoutIdMixin[ProjectMergeRequestApprovalSettings],
    UpdateMixin[ProjectMergeRequestApprovalSettings],
):
    _path = "/projects/{project_id}/merge_request_approval_setting"
    _obj_cls = ProjectMergeRequestApprovalSettings
    _from_parent_attrs = {"project_id": "id"}
    _update_attrs = RequiredOptional(
        optional=(
            "allow_author_approval",
            "allow_committer_approval",
            "allow_overrides_to_approver_list_per_merge_request",
            "retain_approvals_on_push",
            "selective_code_owner_removals",
            "require_reauthentication_to_approve",
        )
    )
