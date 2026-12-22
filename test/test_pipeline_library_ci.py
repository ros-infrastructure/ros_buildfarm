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
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from ros_buildfarm import ci_job
from ros_buildfarm.common import JobValidationError
from ros_buildfarm.config.ci_build_file import CIBuildFile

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
        'static String buildCleanUnderlayDirsScript(Map cfg)',
        'static String buildExtractUnderlayScript(Map cfg)',
        'static List<String> resolveUnderlaySourceJobs(Map cfg)',
        'static List<String> resolveUnderlaySourcePaths(Map cfg)',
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
        "stage('Prepare Underlay')",
        'copyArtifacts(',
        'selector: lastSuccessful()',
        'fingerprintArtifacts: true',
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


def _sample_ci_build_data(**overrides):
    data = {
        'type': 'ci-build',
        'version': 1,
        'build_tool': 'colcon',
        'build_tool_args': (
            '--cmake-args -DCMAKE_BUILD_TYPE=Release '
            '-DSKIP_MULTI_RMW_TESTS=1 --no-warn-unused-cli'
        ),
        'build_tool_test_args': (
            '--retest-until-pass 2 --ctest-args -LE xfail '
            '--pytest-args -m "not xfail" --executor parallel'
        ),
        'build_environment_variables': {
            'CONNEXTDDS_DIR': '/opt/rti.com/rti_connext_dds-7.7.0',
            'ROS_PYTHON_VERSION': '3',
            'RTI_NC_LICENSE_ACCEPTED': 'yes',
        },
        'jenkins_job_label': 'ci-agent',
        'jenkins_job_priority': 50,
        'jenkins_job_schedule': '15 23 * * *',
        'jenkins_job_timeout': 480,
        'jenkins_job_weight': 4,
        'package_selection_args': '',
        'repos_files': ['https://github.com/ros2/ros2/raw/rolling/ros2.repos'],
        'single_stage': True,
        'repositories': {
            'urls': ['http://repo.ros2.org/ubuntu/testing'],
            'keys': [
                (
                    '-----BEGIN PGP PUBLIC KEY BLOCK-----\n'
                    'abc\n'
                    '-----END PGP PUBLIC KEY BLOCK-----'
                )
            ],
        },
        'targets': {'ubuntu': {'resolute': {'amd64': None}}},
    }
    data.update(overrides)
    return data


def _mock_rosdistro_index():
    return SimpleNamespace(
        distributions={
            'noetic': {'distribution_type': 'ros1'},
            'rolling': {'distribution_type': 'ros2'},
        },
    )


def _render_ci_job(
        monkeypatch, bf, rosdistro='rolling', os_code_name='resolute',
        underlay_jobs=None, underlay_paths=None, trigger_jobs=None):
    monkeypatch.setattr(
        ci_job,
        'get_repository',
        lambda: SimpleNamespace(
            url='https://github.com/ros-infrastructure/ros_buildfarm.git',
            version='master',
        ),
    )
    return ci_job._get_ci_job_config(
        _mock_rosdistro_index(),
        rosdistro,
        bf,
        'ubuntu',
        os_code_name,
        'amd64',
        bf.repos_files,
        bf.repository_names,
        bf.package_names,
        bf.package_dependencies,
        underlay_jobs or [],
        underlay_paths or [],
        bf.jenkins_job_schedule,
        trigger_jobs or [],
    )


def test_ci_build_file_pipeline_schema_defaults_and_validation():
    fs_bf = CIBuildFile('nightly-release', _sample_ci_build_data())
    assert fs_bf.job_type == 'freestyle'
    assert fs_bf.pipeline_shared_library == 'ros-buildfarm'

    pipe_bf = CIBuildFile(
        'nightly-release',
        _sample_ci_build_data(
            job_type='pipeline',
            pipeline_shared_library='ros-buildfarm@master',
        ),
    )
    assert pipe_bf.job_type == 'pipeline'
    assert pipe_bf.pipeline_shared_library == 'ros-buildfarm@master'

    with pytest.raises(AssertionError):
        CIBuildFile('bad', _sample_ci_build_data(job_type='unknown'))


