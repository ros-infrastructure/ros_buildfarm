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
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest
from ros_buildfarm.common import JobValidationError
from ros_buildfarm.config.ci_build_file import CIBuildFile
from ros_buildfarm.templates import expand_template

WINDOWS_TARGET = ('windows', 'ltsc2025', 'amd64')
UBUNTU_TARGET = ('ubuntu', 'resolute', 'amd64')


def _sample_data(target, **build_file_data):
    os_name, os_code_name, arch = target
    data = {
        'type': 'ci-build',
        'version': 1,
        'repos_files': ['http://example.com/ros2.repos'],
        'package_selection_args': '--packages-up-to rcutils',
        'single_stage': True,
        'targets': {os_name: {os_code_name: {arch: {}}}},
    }
    data.update(build_file_data)
    return {
        'config': SimpleNamespace(
            rosdistro_index_url='http://example.com/index.yaml'),
        'build_file': CIBuildFile('nightly', data),
        'index': SimpleNamespace(
            distributions={'rolling': {'distribution_type': 'ros2'}}),
    }


def _render_ci_job(target, **build_file_data):
    pytest.importorskip('rosdistro')
    from ros_buildfarm.ci_job import configure_ci_job

    _, job_config = configure_ci_job(
        None, 'rolling', 'nightly', *target,
        jenkins=False, views=False, **_sample_data(target, **build_file_data))
    return ElementTree.fromstring(job_config)


def test_windows_ci_job_runs_checked_batch_steps():
    builders = _render_ci_job(WINDOWS_TARGET).find('builders')
    assert builders.findall('hudson.tasks.Shell') == []
    lines = [
        line
        for command in builders.iter('command')
        for line in command.text.splitlines()]

    # the same containers as on Linux, without the 'build and install' stage
    images = [
        re.search(r'\.ci_(\w+)\.rolling ', line).group(1) for line in lines
        if line.startswith(('docker build ', 'docker run '))]
    assert images == [
        'task_generation', 'task_generation',
        'create_workspace', 'create_workspace',
        'build_and_test', 'build_and_test']
    assert all(
        '--isolation process' in line for line in lines
        if line.startswith(('docker build ', 'docker run ')))

    commands = [
        line for line in lines
        if line.startswith(('docker', 'git', 'mkdir', 'pushd', 'python'))]
    unchecked = [line for line in commands if ' || ' not in line]
    assert unchecked == []


def test_windows_ci_job_removes_leftover_containers():
    builders = _render_ci_job(WINDOWS_TARGET).find('builders')
    commands = [command.text for command in builders.iter('command')]
    remove = next(c for c in commands if 'Remove containers' in c)
    read = re.findall(r'^if exist "([^"]+)" \($', remove, re.MULTILINE)
    written = re.findall(r' --cidfile "([^"]+)" ', '\n'.join(commands))
    assert len(set(written)) == 3
    assert sorted(read) == sorted(written)


def test_windows_ci_job_builds_from_the_pixi_files_of_the_workspace():
    job = _render_ci_job(WINDOWS_TARGET)
    lines = [
        line
        for command in job.find('builders').iter('command')
        for line in command.text.splitlines()]
    create_workspace = next(
        line for line in lines
        if line.startswith('docker run ') and '.ci_create_workspace.' in line)
    assert ' -v "%WORKSPACE%\\docker_build_and_test:' \
        'C:\\docker_build_and_test" ' in create_workspace

    artifacts = job.findtext('.//artifacts').split(',')
    assert 'docker_build_and_test/pixi.toml' in artifacts
    assert 'docker_build_and_test/pixi.lock' in artifacts


def test_windows_ci_job_schedule():
    triggers = _render_ci_job(WINDOWS_TARGET).find('triggers')
    assert list(triggers) == []

    triggers = _render_ci_job(
        WINDOWS_TARGET, jenkins_job_schedule='0 4 * * *').find('triggers')
    assert triggers.findtext('hudson.triggers.TimerTrigger/spec') == '0 4 * * *'


def test_ci_job_node_label():
    job = _render_ci_job(WINDOWS_TARGET)
    assert job.findtext('assignedNode') == 'windows || rolling_ci'

    job = _render_ci_job(UBUNTU_TARGET)
    assert job.findtext('assignedNode') == 'buildagent || rolling_ci'


@pytest.mark.parametrize('build_file_data', [
    {'single_stage': False},
    {'underlay_from_ci_jobs': ['other']},
])
def test_windows_ci_job_rejects_unsupported_stages(build_file_data):
    with pytest.raises(JobValidationError):
        _render_ci_job(WINDOWS_TARGET, **build_file_data)
    assert _render_ci_job(UBUNTU_TARGET, **build_file_data) is not None


def test_ubuntu_ci_job_keeps_shell_steps():
    builders = _render_ci_job(UBUNTU_TARGET).find('builders')
    assert builders.findall('hudson.tasks.BatchFile') == []
    assert builders.findall('hudson.tasks.Shell')


