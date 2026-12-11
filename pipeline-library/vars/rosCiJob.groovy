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

import org.ros.buildfarm.AgentHealthCheck
import org.ros.buildfarm.CiCommandBuilder

/**
 * Jenkins Pipeline entrypoint for standalone ROS 2 CI nightly jobs
 * (initially scoped to lyrical ci-nightly-release).
 *
 * Designed to be called from a thin, sandboxed Pipeline job wrapper:
 *   @Library('ros-buildfarm@master') _
 *   rosCiJob([...])
 */
def call(Map cfg = [:]) {
  CiCommandBuilder.validateConfig(cfg)

  String nodeLabel = (cfg.nodeLabel ?: 'ci-agent') as String
  int timeoutMinutes = (cfg.timeoutMinutes ?: 480) as int

  boolean skipCleanup = resolveBoolParam(cfg, 'skip_cleanup', 'skipCleanup', false)
  boolean packageDependencies = resolveBoolParam(cfg, 'package_dependencies', 'packageDependencies', false)
  boolean singleStage = resolveBoolParam(cfg, 'single_stage', 'singleStage', false)

  List<String> paramEnv = [
    "skip_cleanup=${skipCleanup}",
    "install_packages=${resolveStringParam(cfg, 'install_packages', 'installPackages', '')}",
    "repos_file_urls=${resolveStringParam(cfg, 'repos_file_urls', 'reposFileUrls', '')}",
    "repository_names=${resolveStringParam(cfg, 'repository_names', 'repositoryNames', '')}",
    "package_names=${resolveStringParam(cfg, 'package_names', 'packageNames', '')}",
    "package_dependencies=${packageDependencies}",
    "test_branch=${resolveStringParam(cfg, 'test_branch', 'testBranch', '')}",
    "package_selection_args=${resolveStringParam(cfg, 'package_selection_args', 'packageSelectionArgs', '')}",
    "build_tool_args=${resolveStringParam(cfg, 'build_tool_args', 'buildToolArgs', '')}",
    "build_tool_test_args=${resolveStringParam(cfg, 'build_tool_test_args', 'buildToolTestArgs', '')}",
    "single_stage=${singleStage}",
  ]

  for (int nodeAttempt = 0; nodeAttempt < 2; nodeAttempt++) {
    boolean enteredNode = false
    try {
      node(nodeLabel) {
        enteredNode = true
        // Start timeout after node allocation so queue wait does not consume build timeout,
        // matching Freestyle's build-wrapper_build-timeout behavior.
        timeout(time: timeoutMinutes, unit: 'MINUTES') {
          boolean agentUnhealthy = false

          stage('Check Agent Health') {
            Map diskCheck = AgentHealthCheck.checkFreeDiskSpace(env.NODE_NAME, currentBuild.rawBuild)
            echoLogs(diskCheck.logs as List)
            if (!diskCheck.ok) {
              currentBuild.result = 'ABORTED'
              agentUnhealthy = true
            }
            if (!agentUnhealthy) {
              sh(label: 'Host and Docker Info', script: CiCommandBuilder.buildDockerInfoScript())
              int dockerRc = sh(
                label: 'Check Docker Status',
                returnStatus: true,
                script: CiCommandBuilder.buildDockerCheckScript(cfg),
              )
              if (dockerRc != 0) {
                Map dockerFailure = AgentHealthCheck.handleDockerFailure(env.NODE_NAME, currentBuild.rawBuild, dockerRc)
                echoLogs(dockerFailure.logs as List)
                currentBuild.result = 'ABORTED'
                agentUnhealthy = true
              }
            }
          }

          if (!agentUnhealthy) {
            boolean archiveCreated = false
            Throwable buildError = null
            try {
              withEnv(paramEnv) {
                stage('Prepare Workspace') {
                  retry(3) {
                    sh(label: 'Prepare Workspace', script: CiCommandBuilder.buildBootstrapScript(cfg))
                  }
                }
                stage('Generate CI Tasks') {
                  sh(label: 'Generate CI Tasks', script: CiCommandBuilder.buildTaskGenerationScript(cfg))
                }
                stage('Create Workspace') {
                  sh(label: 'Create Workspace', script: CiCommandBuilder.buildCreateWorkspaceScript(cfg))
                }
                if (!singleStage) {
                  stage('Build and Install') {
                    sh(label: 'Build and Install', script: CiCommandBuilder.buildBuildAndInstallScript(cfg))
                  }
                  stage('Compress Install Space') {
                    sh(label: 'Compress Install Space', script: CiCommandBuilder.buildCompressInstallSpaceScript(cfg))
                    archiveCreated = true
                  }
                }
                stage('Build and Test') {
                  sh(label: 'Build and Test', script: CiCommandBuilder.buildBuildAndTestScript(cfg))
                }
                if (singleStage) {
                  stage('Compress Install Space') {
                    sh(label: 'Compress Install Space', script: CiCommandBuilder.buildCompressInstallSpaceScript(cfg))
                    archiveCreated = true
                  }
                }
              }
            } catch (Throwable err) {
              buildError = err
              throw err
            } finally {
              stage('Cleanup Build Artifacts') {
                if (!skipCleanup) {
                  runPostStep('cleanup workspace', buildError) {
                    sh(label: 'Cleanup Build Artifacts', script: CiCommandBuilder.buildCleanupWorkspaceScript())
                  }
                }
              }
              stage('Publish Results') {
                runPostStep('warnings-ng', buildError) {
                  publishWarnings(cfg)
                }
                runPostStep('archiveArtifacts', buildError) {
                  archiveArtifacts(
                    artifacts: CiCommandBuilder.archivePattern(cfg),
                    allowEmptyArchive: (buildError != null && !archiveCreated),
                    onlyIfSuccessful: false,
                    fingerprint: false,
                    defaultExcludes: true,
                    caseSensitive: true,
                    followSymlinks: true,
                  )
                }
                runPostStep('xunit', buildError) {
                  publishXunit(cfg)
                }
              }
            }
          }
        }
      }
      break
    } catch (Throwable err) {
      if (enteredNode || nodeAttempt == 1) {
        throw err
      }
      echo "Re-requesting node(${nodeLabel}) after pre-allocation queue interruption: ${err}"
    }
  }
}

