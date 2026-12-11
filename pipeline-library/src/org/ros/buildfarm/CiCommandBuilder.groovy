// Copyright 2026 Open Source Robotics Foundation, Inc.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

package org.ros.buildfarm

/**
 * Pure shell-script builder for standalone ROS 2 CI nightly Pipeline jobs
 * (initially scoped to lyrical ci-nightly-release).
 *
 * Mirrors ros_buildfarm/templates/ci/ci_job.xml.em section markers and Docker
 * workflow while keeping scripts small, deterministic, and CPS-serializable.
 */
class CiCommandBuilder implements Serializable {
  private static final long serialVersionUID = 1L

  static void validateConfig(Map cfg) {
    if (cfg == null) {
      throw new IllegalArgumentException('rosCiJob requires a non-null configuration map')
    }
    List<String> required = ['rosdistroName', 'osName', 'osCodeName', 'arch', 'rosBuildfarmRepoUrl']
    for (int i = 0; i < required.size(); i++) {
      String key = required[i]
      if (!cfg[key] || !(cfg[key] as String).trim()) {
        throw new IllegalArgumentException("rosCiJob requires non-empty config key: ${key}")
      }
    }
    List<String> identifierKeys = ['rosdistroName', 'osName', 'osCodeName', 'arch']
    for (int i = 0; i < identifierKeys.size(); i++) {
      String key = identifierKeys[i]
      String val = cfg[key] as String
      if (!val.matches('^[A-Za-z0-9_.-]+$')) {
        throw new IllegalArgumentException("Invalid ${key}: ${val}")
      }
    }
    List urls = (List) (cfg.repositoryUrls ?: [])
    if (urls.isEmpty()) {
      throw new IllegalArgumentException('rosCiJob requires at least one entry in repositoryUrls')
    }
    int rosVersion = resolveRosVersion(cfg)
    if (!(rosVersion in [1, 2])) {
      throw new IllegalArgumentException("Unsupported rosVersion: ${rosVersion}")
    }
    String buildTool = resolveBuildTool(cfg)
    if (!buildTool.matches('^[A-Za-z0-9_.-]+$')) {
      throw new IllegalArgumentException("Invalid buildTool: ${buildTool}")
    }
    validatedEnvVars(cfg)
  }

  static int resolveRosVersion(Map cfg) {
    return (cfg.rosVersion != null ? cfg.rosVersion : 2) as int
  }

  static String resolveBuildTool(Map cfg) {
    return (cfg.buildTool ?: 'colcon') as String
  }

  static String resolveBaseImage(Map cfg) {
    String base = (cfg.dockerBaseImageOverride ?: cfg.osName) as String
    return "${base}:${cfg.osCodeName}"
  }

  static String buildDockerInfoScript() {
    return [
      'set -e',
      section('cpu info', 'lscpu || true'),
      section('docker version', 'docker version'),
      section('docker info', 'docker info'),
    ].join('\n')
  }

  static String buildDockerCheckScript(Map cfg) {
    String baseImage = resolveBaseImage(cfg)
    return [
      'echo "# BEGIN SECTION: Check docker status"',
      'echo "Testing trivial docker invocation..."',
      'set +e',
      "docker run --rm ${shellQuote(baseImage)} true",
      'DOCKER_CHECK_RC=$?',
      'echo "\'docker run\' returned $DOCKER_CHECK_RC"',
      'echo "# END SECTION"',
      'exit $DOCKER_CHECK_RC',
    ].join('\n')
  }

  static String buildBootstrapScript(Map cfg) {
    String url = cfg.rosBuildfarmRepoUrl as String
    String ver = (cfg.rosBuildfarmRepoVersion ?: '') as String
    boolean isSha = ver.length() == 40 && ver.toLowerCase().replaceAll('[0-9a-f]', '').isEmpty()
    String cloneCmd
    if (isSha) {
      cloneCmd = "git clone ${shellQuote(url)} \"\$WORKSPACE/ros_buildfarm\" && git -C \"\$WORKSPACE/ros_buildfarm\" checkout ${shellQuote(ver)}"
    } else if (ver) {
      cloneCmd = "git clone --depth 1 -b ${shellQuote(ver)} ${shellQuote(url)} \"\$WORKSPACE/ros_buildfarm\""
    } else {
      cloneCmd = "git clone --depth 1 ${shellQuote(url)} \"\$WORKSPACE/ros_buildfarm\""
    }

    List<String> keyCmds = [
      'rm -fr "$WORKSPACE/keys"',
      'mkdir -p "$WORKSPACE/keys"',
    ]
    List keys = (List) (cfg.repositoryKeys ?: [])
    for (int i = 0; i < keys.size(); i++) {
      keyCmds.add("cat <<'ROSBF_KEY_EOF_${i}' > \"\$WORKSPACE/keys/${i}.asc\"")
      keyCmds.add((keys[i] ?: '') as String)
      keyCmds.add("ROSBF_KEY_EOF_${i}")
    }

    return [
      'set -e',
      section(
        'Clone ros_buildfarm',
        'rm -fr "$WORKSPACE/ros_buildfarm"',
        cloneCmd,
        'git -C "$WORKSPACE/ros_buildfarm" --no-pager log -n 1',
        'rm -fr "$WORKSPACE/ros_buildfarm/.git" "$WORKSPACE/ros_buildfarm/doc"',
      ),
      section('Write PGP repository keys', keyCmds as String[]),
    ].join('\n')
  }

