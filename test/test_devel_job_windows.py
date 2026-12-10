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

from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from ros_buildfarm.config.source_build_file import SourceBuildFile


def _render_devel_job(os_name, os_code_name, arch):
    pytest.importorskip('catkin_pkg')
    pytest.importorskip('rosdistro')
    from ros_buildfarm.devel_job import configure_devel_job
    from rosdistro.source_repository_specification import \
        SourceRepositorySpecification

    build_file = SourceBuildFile(os_name, {
        'type': 'source-build',
        'version': 2,
        'build_tool': 'colcon',
        'targets': {os_name: {os_code_name: {arch: {}}}},
    })
    source_repository = SourceRepositorySpecification('ament_package', {
        'type': 'git',
        'url': 'https://github.com/ament/ament_package.git',
        'version': 'rolling',
    })
    _, job_config = configure_devel_job(
        None, 'rolling', os_name, 'ament_package',
        os_name, os_code_name, arch,
        config=SimpleNamespace(
            rosdistro_index_url='http://example.com/index.yaml',
            git_ssh_credential_id=None),
        build_file=build_file,
        index=SimpleNamespace(
            distributions={'rolling': {'distribution_type': 'ros2'}}),
        dist_file=SimpleNamespace(repositories={
            'ament_package': SimpleNamespace(
                source_repository=source_repository),
        }),
        jenkins=False, views=False)
    return ElementTree.fromstring(job_config)


def test_windows_devel_job_runs_checked_batch_steps():
    builders = _render_devel_job('windows', 'ltsc2025', 'amd64').find('builders')
    assert builders.findall('hudson.tasks.Shell') == []
    lines = [
        line
        for command in builders.iter('command')
        for line in command.text.splitlines()]

    run_devel_job = [line for line in lines if 'run_devel_job.py' in line]
    assert len(run_devel_job) == 1
    assert ' rolling windows ament_package windows ltsc2025 amd64 ' in \
        run_devel_job[0]

    docker = [
        line for line in lines
        if line.startswith(('docker build', 'docker run'))]
    assert len(docker) == 6
    assert all('--isolation process' in line for line in docker)

    commands = [
        line for line in lines
        if line.startswith(('docker', 'git', 'mkdir', 'pushd', 'python'))]
    unchecked = [line for line in commands if ' || ' not in line]
    assert unchecked == []


def test_ubuntu_devel_job_keeps_shell_steps():
    builders = _render_devel_job('ubuntu', 'resolute', 'amd64').find('builders')
    assert builders.findall('hudson.tasks.BatchFile') == []
    assert builders.findall('hudson.tasks.Shell')


def test_windows_devel_job_publishes_pytest_results_as_junit():
    job = _render_devel_job('windows', 'ltsc2025', 'amd64')
    types = [
        (t.tag, t.findtext('pattern'))
        for t in job.find('publishers/xunit/types')]
    assert ('JUnitType', 'ws/test_results/*/pytest.xml') in types


def test_windows_devel_job_node_label():
    job = _render_devel_job('windows', 'ltsc2025', 'amd64')
    assert job.findtext('assignedNode') == \
        'buildagent_windows_ltsc2025 || rolling_devel_windows'

    job = _render_devel_job('ubuntu', 'resolute', 'amd64')
    assert job.findtext('assignedNode') == 'buildagent || rolling_devel_ubuntu'