def test_windows_ci_script_sets_the_job_parameters(monkeypatch, capsysbinary):
    pytest.importorskip('rosdistro')
    from ros_buildfarm.scripts.ci import generate_ci_script
    data = _sample_data(
        WINDOWS_TARGET, build_tool_test_args='--pytest-args -m "not xfail"')
    monkeypatch.setattr(
        generate_ci_script, 'get_config_index', lambda _: data['config'])
    monkeypatch.setattr(
        generate_ci_script, 'get_ci_build_files',
        lambda *_: {'nightly': data['build_file']})
    monkeypatch.setattr(
        generate_ci_script, 'configure_ci_job', functools.partial(
            generate_ci_script.configure_ci_job, index=data['index']))

    generate_ci_script.main([
        'file:///nonexistent/index.yaml', 'rolling', 'nightly',
        *WINDOWS_TARGET, '--build-tool-args', '--foo', '100%'])
    script = capsysbinary.readouterr().out

    assert b'\n' not in script.replace(b'\r\n', b'')
    lines = script.decode().split('\r\n')
    assert 'set "package_selection_args=--packages-up-to rcutils"' in lines
    assert 'set "build_tool_args=--foo 100%%"' in lines
    assert 'set "build_tool_test_args=--pytest-args -m "not xfail""' in lines

    # Jenkins provides the parameters, so the script has to set each of them
    # in the build steps which use it
    parameters = {
        p.findtext('name') for p in
        _render_ci_job(WINDOWS_TARGET).find('.//parameterDefinitions')}
    steps = re.split(r'^:build_step_\d+$', '\n'.join(lines), flags=re.MULTILINE)
    used = set()
    for step in steps[1:]:
        for name in parameters & set(re.findall(r'%(\w+)%', step)):
            assert step.index('set "%s=' % name) < step.index('%%%s%%' % name)
            used.add(name)
    assert used == parameters


def test_windows_ci_create_tasks_passes_arguments_on():
    content = expand_template('ci/ci_create_tasks_windows.Dockerfile.em', {
        'rosdistro_name': 'rolling',
        'os_name': 'windows',
        'os_code_name': 'ltsc2025',
        'arch': 'amd64',
        'workspace_mount_point': ['C:\\ws'],
        'repos_file_names': ['repositories-0.repos'],
        'repository_names': [],
        'package_names': [],
        'package_dependencies': False,
        'custom_rosdep_urls': ['http://example.com/conda.list'],
        'test_branch': '',
        'skip_rosdep_keys': [],
        'package_selection_args': ['--packages-up-to', 'rcutils'],
        'env_vars': {},
        'install_packages': ['colcon-ros-domain-id-coordinator'],
        'build_tool': 'colcon',
        'build_tool_args': None,
        'build_tool_test_args': ['--pytest-args', '-m', 'not xfail'],
        'ros_version': 2,
    })
    lines = content.splitlines()
    assert 'COPY repositories-0.repos C:\\repositories-0.repos' in lines

    cmds = [line for line in lines if line.startswith('CMD ')]
    assert len(cmds) == 1
    create_workspace, build_and_test = cmds[0].split(' && ')
    assert '\\create_workspace_task_generator.py ' in create_workspace
    assert ' --repos-file-urls file:///C:/repositories-0.repos ' in \
        create_workspace
    assert ' --custom-rosdep-urls http://example.com/conda.list ' in \
        create_workspace
    assert ' --install-packages colcon-ros-domain-id-coordinator ' in \
        create_workspace
    assert create_workspace.endswith(
        ' --package-selection-args --packages-up-to rcutils')
    assert '\\build_task_generator.py ' in build_and_test
    # an argument with spaces stays one argument
    assert build_and_test.endswith(
        ' --build-tool-test-args --pytest-args -m "not xfail""')


def test_windows_create_workspace_resolves_into_the_build_image(tmp_path):
    from ros_buildfarm.scripts.ci import create_workspace_task_generator
    repos_file = tmp_path / 'ros2.repos'
    repos_file.write_text('repositories: {}\n')
    create_workspace_task_generator.main([
        'rolling', *WINDOWS_TARGET,
        '--workspace-root', 'C:\\ws',
        '--dockerfile-dir', str(tmp_path),
        '--build-tool', 'colcon',
        '--ros-version', '2',
        '--install-packages', 'colcon-ros-domain-id-coordinator',
        '--repos-file-urls', repos_file.as_uri(),
        '--repository-names',
        '--custom-rosdep-urls', 'http://example.com/conda.list',
        '--test-branch', '',
        '--skip-rosdep-keys',
        '--package-selection-args', '--packages-up-to', 'rcutils'])
    lines = (tmp_path / 'Dockerfile').read_text().splitlines()

    assert 'COPY repositories-0.repos C:\\repositories-0.repos' in lines
    assert 'ADD http://example.com/conda.list ' \
        'C:/etc/ros/rosdep/sources.list.d/' in lines
    cmds = [line for line in lines if line.startswith('CMD ')]
    assert len(cmds) == 1
    update, create_workspace, create_pixi_files = cmds[0].split(' && ')
    assert update == 'CMD "pixi run rosdep update'
    assert '\\create_workspace.py rolling --workspace-root C:\\ws ' \
        '--repos-file-urls file:///C:/repositories-0.repos ' in create_workspace
    # the Pixi files go where the build image is built from
    assert '\\create_ci_pixi_files.py rolling windows ltsc2025 amd64 ' \
        '--workspace-root C:\\ws --pixi-dir C:\\docker_build_and_test ' \
        in create_pixi_files
    assert ' --install-packages colcon-ros-domain-id-coordinator ' in \
        create_pixi_files
    assert create_pixi_files.endswith(
        ' --package-selection-args --packages-up-to rcutils"')
