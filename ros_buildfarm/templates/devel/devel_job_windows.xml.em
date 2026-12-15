<project>
  <actions/>
  <description>Generated at @ESCAPE(now_str) from template '@ESCAPE(template_name)'@
@[if disabled]
but disabled since the package is blacklisted (or not whitelisted) in the configuration file@
@[end if]@
@ </description>
  <keepDependencies>false</keepDependencies>
  <properties>
@(SNIPPET(
    'property_log-rotator',
    days_to_keep=730,
    num_to_keep=100,
))@
@[if github_url]@
@(SNIPPET(
    'property_github-project',
    project_url=github_url,
))@
@[end if]@
@[if job_priority is not None]@
@(SNIPPET(
    'property_job-priority',
    priority=job_priority,
))@
@[end if]@
@(SNIPPET(
    'property_rebuild-settings',
))@
@(SNIPPET(
    'property_requeue-job',
))@
@{
parameters = [
    {
        'type': 'boolean',
        'name': 'skip_cleanup',
        'description': 'Skip cleanup of build artifacts',
    },
]
if pull_request:
    parameters += [
        {
            'type': 'string',
            'name': 'sha1',
        },
    ]
}@
@(SNIPPET(
    'property_parameters-definition',
    parameters=parameters,
))@
@(SNIPPET(
    'property_job-weight',
))@
  </properties>
@[if not pull_request]@
@(SNIPPET(
    'scm',
    repo_spec=source_repo_spec,
    path='ws/src/%s' % source_repo_spec.name,
    git_ssh_credential_id=git_ssh_credential_id,
))@
@[else]@
@(SNIPPET(
    'scm_git',
    url=source_repo_spec.url,
    refspec='+refs/pull/*:refs/remotes/origin/pr/*',
    branch_name='${sha1}',
    relative_target_dir='ws/src/%s' % source_repo_spec.name,
    git_ssh_credential_id=git_ssh_credential_id,
    merge_branch=source_repo_spec.version,
))@
@[end if]@
  <scmCheckoutRetryCount>2</scmCheckoutRetryCount>
  <assignedNode>@(node_label)</assignedNode>
  <canRoam>false</canRoam>
  <disabled>@('true' if disabled else 'false')</disabled>
  <blockBuildWhenDownstreamBuilding>false</blockBuildWhenDownstreamBuilding>
  <blockBuildWhenUpstreamBuilding>false</blockBuildWhenUpstreamBuilding>
  <triggers>
@[if not pull_request]@
@(SNIPPET(
    'trigger_poll',
    spec='H * * * *',
))@
@[end if]@
@[if pull_request]@
@(SNIPPET(
    'trigger_github-pull-request-builder',
    github_orgunit=github_orgunit,
    branch_name=source_repo_spec.version,
    job_name=job_name,
))@
@[end if]@
  </triggers>
  <concurrentBuild>true</concurrentBuild>
  <builders>