private void echoLogs(List logs) {
  if (logs == null) {
    return
  }
  for (int i = 0; i < logs.size(); i++) {
    echo(logs[i] as String)
  }
}

private boolean resolveBoolParam(Map cfg, String paramName, String cfgKey, boolean defaultValue) {
  if (params != null && params.containsKey(paramName) && params[paramName] != null) {
    return params[paramName] == true || params[paramName].toString() == 'true'
  }
  if (cfg.containsKey(cfgKey) && cfg[cfgKey] != null) {
    return cfg[cfgKey] == true || cfg[cfgKey].toString() == 'true'
  }
  return defaultValue
}

private String resolveStringParam(Map cfg, String paramName, String cfgKey, String defaultValue) {
  if (params != null && params.containsKey(paramName) && params[paramName] != null) {
    return params[paramName].toString()
  }
  if (cfg.containsKey(cfgKey) && cfg[cfgKey] != null) {
    def value = cfg[cfgKey]
    if (value instanceof List) {
      return (value as List).join(' ')
    }
    return value.toString()
  }
  return defaultValue
}

private void runPostStep(String label, Throwable buildError, Closure body) {
  if (buildError == null) {
    body()
    return
  }
  try {
    body()
  } catch (Throwable postErr) {
    echo "WARNING: Post-build step '${label}' failed after earlier build error: ${postErr}"
  }
}

private void publishWarnings(Map cfg) {
  String warningsPattern = CiCommandBuilder.warningsPattern(cfg)
  String unstableThreshold = (cfg.warningsUnstableThreshold != null ? cfg.warningsUnstableThreshold : '1') as String
  List qualityGates = []
  if (unstableThreshold) {
    qualityGates.add([threshold: unstableThreshold as int, type: 'TOTAL', criticality: 'UNSTABLE'])
  }
  recordIssues(
    tools: [
      cmake(pattern: warningsPattern),
      gcc(pattern: warningsPattern),
      clangTidy(pattern: ''),
    ],
    filters: [
      excludeMessage('^Manually-specified variables were not used by the project:$'),
    ],
    ignoreFailedBuilds: true,
    enabledForFailure: false,
    aggregatingResults: false,
    blameDisabled: false,
    skipPublishingChecks: false,
    checksAnnotationScope: 'ALL',
    failOnError: false,
    minimumSeverity: 'WARNING_LOW',
    qualityGates: qualityGates,
    trendChartType: 'AGGREGATION_TOOLS',
  )
}

private void publishXunit(Map cfg) {
  int rosVersion = CiCommandBuilder.resolveRosVersion(cfg)
  boolean pytestJunitCompliant = (cfg.pytestJunitCompliant != false)
  List xunitTools = []
  if (rosVersion == 1) {
    xunitTools.add(GoogleTest(
      pattern: 'ws/test_results/**/*.xml',
      deleteOutputFiles: true,
      failIfNotNew: true,
      skipNoTestFiles: true,
      stopProcessingIfError: true,
    ))
  } else {
    xunitTools.add(CTest(
      pattern: 'ws/test_results/*/Testing/*/Test.xml',
      deleteOutputFiles: true,
      failIfNotNew: true,
      skipNoTestFiles: true,
      stopProcessingIfError: true,
    ))
    xunitTools.add(GoogleTest(
      pattern: 'ws/test_results/**/*.gtest.xml',
      deleteOutputFiles: true,
      failIfNotNew: true,
      skipNoTestFiles: true,
      stopProcessingIfError: true,
    ))
    if (pytestJunitCompliant) {
      xunitTools.add(JUnit(
        pattern: 'ws/test_results/*/pytest.xml',
        deleteOutputFiles: true,
        failIfNotNew: true,
        skipNoTestFiles: true,
        stopProcessingIfError: true,
      ))
      xunitTools.add(JUnit(
        pattern: 'ws/test_results/**/*.xunit.xml',
        deleteOutputFiles: true,
        failIfNotNew: true,
        skipNoTestFiles: true,
        stopProcessingIfError: true,
      ))
    } else {
      xunitTools.add(GoogleTest(
        pattern: 'ws/test_results/*/pytest.xml',
        deleteOutputFiles: true,
        failIfNotNew: true,
        skipNoTestFiles: true,
        stopProcessingIfError: true,
      ))
      xunitTools.add(GoogleTest(
        pattern: 'ws/test_results/**/*.xunit.xml',
        deleteOutputFiles: true,
        failIfNotNew: true,
        skipNoTestFiles: true,
        stopProcessingIfError: true,
      ))
    }
  }
  xunit(
    tools: xunitTools,
    thresholds: [
      failed(unstableThreshold: '0'),
      skipped(),
    ],
    thresholdMode: 1,
    testTimeMargin: '3000',
    sleepTime: 0,
    reduceLog: false,
    followSymlink: true,
  )
}
