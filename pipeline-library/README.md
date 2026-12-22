# ROS Buildfarm Jenkins Pipeline Shared Library

This directory hosts the Jenkins Global Trusted Pipeline Library for `ros_buildfarm`, configured in Jenkins JCasC (`unclassified.globalLibraries`) with `libraryPath: "pipeline-library"`.

## Scope

This library targets **ROS 2 (`colcon`)** CI Pipeline jobs (validated on ROS 2 `rolling` Ubuntu `resolute` `amd64`). Legacy ROS 1 (`catkin_make_isolated`) and Ubuntu Bionic branches are intentionally omitted because all ROS 1 distributions (Noetic EOL May 2025) and Ubuntu Bionic (EOL May 2023) are end-of-life.

### Components in `src/org/ros/buildfarm/`

- `AgentHealthCheck.groovy`: `@NonCPS` Jenkins-internal preflight checks (`DiskSpaceMonitor` threshold and Docker smoke-test failure handling) that mark unhealthy agents temporarily offline and reschedule the build with identical parameters without requiring `ScriptApproval` entries in job `config.xml`.
- `CiCommandBuilder.groovy`: Pure `Serializable` shell-script builder preserving `ros_buildfarm/templates/ci/ci_job.xml.em` section markers (`# BEGIN SECTION` / `# END SECTION`), `subprocess_reaper.py` guards, and Docker invocations.

Deferred to follow-up PRs in this series:
- `vars/rosCiJob.groovy` Pipeline entrypoint
- `CIBuildFile` / `ci_job.py` / `ci_pipeline_job.xml.em` job template wiring
- `underlay_from_ci_jobs` support (`Prepare Underlay` stage and read-only underlay mounts)
- `shared_ccache`, `upload_directory`, `benchmark_patterns`, `show_images`, `show_plots`
- `release` / `devel` / `doc` Pipeline entrypoints