  static String buildTaskGenerationScript(Map cfg) {
    String rosdistro = cfg.rosdistroName as String
    String osName = cfg.osName as String
    String osCodeName = cfg.osCodeName as String
    String arch = cfg.arch as String
    String buildTool = resolveBuildTool(cfg)
    int rosVersion = resolveRosVersion(cfg)
    String timezone = (cfg.timezone ?: 'America/Los_Angeles') as String
    String imageTag = "\$DOCKER_IMAGE_PREFIX.ci_task_generation.${rosdistro}"

    List<String> envVars = validatedEnvVars(cfg)
    List<String> quotedEnvVars = []
    for (int i = 0; i < envVars.size(); i++) {
      quotedEnvVars.add(shellQuote(envVars[i]))
    }
    String envArgs = quotedEnvVars.isEmpty() ? '' : " --env-vars ${quotedEnvVars.join(' ')}"

    List skipKeys = (List) (cfg.skipRosdepKeys ?: [])
    List<String> quotedSkipKeys = []
    for (int i = 0; i < skipKeys.size(); i++) {
      quotedSkipKeys.add(shellQuote(skipKeys[i] as String))
    }
    String skipRosdepArgs = quotedSkipKeys.isEmpty() ? ' --skip-rosdep-keys' : " --skip-rosdep-keys ${quotedSkipKeys.join(' ')}"

    String runCiCmd = [
      'python3 -u "$WORKSPACE/ros_buildfarm/scripts/ci/run_ci_job.py"',
      shellQuote(rosdistro),
      shellQuote(osName),
      shellQuote(osCodeName),
      shellQuote(arch),
      buildRepositoryArgs(cfg),
      "--build-tool ${shellQuote(buildTool)}",
      "--ros-version ${rosVersion}${envArgs}",
      '--dockerfile-dir "$WORKSPACE/docker_generating_dockers"',
      '--repos-file-urls $repos_file_urls',
      '--repository-names $repository_names',
      '--package-names $package_names',
      '$package_dependencies_arg',
      '--test-branch "$test_branch"',
      skipRosdepArgs.trim(),
      '--install-packages $install_packages',
      '--workspace-mount-point /tmp/ws',
      '$single_stage_arg',
      '--package-selection-args $package_selection_args',
      '--build-tool-args $build_tool_args',
      '--build-tool-test-args $build_tool_test_args',
    ].join(' ')

    return [
      'set -e',
      'rm -fr "$WORKSPACE/docker_generating_dockers"',
      'mkdir -p "$WORKSPACE/docker_generating_dockers"',
      startReaper('docker_generating_dockers'),
      '[ -z "${EXECUTOR_NUMBER:-}" ] && export EXECUTOR_NUMBER=0',
      'export DOCKER_IMAGE_PREFIX="executor_$EXECUTOR_NUMBER"',
      section(
        'Generate Dockerfile - CI tasks',
        "export TZ=${shellQuote(timezone)}",
        'export PYTHONPATH="$WORKSPACE/ros_buildfarm:${PYTHONPATH:-}"',
        'package_dependencies_arg=""',
        'if [ "${package_dependencies:-false}" = "true" ]; then package_dependencies_arg=--package-dependencies; fi',
        'single_stage_arg=""',
        'if [ "${single_stage:-false}" = "true" ]; then single_stage_arg=--single-stage; fi',
        runCiCmd,
      ),
      section(
        'Build Dockerfile - generating CI tasks',
        'cd "$WORKSPACE/docker_generating_dockers"',
        'python3 -u "$WORKSPACE/ros_buildfarm/scripts/misc/docker_pull_baseimage.py"',
        "docker build --force-rm --platform=linux/${arch} -t \"${imageTag}\" .",
      ),
      section(
        'Run Dockerfile - generating CI tasks',
        'rm -fr "$WORKSPACE/docker_create_workspace" "$WORKSPACE/docker_build_and_install" "$WORKSPACE/docker_build_and_test"',
        'mkdir -p "$WORKSPACE/docker_create_workspace" "$WORKSPACE/docker_build_and_install" "$WORKSPACE/docker_build_and_test"',
        'export PODMAN_USERNS=keep-id',
        "docker run --rm --cidfile=\"\$WORKSPACE/docker_generating_dockers/docker.cid\" -e=HOME=/home/buildfarm -v \"\$WORKSPACE/ros_buildfarm:/tmp/ros_buildfarm:ro\" -v \"\$WORKSPACE/docker_create_workspace:/tmp/docker_create_workspace\" -v \"\$WORKSPACE/docker_build_and_install:/tmp/docker_build_and_install\" -v \"\$WORKSPACE/docker_build_and_test:/tmp/docker_build_and_test\" \"${imageTag}\"",
        'cd "$WORKSPACE"',
      ),
    ].join('\n')
  }