def test_ci_pipeline_job_template_renders_valid_flow_definition(monkeypatch):
    bf = CIBuildFile(
        'nightly-release',
        _sample_ci_build_data(
            job_type='pipeline',
            pipeline_shared_library='ros-buildfarm@master',
        ),
    )
    xml_str = _render_ci_job(monkeypatch, bf)
    root = ElementTree.fromstring(xml_str)
    assert root.tag == 'flow-definition'
    assert root.findtext('./definition/sandbox') == 'true'
    assert root.findtext(
        './properties/org.jenkinsci.plugins.workflow.job.properties.'
        'DurabilityHintJobProperty/hint'
    ) == 'SURVIVABLE_NONATOMIC'
    assert root.findtext(
        './properties/org.jenkinsci.plugins.workflow.job.properties.'
        'PipelineTriggersJobProperty/triggers/hudson.triggers.TimerTrigger/spec'
    ) == '15 23 * * *'
    # HeavyJobProperty deadlocks WorkflowJob flyweight OneOffExecutor on the controller
    assert root.find(
        './properties/hudson.plugins.heavy__job.HeavyJobProperty'
    ) is None
    assert root.findtext(
        './properties/jenkins.advancedqueue.priority.strategy.'
        'PriorityJobProperty/priority'
    ) == '50'
    param_names = [
        el.text
        for el in root.findall(
            './properties/hudson.model.ParametersDefinitionProperty/'
            'parameterDefinitions/*/name'
        )
    ]
    assert param_names == [
        'skip_cleanup',
        'install_packages',
        'repos_file_urls',
        'repository_names',
        'package_names',
        'package_dependencies',
        'test_branch',
        'package_selection_args',
        'build_tool_args',
        'build_tool_test_args',
        'single_stage',
    ]
    script = root.findtext('./definition/script')
    assert "@Library('ros-buildfarm@master') _" in script
    assert 'rosCiJob([' in script
    assert "rosdistroName: 'rolling'" in script
    assert 'singleStage: true' in script
    assert "nodeLabel: 'ci-agent'" in script
    assert 'timeoutMinutes: 480' in script
    assert 'CONNEXTDDS_DIR=/opt/rti.com/rti_connext_dds-7.7.0' in script
    assert 'pytestJunitCompliant' not in script
    expected_key = (
        '-----BEGIN PGP PUBLIC KEY BLOCK-----\\n'
        'abc\\n'
        '-----END PGP PUBLIC KEY BLOCK-----'
    )
    assert expected_key in script


def test_ci_freestyle_default_and_pipeline_validation_guards(monkeypatch):
    fs_bf = CIBuildFile('nightly-release', _sample_ci_build_data())
    fs_xml = _render_ci_job(monkeypatch, fs_bf)
    assert ElementTree.fromstring(fs_xml).tag == 'project'

    bf = CIBuildFile(
        'unsupported',
        _sample_ci_build_data(job_type='pipeline', shared_ccache=True),
    )
    with pytest.raises(JobValidationError, match='shared_ccache'):
        _render_ci_job(monkeypatch, bf)

    ros1_bf = CIBuildFile('noetic-ci', _sample_ci_build_data(job_type='pipeline'))
    with pytest.raises(JobValidationError, match='ROS 2'):
        _render_ci_job(monkeypatch, ros1_bf, rosdistro='noetic')

    bionic_bf = CIBuildFile(
        'bionic-ci',
        _sample_ci_build_data(
            job_type='pipeline',
            targets={'ubuntu': {'bionic': {'amd64': None}}},
        ),
    )
    with pytest.raises(JobValidationError, match='bionic'):
        _render_ci_job(monkeypatch, bionic_bf, os_code_name='bionic')


def test_ci_pipeline_job_template_supports_underlay_and_reverse_trigger(
        monkeypatch):
    bf = CIBuildFile(
        'nightly-cross-vendor-cyclonedds-fastrtps',
        _sample_ci_build_data(
            job_type='pipeline',
            pipeline_shared_library='ros-buildfarm',
            jenkins_job_schedule=None,
            jenkins_job_upstream_triggers=['nightly-release'],
            underlay_from_ci_jobs=['nightly-release'],
            single_stage=True,
        ),
    )
    underlay_jobs = ['Rci__nightly-release_ubuntu_resolute_amd64']
    underlay_paths = ['$UNDERLAY1_JOB_SPACE']
    trigger_jobs = ['Rci__nightly-release_ubuntu_resolute_amd64']
    xml_str = _render_ci_job(
        monkeypatch,
        bf,
        underlay_jobs=underlay_jobs,
        underlay_paths=underlay_paths,
        trigger_jobs=trigger_jobs,
    )
    root = ElementTree.fromstring(xml_str)
    assert root.tag == 'flow-definition'
    assert root.findtext(
        './properties/org.jenkinsci.plugins.workflow.job.properties.'
        'PipelineTriggersJobProperty/triggers/'
        'jenkins.triggers.ReverseBuildTrigger/upstreamProjects'
    ) == 'Rci__nightly-release_ubuntu_resolute_amd64'
    script = root.findtext('./definition/script')
    assert "@Library('ros-buildfarm') _" in script
    assert "rosdistroName: 'rolling'" in script
    assert 'singleStage: true' in script
    assert (
        "underlaySourceJobs: ['Rci__nightly-release_ubuntu_resolute_amd64']"
        in script
    )
    assert "underlaySourcePaths: ['$UNDERLAY1_JOB_SPACE']" in script
