# ROS Buildfarm Jenkins Pipeline Shared Library (`ci-nightly-release`)

This directory hosts the Jenkins Global Trusted Pipeline Library for `ros_buildfarm`, configured in Jenkins JCasC (`unclassified.globalLibraries`) with `libraryPath: "pipeline-library"`.

## Scope (Initial Branch)

This branch contains **only** the Shared Library components required for standalone ROS 2 CI nightly jobs (`lyrical` `ci-nightly-release` / `Lci__nightly-release_ubuntu_resolute_amd64`):

- `vars/rosCiJob.groovy`: Pipeline entrypoint handling parameter resolution, pre-allocation `node(nodeLabel)` retry, in-node `timeout` (matching Freestyle's `build-wrapper_build-timeout` so queue wait does not count against build timeout), agent health checks, Docker CI stages (`Prepare Workspace` → `Generate CI Tasks` → `Create Workspace` → `Build and Install` → `Compress Install Space` → `Build and Test`), workspace cleanup, and post-build publishers (`recordIssues`, `archiveArtifacts`, `xunit`).
- `src/org/ros/buildfarm/AgentHealthCheck.groovy`: `@NonCPS` Jenkins-internal preflight checks (`DiskSpaceMonitor` threshold + Docker smoke-test failure handling) that mark unhealthy agents temporarily offline and reschedule the build with identical parameters without requiring `ScriptApproval` entries in job `config.xml`.
- `src/org/ros/buildfarm/CiCommandBuilder.groovy`: Pure `Serializable` shell-script builder preserving `ros_buildfarm/templates/ci/ci_job.xml.em` section markers (`# BEGIN SECTION` / `# END SECTION`), `subprocess_reaper.py` guards, and Docker invocations.

Out of scope for this initial branch (deferred to follow-up iterations):
- `underlay_from_ci_jobs` (`CopyArtifact`)
- `shared_ccache` (`nightly-debug`)
- `upload_directory` (`publish-over-ssh` on `nightly-cyclonedds`)
- `benchmark_patterns` / `show_images` / `show_plots` (`benchmark`, `nightly-performance`)
- `release` / `devel` / `doc` Pipeline entrypoints

## Example Job Wrapper (`<sandbox>true</sandbox>`)

```groovy
@Library('ros-buildfarm@master') _
rosCiJob([
  rosdistroName: 'lyrical',
  rosVersion: 2,
  osName: 'ubuntu',
  osCodeName: 'resolute',
  arch: 'amd64',
  buildTool: 'colcon',
  nodeLabel: 'ci-agent',
  timeoutMinutes: 480,
  timezone: 'America/Los_Angeles',
  rosBuildfarmRepoUrl: 'https://github.com/ros-infrastructure/ros_buildfarm.git',
  rosBuildfarmRepoVersion: 'master',
  repositoryUrls: ['http://repo.ros2.org/ubuntu/testing'],
  repositoryKeys: ['''...'''],
  envVars: [
    'CONNEXTDDS_DIR=/opt/rti.com/rti_connext_dds-7.7.0',
    'ROS_PYTHON_VERSION=3',
    'RTI_NC_LICENSE_ACCEPTED=yes',
  ],
  reposFileUrls: ['https://github.com/ros2/ros2/raw/lyrical/ros2.repos'],
  packageSelectionArgs: '--packages-ignore rmw_fastrtps_dynamic_cpp',
  buildToolArgs: '--cmake-args -DCMAKE_BUILD_TYPE=Release -DSKIP_MULTI_RMW_TESTS=1 --no-warn-unused-cli',
  buildToolTestArgs: '--retest-until-pass 2 --ctest-args -LE xfail --pytest-args -m "not xfail"',
])
```
