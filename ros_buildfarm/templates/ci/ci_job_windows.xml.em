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
    'property_authorization-matrix',
    project_authorization_xml=project_authorization_xml,
))@
@(SNIPPET(
    'property_log-rotator',
    days_to_keep=730,
    num_to_keep=100,
    artifact_days_to_keep=730,
    artifact_num_to_keep=30,
))@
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
    {
        'type': 'string',
        'name': 'install_packages',
        'default_value': ' '.join(install_packages),
        'description': 'Package(s) to be installed in addition to any packages detected for installation by rosdep (space-separated)',
    },
    {
        'type': 'string',
        'name': 'repos_file_urls',
        'default_value': ' '.join(repos_file_urls),
        'description': 'URL(s) of repos file(s) containing the list of packages to be built (space-separated)',
    },
    {
        'type': 'string',
        'name': 'repository_names',
        'default_value': ' '.join(repository_names),
        'description': 'Repositories names from the rosdistro to be built (space-separated)',
    },
    {
        'type': 'string',
        'name': 'package_names',
        'default_value': ' '.join(package_names),
        'description': 'Released package names from the rosdistro to be built (space-separated)',
    },
    {
        'type': 'boolean',
        'name': 'package_dependencies',
        'default_value': package_dependencies,
        'description': 'If selected, dependencies for packages in package_names will also be built',
    },
    {
        'type': 'string',
        'name': 'test_branch',
        'default_value': test_branch or '',
        'description': 'Branch to attempt to checkout before doing batch job',
    },
    {
        'type': 'string',
        'name': 'package_selection_args',
        'default_value': package_selection_args or '',
        'description': 'Package selection arguments passed to colcon to specify which packages should be built and tested, or blank for ALL',
    },
    {
        'type': 'string',
        'name': 'build_tool_args',
        'default_value': build_tool_args or '',
        'description': 'Arbitrary arguments passed to the build tool',
    },
    {
        'type': 'string',
        'name': 'build_tool_test_args',
        'default_value': build_tool_test_args or '',
        'description': 'Arbitrary arguments passed to the build tool during testing',
    },
]
}@
@(SNIPPET(
    'property_parameters-definition',
    parameters=parameters,
))@
@(SNIPPET(
    'property_job-weight',
    weight=job_weight,
))@
  </properties>
  <scm class="hudson.scm.NullSCM"/>
  <scmCheckoutRetryCount>2</scmCheckoutRetryCount>
  <assignedNode>@(node_label)</assignedNode>
  <canRoam>false</canRoam>
  <disabled>@('true' if disabled else 'false')</disabled>
  <blockBuildWhenDownstreamBuilding>false</blockBuildWhenDownstreamBuilding>
  <blockBuildWhenUpstreamBuilding>false</blockBuildWhenUpstreamBuilding>
  <triggers>
@[if trigger_jobs]@
@(SNIPPET(
    'trigger_reverse-build',
    upstream_projects=trigger_jobs,
))@
@[end if]@
@[if trigger_timer is not None]@
@(SNIPPET(
    'trigger_timer',
    spec=trigger_timer,
))@
@[end if]@
  </triggers>
  <concurrentBuild>true</concurrentBuild>
  <builders>
