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

import functools
import re
import sys
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from ros_buildfarm.config.source_build_file import SourceBuildFile
from ros_buildfarm.templates import get_wrapper_scripts


def _sample_data(os_name, os_code_name, arch):
    pytest.importorskip('catkin_pkg')
    pytest.importorskip('rosdistro')
    from rosdistro.source_repository_specification import \
        SourceRepositorySpecification

    source_repository = SourceRepositorySpecification('ament_package', {
        'type': 'git',
        'url': 'https://github.com/ament/ament_package.git',
        'version': 'rolling',
    })
    return {
        'config': SimpleNamespace(
            rosdistro_index_url='http://example.com/index.yaml',
            git_ssh_credential_id=None),
        'build_file': SourceBuildFile(os_name, {
            'type': 'source-build',
            'version': 2,
            'build_tool': 'colcon',
            'targets': {os_name: {os_code_name: {arch: {}}}},
        }),
        'index': SimpleNamespace(
            distributions={'rolling': {'distribution_type': 'ros2'}}),
        'dist_file': SimpleNamespace(repositories={
            'ament_package': SimpleNamespace(
                source_repository=source_repository),
        }),
    }


def _render_devel_job(os_name, os_code_name, arch):
    data = _sample_data(os_name, os_code_name, arch)
    from ros_buildfarm.devel_job import configure_devel_job

    _, job_config = configure_devel_job(
        None, 'rolling', os_name, 'ament_package',
        os_name, os_code_name, arch,
        jenkins=False, views=False, **data)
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


def test_windows_devel_job_clones_ros_buildfarm_with_git_wrapper():
    builders = _render_devel_job('windows', 'ltsc2025', 'amd64').find('builders')
    commands = [command.text for command in builders.iter('command')]
    embed = next(c for c in commands if 'Embed wrapper scripts' in c)
    clone = next(c for c in commands if 'Clone ros_buildfarm' in c)
    assert commands.index(embed) < commands.index(clone)

    # undoing the cmd escaping of the echo lines gives back the wrapper script
    echoed = [
        re.sub(r'\^(.)', r'\1', line[len('echo('):]).replace('%%', '%')
        for line in embed.splitlines() if line.startswith('echo(')]
    assert ') > wrapper_scripts\\git.py || exit /b 1' in embed.splitlines()
    assert echoed == get_wrapper_scripts()['git.py'].splitlines()

    clone_lines = [line for line in clone.splitlines() if ' clone ' in line]
    assert clone_lines and all(
        line.startswith('python -u wrapper_scripts\\git.py clone ')
        for line in clone_lines)


def test_windows_devel_job_removes_leftover_containers_first():
    builders = _render_devel_job('windows', 'ltsc2025', 'amd64').find('builders')
    commands = [command.text for command in builders.iter('command')]
    remove = next(c for c in commands if 'Remove containers' in c)
    clone = next(c for c in commands if 'Clone ros_buildfarm' in c)
    assert commands.index(remove) < commands.index(clone)

    runs = [
        line for command in commands for line in command.splitlines()
        if line.startswith('docker run ')]
    written = [
        cid_file for line in runs
        for cid_file in re.findall(r' --cidfile "([^"]+)" ', line)]
    read = re.findall(r'^if exist "([^"]+)" \($', remove, re.MULTILINE)
    assert len(runs) == len(set(written)) == 3
    assert sorted(read) == sorted(written)
    assert remove.count(' is still running & exit /b 1)') == len(written)


def test_ubuntu_devel_job_keeps_shell_steps():
    builders = _render_devel_job('ubuntu', 'resolute', 'amd64').find('builders')
    assert builders.findall('hudson.tasks.BatchFile') == []
    assert builders.findall('hudson.tasks.Shell')


def test_windows_devel_script(monkeypatch, capsysbinary):
    data = _sample_data('windows', 'ltsc2025', 'amd64')
    from ros_buildfarm.scripts.devel import generate_devel_script
    monkeypatch.setattr(
        generate_devel_script, 'get_config_index', lambda _: data['config'])
    monkeypatch.setattr(
        generate_devel_script, 'get_source_build_files',
        lambda *_: {'windows': data['build_file']})
    monkeypatch.setattr(
        generate_devel_script, 'configure_devel_job', functools.partial(
            generate_devel_script.configure_devel_job,
            index=data['index'], dist_file=data['dist_file']))

    generate_devel_script.main([
        'file:///nonexistent/index.yaml', 'rolling', 'windows',
        'ament_package', 'windows', 'ltsc2025', 'amd64',
        '--build-tool-args', '--foo'])
    script = capsysbinary.readouterr().out

    assert b'\n' not in script.replace(b'\r\n', b'')
    lines = script.decode().split('\r\n')
    assert 'git clone --recurse-submodules -b rolling ' \
        'https://github.com/ament/ament_package.git ws\\src\\ament_package ' \
        '|| exit /b 1' in lines
    calls = [line for line in lines if line.startswith('call :build_step_')]
    labels = [line for line in lines if line.startswith(':build_step_')]
    assert calls and len(calls) == len(labels)
    assert 'set "build_tool_args=--foo"' in lines
    assert ') > wrapper_scripts\\git.py || exit /b 1' in lines
    assert 'echo # BEGIN SECTION: Remove containers of aborted builds' in lines
    assert not [line for line in lines if line.startswith('python ')]
    assert any(
        line.startswith('"%s" -u ' % sys.executable) for line in lines)


def test_windows_devel_job_publishes_pytest_results_as_junit():
    job = _render_devel_job('windows', 'ltsc2025', 'amd64')
    types = [
        (t.tag, t.findtext('pattern'))
        for t in job.find('publishers/xunit/types')]
    assert ('JUnitType', 'ws/test_results/*/pytest.xml') in types


def test_windows_devel_job_node_label():
    job = _render_devel_job('windows', 'ltsc2025', 'amd64')
    assert job.findtext('assignedNode') == 'windows || rolling_devel_windows'

    job = _render_devel_job('ubuntu', 'resolute', 'amd64')
    assert job.findtext('assignedNode') == 'buildagent || rolling_devel_ubuntu'
