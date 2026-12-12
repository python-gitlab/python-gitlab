Security settings
=================

Group and project security settings require GitLab Ultimate. See the
`group security settings API <https://docs.gitlab.com/api/group_security_settings/>`_
and `project security settings API <https://docs.gitlab.com/api/project_security_settings/>`_
for version and permission requirements.

Group settings
--------------

* :class:`gitlab.v4.objects.GroupSecuritySettingsManager`
* :attr:`gitlab.v4.objects.Group.security_settings`

Enable secret push protection for a group, optionally excluding projects::

    result = group.security_settings.update(new_data={
        'secret_push_protection_enabled': True,
        'projects_to_exclude': [123, 456],
    })
    print(result['errors'])

The group endpoint supports updates only. Inspect the returned ``errors`` list
for projects whose settings could not be updated.

Project settings
----------------

* :class:`gitlab.v4.objects.ProjectSecuritySettings`
* :class:`gitlab.v4.objects.ProjectSecuritySettingsManager`
* :attr:`gitlab.v4.objects.Project.security_settings`

Get and update a project's settings::

    settings = project.security_settings.get()
    print(settings.secret_push_protection_enabled)
    settings.secret_push_protection_enabled = True
    settings.save()

Update directly without retrieving the settings first::

    project.security_settings.update(new_data={
        'secret_push_protection_enabled': False,
    })

The ``secret_push_protection_enabled`` attribute requires GitLab 17.11 or later
for project updates.
