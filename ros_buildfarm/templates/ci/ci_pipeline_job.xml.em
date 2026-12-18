@{
parameters = [
    {
        'type': 'boolean',
        'name': 'skip_cleanup',
        'description': 'Skip cleanup of build artifacts as well as rosdoc index',
    },
    {
        'type': 'string',
        'name': 'install_packages',
        'default_value': ' '.join(install_packages),
        'description': 'Package(s) to be installed prior to any packages detected for installation by rosdep (space-separated)',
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
    {
        'type': 'boolean',
        'name': 'single_stage',
        'default_value': single_stage,
        'description': 'If selected, skip the "Build and Install" stage and only run "Build and Test"',
    },
]

entrypoint_config = {
    'rosdistroName': rosdistro_name or 'global',
    'osName': os_name,
    'osCodeName': os_code_name,
    'arch': arch,
    'nodeLabel': node_label,
    'timeoutMinutes': timeout_minutes if timeout_minutes is not None else 480,
    'timezone': timezone,
    'rosBuildfarmRepoUrl': ros_buildfarm_repository.url,
    'rosBuildfarmRepoVersion': ros_buildfarm_repository.version or '',
    'repositoryUrls': list(repository_urls),
    'repositoryKeys': list(repository_keys),
    'customRosdepUrls': list(custom_rosdep_urls or []),
    'skipRosdepKeys': list(skip_rosdep_keys or []),
    'envVars': list(build_environment_variables or []),
    'installPackages': list(install_packages or []),
    'reposFileUrls': list(repos_file_urls or []),
    'repositoryNames': list(repository_names or []),
    'packageNames': list(package_names or []),
    'packageDependencies': bool(package_dependencies),
    'testBranch': test_branch or '',
    'packageSelectionArgs': package_selection_args or '',
    'buildToolArgs': build_tool_args or '',
    'buildToolTestArgs': build_tool_test_args or '',
    'singleStage': bool(single_stage),
    'underlaySourceJobs': list(underlay_source_jobs or []),
    'underlaySourcePaths': list(underlay_source_paths or []),
    'warningsUnstableThreshold': '1',
}

pipeline_script = "@Library(%s) _\nrosCiJob(%s)\n" % (
    GROOVY(pipeline_shared_library),
    GROOVY(entrypoint_config),
)
}@
<flow-definition plugin="workflow-job">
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
@# HeavyJobProperty is intentionally omitted: heavy-job 1.1 attaches extra
@# weight slots to the WorkflowJob flyweight OneOffExecutor on the controller,
@# deadlocking startup when weight > controller numExecutors.
    <org.jenkinsci.plugins.workflow.job.properties.DurabilityHintJobProperty>
      <hint>SURVIVABLE_NONATOMIC</hint>
    </org.jenkinsci.plugins.workflow.job.properties.DurabilityHintJobProperty>
@(SNIPPET(
    'property_parameters-definition',
    parameters=parameters,
))@
@[if trigger_jobs or trigger_timer is not None]@
    <org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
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
    </org.jenkinsci.plugins.workflow.job.properties.PipelineTriggersJobProperty>
@[end if]@
  </properties>
  <definition class="org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition" plugin="workflow-cps">
    <script>@ESCAPE(pipeline_script)</script>
    <sandbox>true</sandbox>
  </definition>
  <triggers/>
  <disabled>@('true' if disabled else 'false')</disabled>
</flow-definition>