@{
image_suffix = '%s_%s' % (rosdistro_name, source_repo_spec.name.lower())
pull_baseimage = 'python -u "%WORKSPACE%\\ros_buildfarm\\scripts\\misc\\docker_pull_baseimage.py" || exit /b 1'
docker_run = 'docker run --rm --isolation process -e TRAVIS=%TRAVIS%'
mount_ros_buildfarm = ' -v "%WORKSPACE%\\ros_buildfarm:C:\\ros_buildfarm:ro"'
cid_file = '%%WORKSPACE%%\\docker_%s\\docker.cid'
cid_files = []
for name in ('generating_dockers', 'build_and_install', 'build_and_test'):
    cid_files.append(cid_file % name)
}@
@(SNIPPET(
    'builder_system-groovy_check-free-disk-space',
))@
@(SNIPPET(
    'builder_batch_docker-info',
))@
@(SNIPPET(
    'builder_batch_docker-remove-containers',
    cid_files=cid_files,
))@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'echo # BEGIN SECTION: Check Python on the agent',
        'python -c "import em, yaml" || (echo Python 3 with empy and pyyaml is required on the agent & exit /b 1)',
        'echo # END SECTION',
    ]),
))@
@(SNIPPET(
    'builder_batch_clone-ros-buildfarm',
    ros_buildfarm_repository=ros_buildfarm_repository,
    wrapper_scripts=wrapper_scripts,
))@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'if exist "%WORKSPACE%\\docker_generating_dockers" rmdir /s /q "%WORKSPACE%\\docker_generating_dockers" || exit /b 1',
        'mkdir "%WORKSPACE%\\docker_generating_dockers" || exit /b 1',
        '',
        'rem define the build tool arguments',
        'set "build_tool_args=' + (build_tool_args or '').replace('%', '%%') + '"',
        'set "build_tool_test_args=' + (build_tool_test_args or '').replace('%', '%%') + '"',
        '',
        'rem generate Dockerfile, build and run it',
        'rem generating the Dockerfiles for the actual devel tasks',
        'echo # BEGIN SECTION: Generate Dockerfile - devel tasks',
        'set "PYTHONPATH=%WORKSPACE%\\ros_buildfarm;%PYTHONPATH%"',
        'python -u "%WORKSPACE%\\ros_buildfarm\\scripts\\devel\\run_devel_job.py"' +
        ' --rosdistro-index-url ' + rosdistro_index_url +
        ' ' + rosdistro_name +
        ' ' + source_build_name +
        ' ' + source_repo_spec.name +
        ' ' + os_name +
        ' ' + os_code_name +
        ' ' + arch +
        ' ' + ' '.join(repository_args) +
        ' --build-tool ' + build_tool +
        ' --ros-version ' + str(ros_version) +
        ' --env-vars ' + ' '.join(build_environment_variables) +
        ' --dockerfile-dir "%WORKSPACE%\\docker_generating_dockers"' +
        ' --build-tool-args %build_tool_args%' +
        ' --build-tool-test-args %build_tool_test_args% || exit /b 1',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Build Dockerfile - generating devel tasks',
        'pushd "%WORKSPACE%\\docker_generating_dockers" || exit /b 1',
        pull_baseimage,
        'docker build --force-rm --isolation process -t devel_task_generation.%s . || exit /b 1' % image_suffix,
        'popd',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Run Dockerfile - generating devel tasks',
        'if exist "%WORKSPACE%\\docker_build_and_install" rmdir /s /q "%WORKSPACE%\\docker_build_and_install" || exit /b 1',
        'if exist "%WORKSPACE%\\docker_build_and_test" rmdir /s /q "%WORKSPACE%\\docker_build_and_test" || exit /b 1',
        'mkdir "%WORKSPACE%\\docker_build_and_install" || exit /b 1',
        'mkdir "%WORKSPACE%\\docker_build_and_test" || exit /b 1',
        docker_run +
        ' --cidfile "%s"' % (cid_file % 'generating_dockers') +
        ' -e ROS_BUILDFARM_PULL_REQUEST_BRANCH=%ROS_BUILDFARM_PULL_REQUEST_BRANCH%' +
        mount_ros_buildfarm +
        ' -v "%WORKSPACE%\\ws:C:\\ws:ro"' +
        ' -v "%WORKSPACE%\\docker_build_and_install:C:\\docker_build_and_install"' +
        ' -v "%WORKSPACE%\\docker_build_and_test:C:\\docker_build_and_test"' +
        ' devel_task_generation.%s || exit /b 1' % image_suffix,
        'echo # END SECTION',
    ]),
))@
@[for task in ('build_and_install', 'build_and_test')]@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'echo # BEGIN SECTION: Build Dockerfile - %s' % task.replace('_', ' '),
        'pushd "%%WORKSPACE%%\\docker_%s" || exit /b 1' % task,
        pull_baseimage,
        'docker build --force-rm --isolation process -t devel_%s.%s . || exit /b 1' % (task, image_suffix),
        'popd',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Run Dockerfile - %s' % task.replace('_', ' '),
        docker_run +
        ' --cidfile "%s"' % (cid_file % task) +
        mount_ros_buildfarm +
        ' -v "%WORKSPACE%\\ws:C:\\ws"' +
        ' devel_%s.%s || exit /b 1' % (task, image_suffix),
        'echo # END SECTION',
    ]),
))@
@[end for]@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'if not "%skip_cleanup%" == "false" exit /b 0',
        'echo # BEGIN SECTION: Clean up to save disk space on agents',
        'if exist ws\\build_isolated rmdir /s /q ws\\build_isolated || exit /b 1',
        'if exist ws\\install_isolated rmdir /s /q ws\\install_isolated || exit /b 1',
        'echo # END SECTION',
    ]),
))@
  </builders>
  <publishers>
@(SNIPPET(
    'publisher_warnings',
    build_tool=build_tool,
    unstable_threshold=1 if notify_compiler_warnings else '',
))@
@[if benchmark_patterns]@
@(SNIPPET(
    'publisher_benchmark',
    patterns=benchmark_patterns,
    schema=benchmark_schema,
))@
@[end if]@
@[if xunit_publisher_types]@
@(SNIPPET(
    'publisher_xunit',
    types=xunit_publisher_types,
))@
@[end if]@
@[if not pull_request or notify_pull_requests]@
@[ if notify_maintainers]@
@(SNIPPET(
    'publisher_groovy-postbuild_maintainer-notification',
))@
@[ end if]@
@(SNIPPET(
    'publisher_mailer',
    recipients=notify_emails,
    dynamic_recipients=maintainer_emails,
    send_to_individuals=notify_committers,
))@
@[end if]@
  </publishers>
  <buildWrappers>
@[if timeout_minutes is not None]@
@(SNIPPET(
    'build-wrapper_build-timeout',
    timeout_minutes=timeout_minutes,
))@
@[end if]@
@(SNIPPET(
    'build-wrapper_timestamper',
))@
  </buildWrappers>
</project>
