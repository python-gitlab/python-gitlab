######################
Protected environments
######################

You can list and manage protected environments in a project or group.

References
----------

* v4 API:

  + :class:`gitlab.v4.objects.ProjectProtectedEnvironment`
  + :class:`gitlab.v4.objects.ProjectProtectedEnvironmentManager`
  + :attr:`gitlab.v4.objects.Project.protected_environments`

* GitLab API: https://docs.gitlab.com/api/protected_environments

Examples
--------

Get the list of protected environments for a project::

    p_environments = project.protected_environments.list(get_all=True)

Get a single protected environment::

    p_environments = project.protected_environments.get('production')

Protect an existing environment::

    p_environment = project.protected_environments.create(
        {
            'name': 'production',
            'deploy_access_levels': [
                {'access_level': 40}
            ],
        }
    )


Unprotect a protected environment::

    project.protected_environments.delete('production')
    # or
    p_environment.delete()


Group-level protected environments
==================================

Group-level protection requires GitLab Premium or Ultimate and applies to a
**deployment tier**, rather than a project environment name. Valid tiers are
``production``, ``staging``, ``testing``, ``development``, and ``other``.

Reference
---------

* :class:`gitlab.v4.objects.GroupProtectedEnvironment`
* :class:`gitlab.v4.objects.GroupProtectedEnvironmentManager`
* :attr:`gitlab.v4.objects.Group.protected_environments`
* GitLab API: https://docs.gitlab.com/api/group_protected_environments/

Examples
--------

List and retrieve group-level protected environments::

    environments = group.protected_environments.list(get_all=True)
    environment = group.protected_environments.get('production')

Protect a deployment tier::

    environment = group.protected_environments.create({
        'name': 'production',
        'deploy_access_levels': [{'access_level': 40}],
        'approval_rules': [{'group_id': subgroup_id, 'required_approvals': 1}],
    })

Update the approval rules. Include the existing rule's ID when changing or
removing a rule::

    environment.approval_rules = [{'id': rule_id, '_destroy': True}]
    environment.save()

Unprotect a deployment tier::

    group.protected_environments.delete('production')
    # or, using an existing object
    environment.delete()