  static String buildCreateWorkspaceScript(Map cfg) {
    String rosdistro = cfg.rosdistroName as String
    String arch = cfg.arch as String
    String imageTag = "\$DOCKER_IMAGE_PREFIX.ci_create_workspace.${rosdistro}"
    return [
      'set -e',
      startReaper('docker_create_workspace'),
      'export DOCKER_IMAGE_PREFIX=$(date +%s.%N)',
      section(
        'Build Dockerfile - create workspace',
        'cd "$WORKSPACE/docker_create_workspace"',
        'python3 -u "$WORKSPACE/ros_buildfarm/scripts/misc/docker_pull_baseimage.py"',
        "docker build --force-rm --platform=linux/${arch} -t \"${imageTag}\" .",
      ),
      section(
        'Run Dockerfile - create workspace',
        'rm -fr "$WORKSPACE/ws/src"',
        'mkdir -p "$WORKSPACE/ws/src"',
        'export PODMAN_USERNS=keep-id',
        "docker run --rm --cidfile=\"\$WORKSPACE/docker_create_workspace/docker.cid\" -v \"\$WORKSPACE/ros_buildfarm:/tmp/ros_buildfarm:ro\" -v \"\$WORKSPACE/ws:/tmp/ws\" \"${imageTag}\"",
        'cd "$WORKSPACE"',
      ),
      section(
        'Copy dependency list',
        '/bin/cp -f "$WORKSPACE/ws/install_list_build.txt" "$WORKSPACE/docker_build_and_install/install_list_build.txt"',
        '/bin/cp -f "$WORKSPACE/ws/install_list_build.txt" "$WORKSPACE/docker_build_and_test/install_list_build.txt"',
        '/bin/cp -f "$WORKSPACE/ws/install_list_test.txt" "$WORKSPACE/docker_build_and_test/install_list_test.txt"',
      ),
    ].join('\n')
  }

  static String buildBuildAndInstallScript(Map cfg) {
    String rosdistro = cfg.rosdistroName as String
    String arch = cfg.arch as String
    String imageTag = "\$DOCKER_IMAGE_PREFIX.ci_build_and_install.${rosdistro}"
    return [
      'set -e',
      startReaper('docker_build_and_install'),
      'export DOCKER_IMAGE_PREFIX=$(date +%s.%N)',
      section(
        'Build Dockerfile - build and install',
        'cd "$WORKSPACE/docker_build_and_install"',
        'python3 -u "$WORKSPACE/ros_buildfarm/scripts/misc/docker_pull_baseimage.py"',
        "docker build --force-rm --platform=linux/${arch} -t \"${imageTag}\" .",
      ),
      section(
        'Run Dockerfile - build and install',
        'export PODMAN_USERNS=keep-id',
        "docker run --rm --cidfile=\"\$WORKSPACE/docker_build_and_install/docker.cid\" -v \"\$WORKSPACE/ros_buildfarm:/tmp/ros_buildfarm:ro\" -v \"\$WORKSPACE/ws:/tmp/ws\" \"${imageTag}\"",
        'cd "$WORKSPACE"',
      ),
    ].join('\n')
  }

  static String buildBuildAndTestScript(Map cfg) {
    String rosdistro = cfg.rosdistroName as String
    String arch = cfg.arch as String
    String imageTag = "\$DOCKER_IMAGE_PREFIX.ci_build_and_test.${rosdistro}"
    return [
      'set -e',
      startReaper('docker_build_and_test'),
      'export DOCKER_IMAGE_PREFIX=$(date +%s.%N)',
      section(
        'Build Dockerfile - build and test',
        'cd "$WORKSPACE/docker_build_and_test"',
        'python3 -u "$WORKSPACE/ros_buildfarm/scripts/misc/docker_pull_baseimage.py"',
        "docker build --force-rm --platform=linux/${arch} -t \"${imageTag}\" .",
      ),
      section(
        'Run Dockerfile - build and test',
        'rm -fr "$WORKSPACE/ws/test_results"',
        'mkdir -p "$WORKSPACE/ws/test_results"',
        'export PODMAN_USERNS=keep-id',
        "docker run --rm --cidfile=\"\$WORKSPACE/docker_build_and_test/docker.cid\" -v \"\$WORKSPACE/ros_buildfarm:/tmp/ros_buildfarm:ro\" -v \"\$WORKSPACE/ws:/tmp/ws\" \"${imageTag}\"",
        'cd "$WORKSPACE"',
      ),
    ].join('\n')
  }

