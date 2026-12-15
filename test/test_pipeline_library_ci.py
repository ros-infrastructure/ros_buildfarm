# Copyright 2026 Open Source Robotics Foundation, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import pathlib
import re

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
LIB_ROOT = REPO_ROOT / 'pipeline-library'
VARS_DIR = LIB_ROOT / 'vars'
SRC_DIR = LIB_ROOT / 'src' / 'org' / 'ros' / 'buildfarm'


def _mask_comments_and_strings(text: str) -> str:
    no_block_comments = re.sub(
        r'/\*.*?\*/', lambda m: ' ' * len(m.group(0)), text, flags=re.DOTALL)
    no_line_comments = re.sub(
        r'//.*', lambda m: ' ' * len(m.group(0)), no_block_comments)
    return re.sub(
        r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"",
        lambda m: ' ' * len(m.group(0)),
        no_line_comments,
    )


def _assert_balanced_groovy(text: str) -> None:
    stripped = _mask_comments_and_strings(text)
    pairs = {'}': '{', ')': '(', ']': '['}
    stack = []
    for ch in stripped:
        if ch in '{([':
            stack.append(ch)
        elif ch in pairs:
            assert stack and stack.pop() == pairs[ch]
    assert not stack


def _assert_cps_safe(text: str) -> None:
    stripped = _mask_comments_and_strings(text)
    assert re.search(r'\.(each|collect|findAll)\s*[\(\{]', stripped) is None
    assert 'synchronized' not in stripped
    assert 'Matcher' not in text


def test_library_scope():
    var_files = sorted(p.name for p in VARS_DIR.glob('*.groovy'))
    src_files = sorted(p.name for p in SRC_DIR.glob('*.groovy'))
    assert var_files == ['rosCiJob.groovy']
    assert src_files == ['AgentHealthCheck.groovy', 'CiCommandBuilder.groovy']


def test_agent_health_check_contract():
    src = (SRC_DIR / 'AgentHealthCheck.groovy').read_text(encoding='utf-8')
    _assert_balanced_groovy(src)
    _assert_cps_safe(src)
    for token in (
        'package org.ros.buildfarm',
        'class AgentHealthCheck implements Serializable',
        '@NonCPS',
        'static Map checkFreeDiskSpace(String nodeName, def rawBuild)',
        'static Map handleDockerFailure(String nodeName, def rawBuild, int exitCode)',
        'DiskSpaceMonitor',
        'computer.setTemporarilyOffline(true, diskSpace)',
        'new UserCause(null, "\'docker run\' failed")',
        'job.scheduleBuild2(1, actions as Action[])',
    ):
        assert token in src


def test_ci_command_builder_contract():
    src = (SRC_DIR / 'CiCommandBuilder.groovy').read_text(encoding='utf-8')
    _assert_balanced_groovy(src)
    _assert_cps_safe(src)
    for token in (
        'package org.ros.buildfarm',
        'class CiCommandBuilder implements Serializable',
        'static void validateConfig(Map cfg)',
        'static String buildDockerInfoScript()',
        'static String buildDockerCheckScript(Map cfg)',
        'static String buildBootstrapScript(Map cfg)',
        'static String buildTaskGenerationScript(Map cfg)',
        'static String buildCreateWorkspaceScript(Map cfg)',
        'static String buildBuildAndInstallScript(Map cfg)',
        'static String buildBuildAndTestScript(Map cfg)',
        'static String buildCompressInstallSpaceScript(Map cfg)',
        'static String buildCleanupWorkspaceScript()',
        'static String archivePattern(Map cfg)',
        'static String warningsPattern()',
        'private static String buildDockerStageScript(',
        "--build-tool 'colcon'",
        '--ros-version 2',
        'scripts/ci/run_ci_job.py',
        'scripts/ci/create_workspace_archive.py',
        'scripts/subprocess_reaper.py',
        'scripts/misc/docker_pull_baseimage.py',
        'ws/log/build_*/*/stdout_stderr.log',
        'ros2-${cfg.rosdistroName}-linux-${cfg.osCodeName}-${cfg.arch}-ci',
        '${prefix}.tar.bz2,${prefix}-CHECKSUM',
    ):
        assert token in src


def test_ros_ci_job_entrypoint_contract():
    src = (VARS_DIR / 'rosCiJob.groovy').read_text(encoding='utf-8')
    _assert_balanced_groovy(src)
    _assert_cps_safe(src)
    for token in (
        'import org.ros.buildfarm.AgentHealthCheck',
        'import org.ros.buildfarm.CiCommandBuilder',
        'def call(Map cfg = [:])',
        'CiCommandBuilder.validateConfig(cfg)',
        "timeout(time: timeoutMinutes, unit: 'MINUTES')",
        'for (int nodeAttempt = 0; nodeAttempt < 2; nodeAttempt++)',
        'node(nodeLabel)',
        'AgentHealthCheck.checkFreeDiskSpace(env.NODE_NAME, currentBuild.rawBuild)',
        'AgentHealthCheck.handleDockerFailure(env.NODE_NAME, currentBuild.rawBuild, dockerRc)',
        'withEnv(paramEnv)',
        "stage('Check Agent Health')",
        "stage('Prepare Workspace')",
        "stage('Generate CI Tasks')",
        "stage('Create Workspace')",
        "stage('Build and Install')",
        "stage('Compress Install Space')",
        "stage('Build and Test')",
        "stage('Cleanup Build Artifacts')",
        "stage('Publish Results')",
        'recordIssues(',
        'cmake(pattern: warningsPattern)',
        'gcc(pattern: warningsPattern)',
        "clangTidy(pattern: '')",
        "minimumSeverity: 'WARNING_LOW'",
        "checksAnnotationScope: 'ALL'",
        'archiveArtifacts(',
        'artifacts: CiCommandBuilder.archivePattern(cfg)',
        'xunit(',
        'CTest(',
        'GoogleTest(',
        'JUnit(',
        "failed(unstableThreshold: '0')",
        'thresholdMode: 1',
    ):
        assert token in src
    assert 'pytestJunitCompliant' not in src
    assert 'rosVersion == 1' not in src
    # timeout must be inside node(nodeLabel) so queue wait does not eat into build timeout
    assert src.index('node(nodeLabel)') < src.index(
        "timeout(time: timeoutMinutes, unit: 'MINUTES')"
    )
