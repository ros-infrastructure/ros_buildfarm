# ROS Buildfarm Jenkins Pipeline Shared Library

This directory hosts the Jenkins Global Trusted Pipeline Library for `ros_buildfarm`, configured in Jenkins JCasC (`unclassified.globalLibraries`) with `libraryPath: "pipeline-library"`.

## Scope

This library targets **ROS 2 (`colcon`)** CI Pipeline jobs (validated on ROS 2 `rolling` Ubuntu `resolute` `amd64`). Legacy ROS 1 (`catkin_make_isolated`) and Ubuntu Bionic branches are intentionally omitted because all ROS 1 distributions (Noetic EOL May 2025) and Ubuntu Bionic (EOL May 2023) are end-of-life.

### Components

- `vars/rosCiJob.groovy`: Pipeline entrypoint handling parameter resolution, pre-allocation `node(nodeLabel)` retry, in-node `timeout` (matching Freestyle's `build-wrapper_build-timeout` so queue wait does not count against build timeout), agent health checks, optional `Prepare Underlay` (`copyArtifacts` + tar extraction), Docker CI stages (`Prepare Workspace` -> `Generate CI Tasks` -> `Create Workspace` -> `Build and Install` / `Build and Test` -> `Compress Install Space`), workspace cleanup, and post-build publishers (`recordIssues`, `archiveArtifacts`, `xunit`).
- `src/org/ros/buildfarm/AgentHealthCheck.groovy`: `@NonCPS` Jenkins-internal preflight checks (`DiskSpaceMonitor` threshold and Docker smoke-test failure handling) that mark unhealthy agents temporarily offline and reschedule the build with identical parameters without requiring `ScriptApproval` entries in job `config.xml`.
- `src/org/ros/buildfarm/CiCommandBuilder.groovy`: Pure `Serializable` shell-script builder preserving `ros_buildfarm/templates/ci/ci_job.xml.em` section markers (`# BEGIN SECTION` / `# END SECTION`), `subprocess_reaper.py` guards, and Docker invocations.

Deferred to follow-up PRs:
- `shared_ccache`, `upload_directory`, `benchmark_patterns`, `show_images`, `show_plots`
- `release` / `devel` / `doc` Pipeline entrypoints

## Operational Note: Controller Restarts and `quietDown`

`cookbook-ros-buildfarm` installs `/var/lib/jenkins/init.groovy.d/03-start-quiet.groovy`, which calls `Jenkins.get().doQuietDown()` on every controller startup. While Jenkins stays in `quietDown` (`Pausing (Preparing for shutdown)`), resuming Pipeline `node(...)` blocks cannot reattach to agents. `workflow-durable-task-step`'s `ExecutorStepExecution.AnomalousStatus` `PeriodicWork` runs 7 minutes after boot and recurs every 5 minutes, cancelling any still-unattached `node` block (and its nested `sh` step) after ~12 minutes.

To let in-flight Pipeline jobs reattach cleanly after a Jenkins restart, cancel quiet-down (`Manage Jenkins -> Cancel Quiet Down` or `POST /cancelQuietDown`) within ~12 minutes of controller startup, or set `default['ros_buildfarm']['jenkins']['start_quiet'] = false` via `cookbook-ros-buildfarm`.

## Example Job Wrapper (`<sandbox>true</sandbox>`)

```groovy
@Library('ros-buildfarm') _
rosCiJob([
  rosdistroName: 'rolling',
  osName: 'ubuntu',
  osCodeName: 'resolute',
  arch: 'amd64',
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
  reposFileUrls: ['https://github.com/ros2/ros2/raw/rolling/ros2.repos'],
  singleStage: true,
  buildToolArgs: '--cmake-args -DCMAKE_BUILD_TYPE=Release -DSKIP_MULTI_RMW_TESTS=1 --no-warn-unused-cli',
  buildToolTestArgs: '--retest-until-pass 2 --ctest-args -LE xfail --pytest-args -m "not xfail" --executor parallel',
])
```
