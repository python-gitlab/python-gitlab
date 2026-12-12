############
Environments
############

Reference
---------

* v4 API:

  + :class:`gitlab.v4.objects.ProjectEnvironment`
  + :class:`gitlab.v4.objects.ProjectEnvironmentManager`
  + :attr:`gitlab.v4.objects.Project.environments`

* GitLab API: https://docs.gitlab.com/api/environments

Examples
--------

List environments for a project::

    environments = project.environments.list(get_all=True)

Create an environment for a project::

    environment = project.environments.create({'name': 'production'})

Retrieve a specific environment for a project::

    environment = project.environments.get(112)

Update an environment for a project::

    environment.external_url = 'http://foo.bar.com'
    environment.save()

Delete an environment for a project::

    environment = project.environments.delete(environment_id)
    # or
    environment.delete()

Stop an environment::

    environment.stop()

Stop stale environments last modified or deployed to before a cutoff date::

    project.environments.stop_stale('2025-07-08T00:00:00Z')

GitLab requires an ISO 8601 date between ten years ago and one week ago.
Protected environments are excluded. The response confirms that stopping the
environments was requested.

To manage protected environments, see :doc:`/gl_objects/protected_environments`.