  static String buildCompressInstallSpaceScript(Map cfg) {
    String rosdistro = cfg.rosdistroName as String
    String osCodeName = cfg.osCodeName as String
    String arch = cfg.arch as String
    int rosVersion = resolveRosVersion(cfg)
    return [
      'set -e',
      section(
        'Compress install space',
        'export PYTHONPATH="$WORKSPACE/ros_buildfarm:${PYTHONPATH:-}"',
        "python3 -u \"\$WORKSPACE/ros_buildfarm/scripts/ci/create_workspace_archive.py\" ${shellQuote(rosdistro)} ${shellQuote(osCodeName)} ${shellQuote(arch)} --ros-version ${rosVersion} --install-dir \"\$WORKSPACE/ws/install_isolated\" --output-dir \"\$WORKSPACE\"",
      ),
    ].join('\n')
  }

  static String buildCleanupWorkspaceScript() {
    return [
      'set -e',
      section(
        'Clean up to save disk space on agents',
        'rm -fr "$WORKSPACE/ws/build_isolated"',
        'rm -fr "$WORKSPACE/ws/devel_isolated"',
        'rm -fr "$WORKSPACE/ws/install_isolated"',
      ),
    ].join('\n')
  }

  static String archivePattern(Map cfg) {
    int rosVersion = resolveRosVersion(cfg)
    String prefix = "ros${rosVersion}-${cfg.rosdistroName}-linux-${cfg.osCodeName}-${cfg.arch}-ci"
    return "${prefix}.tar.bz2,${prefix}-CHECKSUM"
  }

  static String warningsPattern(Map cfg) {
    return resolveBuildTool(cfg) == 'colcon' ? 'ws/log/build_*/*/stdout_stderr.log' : ''
  }

  static String shellQuote(String value) {
    return "'" + (value ?: '').replace("'", "'\"'\"'") + "'"
  }

  private static String buildRepositoryArgs(Map cfg) {
    List urls = (List) (cfg.repositoryUrls ?: [])
    List keys = (List) (cfg.repositoryKeys ?: [])
    List<String> quotedUrls = []
    for (int i = 0; i < urls.size(); i++) {
      quotedUrls.add(shellQuote(urls[i] as String))
    }
    List<String> parts = ["--distribution-repository-urls ${quotedUrls.join(' ')}"]
    if (!keys.isEmpty()) {
      List<String> keyFiles = []
      for (int i = 0; i < keys.size(); i++) {
        keyFiles.add("\"\$WORKSPACE/keys/${i}.asc\"")
      }
      parts.add("--distribution-repository-key-files ${keyFiles.join(' ')}")
    }
    List customRosdepUrls = (List) (cfg.customRosdepUrls ?: [])
    if (!customRosdepUrls.isEmpty()) {
      List<String> quotedCustom = []
      for (int i = 0; i < customRosdepUrls.size(); i++) {
        quotedCustom.add(shellQuote(customRosdepUrls[i] as String))
      }
      parts.add("--custom-rosdep-urls ${quotedCustom.join(' ')}")
    }
    return parts.join(' ')
  }

  private static List<String> validatedEnvVars(Map cfg) {
    List raw = (List) (cfg.envVars ?: [])
    List<String> result = []
    for (int i = 0; i < raw.size(); i++) {
      String entry = (raw[i] ?: '') as String
      if (!entry.matches('^[A-Za-z_][A-Za-z0-9_]*=[^;\\r\\n`$]*$')) {
        throw new IllegalArgumentException("Invalid envVar entry: ${entry}")
      }
      result.add(entry)
    }
    return result
  }

  private static String startReaper(String subdir) {
    return [
      "python3 -u \"\$WORKSPACE/ros_buildfarm/scripts/subprocess_reaper.py\" \$\$ --cid-file \"\$WORKSPACE/${subdir}/docker.cid\" > \"\$WORKSPACE/${subdir}/subprocess_reaper.log\" 2>&1 &",
      'sleep 1',
    ].join('\n')
  }

  private static String section(String title, String... lines) {
    List<String> out = ["echo \"# BEGIN SECTION: ${title}\""]
    for (int i = 0; i < lines.length; i++) {
      out.add(lines[i])
    }
    out.add('echo "# END SECTION"')
    return out.join('\n')
  }
}
