from gitlab.base import RESTObject
from gitlab.mixins import GetWithoutIdMixin, SaveMixin, UpdateMixin
from gitlab.types import ArrayAttribute, RequiredOptional

__all__ = [
    "GroupSecuritySettings",
    "GroupSecuritySettingsManager",
    "ProjectSecuritySettings",
    "ProjectSecuritySettingsManager",
]


class GroupSecuritySettings(RESTObject):
    _id_attr = None


class GroupSecuritySettingsManager(UpdateMixin[GroupSecuritySettings]):
    _path = "/groups/{group_id}/security_settings"
    _obj_cls = GroupSecuritySettings
    _from_parent_attrs = {"group_id": "id"}
    _update_attrs = RequiredOptional(
        required=("secret_push_protection_enabled",), optional=("projects_to_exclude",)
    )
    _types = {"projects_to_exclude": ArrayAttribute}


class ProjectSecuritySettings(SaveMixin, RESTObject):
    _id_attr = None


class ProjectSecuritySettingsManager(
    GetWithoutIdMixin[ProjectSecuritySettings], UpdateMixin[ProjectSecuritySettings]
):
    _path = "/projects/{project_id}/security_settings"
    _obj_cls = ProjectSecuritySettings
    _from_parent_attrs = {"project_id": "id"}
    _update_attrs = RequiredOptional(required=("secret_push_protection_enabled",))