@{
image_suffix = rosdistro_name or 'global'
set_image_prefix = [
    'rem create a unique docker image name prefix',
    'if not defined EXECUTOR_NUMBER set "EXECUTOR_NUMBER=0"',
    'set "DOCKER_IMAGE_PREFIX=executor_%EXECUTOR_NUMBER%"',
    '',
]
pull_baseimage = 'python -u "%WORKSPACE%\\ros_buildfarm\\scripts\\misc\\docker_pull_baseimage.py" || exit /b 1'
docker_build = 'docker build --force-rm --isolation process -t %%DOCKER_IMAGE_PREFIX%%.ci_%s.%s . || exit /b 1'
docker_run = 'docker run --rm --isolation process'
mount_ros_buildfarm = ' -v "%WORKSPACE%\\ros_buildfarm:C:\\ros_buildfarm:ro"'
mount_docker_build_and_test = ' -v "%WORKSPACE%\\docker_build_and_test:C:\\docker_build_and_test"'
image = ' %%DOCKER_IMAGE_PREFIX%%.ci_%s.%s || exit /b 1'
cid_file = '%%WORKSPACE%%\\docker_%s\\docker.cid'
cid_files = []
for name in ('generating_dockers', 'create_workspace', 'build_and_test'):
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
    ] + set_image_prefix + [
        'rem generate Dockerfile, build and run it',
        'rem generating the Dockerfiles for the actual CI tasks',
        'echo # BEGIN SECTION: Generate Dockerfile - CI tasks',
        'set "PYTHONPATH=%WORKSPACE%\\ros_buildfarm;%PYTHONPATH%"',
        'set "package_dependencies_arg="',
        'if "%package_dependencies%" == "true" set "package_dependencies_arg=--package-dependencies"',
        'python -u "%WORKSPACE%\\ros_buildfarm\\scripts\\ci\\run_ci_job.py"' +
        ' ' + (rosdistro_name or '""') +
        ' ' + os_name +
        ' ' + os_code_name +
        ' ' + arch +
        ' ' + ' '.join(repository_args) +
        ' --build-tool ' + build_tool +
        ' --ros-version ' + str(ros_version) +
        ' --env-vars ' + ' '.join(build_environment_variables) +
        ' --dockerfile-dir "%WORKSPACE%\\docker_generating_dockers"' +
        ' --repos-file-urls %repos_file_urls%' +
        ' --repository-names %repository_names%' +
        ' --package-names %package_names%' +
        ' %package_dependencies_arg%' +
        ' --test-branch "%test_branch%"' +
        ' --skip-rosdep-keys ' + ' '.join(skip_rosdep_keys) +
        ' --install-packages %install_packages%' +
        ' --workspace-mount-point C:\\ws' +
        ' --single-stage' +
        ' --package-selection-args %package_selection_args%' +
        ' --build-tool-args %build_tool_args%' +
        ' --build-tool-test-args %build_tool_test_args% || exit /b 1',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Build Dockerfile - generating CI tasks',
        'pushd "%WORKSPACE%\\docker_generating_dockers" || exit /b 1',
        pull_baseimage,
        docker_build % ('task_generation', image_suffix),
        'popd',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Run Dockerfile - generating CI tasks',
        'if exist "%WORKSPACE%\\docker_create_workspace" rmdir /s /q "%WORKSPACE%\\docker_create_workspace" || exit /b 1',
        'if exist "%WORKSPACE%\\docker_build_and_test" rmdir /s /q "%WORKSPACE%\\docker_build_and_test" || exit /b 1',
        'mkdir "%WORKSPACE%\\docker_create_workspace" || exit /b 1',
        'mkdir "%WORKSPACE%\\docker_build_and_test" || exit /b 1',
        docker_run +
        ' --cidfile "%s"' % (cid_file % 'generating_dockers') +
        mount_ros_buildfarm +
        ' -v "%WORKSPACE%\\docker_create_workspace:C:\\docker_create_workspace"' +
        mount_docker_build_and_test +
        image % ('task_generation', image_suffix),
        'echo # END SECTION',
    ]),
))@
@(SNIPPET(
    'builder_batch',
    script='\n'.join(set_image_prefix + [
        'echo # BEGIN SECTION: Build Dockerfile - create workspace',
        'pushd "%WORKSPACE%\\docker_create_workspace" || exit /b 1',
        pull_baseimage,
        docker_build % ('create_workspace', image_suffix),
        'popd',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Run Dockerfile - create workspace',
        'if exist "%WORKSPACE%\\ws\\src" rmdir /s /q "%WORKSPACE%\\ws\\src" || exit /b 1',
        'mkdir "%WORKSPACE%\\ws\\src" || exit /b 1',
        'rem the container writes pixi.toml and pixi.lock into docker_build_and_test',
        docker_run +
        ' --cidfile "%s"' % (cid_file % 'create_workspace') +
        mount_ros_buildfarm +
        mount_docker_build_and_test +
        ' -v "%WORKSPACE%\\ws:C:\\ws"' +
        image % ('create_workspace', image_suffix),
        'echo # END SECTION',
    ]),
))@
@(SNIPPET(
    'builder_batch',
    script='\n'.join(set_image_prefix + [
        'echo # BEGIN SECTION: Build Dockerfile - build and test',
        'pushd "%WORKSPACE%\\docker_build_and_test" || exit /b 1',
        pull_baseimage,
        docker_build % ('build_and_test', image_suffix),
        'popd',
        'echo # END SECTION',
        '',
        'echo # BEGIN SECTION: Run Dockerfile - build and test',
        'if exist "%WORKSPACE%\\ws\\test_results" rmdir /s /q "%WORKSPACE%\\ws\\test_results" || exit /b 1',
        'mkdir "%WORKSPACE%\\ws\\test_results" || exit /b 1',
        docker_run +
        ' --cidfile "%s"' % (cid_file % 'build_and_test') +
        mount_ros_buildfarm +
        ' -v "%WORKSPACE%\\ws:C:\\ws"' +
        image % ('build_and_test', image_suffix),
        'echo # END SECTION',
    ]),
))@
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
    unstable_threshold='1',
))@
@(SNIPPET(
    'archive_artifacts',
    artifacts=[
        'docker_build_and_test/pixi.toml',
        'docker_build_and_test/pixi.lock',
    ] + archive_files + [
        image for images in show_images.values() for image in images
    ],
))@
@[if benchmark_patterns]@
@(SNIPPET(
    'publisher_benchmark',
    patterns=benchmark_patterns,
    schema=benchmark_schema,
))@
@[end if]@
@[for title, artifacts in show_images.items()]@
@(SNIPPET(
    'image_gallery',
    title=title,
    image_width='',
    artifacts=artifacts,
))@
@[end for]@
@[if show_plots]@
@(SNIPPET(
    'plot_plugin',
    plots=show_plots,
))@
@[end if]@
@[if xunit_publisher_types]@
@(SNIPPET(
    'publisher_xunit',
    types=xunit_publisher_types,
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
