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

import os
import subprocess

import pytest
from ros_buildfarm import workspace

COLCON_BUILD = (
    'colcon build --build-base build_isolated'
    ' --install-base install_isolated --test-result-base test_results'
    ' --event-handlers console_cohesion+ --cmake-args -DBUILD_TESTING=0')


@pytest.fixture
def workspace_root(tmp_path):
    (tmp_path / 'src').mkdir()
    return str(tmp_path)


@pytest.fixture
def recorded_calls(monkeypatch):
    calls = []

    def fake_call(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return 0

    monkeypatch.setattr(subprocess, 'call', fake_call)
    return calls


def test_call_build_tool_windows(monkeypatch, workspace_root, recorded_calls):
    monkeypatch.setattr(os, 'name', 'nt')
    caller_env = {'FOO': 'bar'}
    workspace.call_build_tool(
        'colcon', 'rolling', workspace_root,
        cmake_args=['-DBUILD_TESTING=0'], env=caller_env)

    cmd, kwargs = recorded_calls[0]
    assert cmd == COLCON_BUILD
    assert kwargs['env'] == {
        'FOO': 'bar', 'PYTHONIOENCODING': 'utf_8', 'PYTHONUNBUFFERED': '1'}
    # the environment of the caller is not modified
    assert caller_env == {'FOO': 'bar'}


def test_call_build_tool_windows_without_env(
    monkeypatch, workspace_root, recorded_calls
):
    monkeypatch.setattr(os, 'name', 'nt')
    monkeypatch.setenv('FOO', 'bar')
    monkeypatch.delenv('PYTHONIOENCODING', raising=False)
    workspace.call_build_tool('colcon', 'rolling', workspace_root)

    env = recorded_calls[0][1]['env']
    assert env['FOO'] == 'bar'
    assert env['PYTHONIOENCODING'] == 'utf_8'
    assert 'PYTHONIOENCODING' not in os.environ


@pytest.mark.parametrize('build_tool,parent_result_spaces', [
    ('catkin_make_isolated', None),
    ('colcon', ['/some/underlay']),
])
def test_call_build_tool_windows_rejects(
    monkeypatch, workspace_root, recorded_calls, build_tool,
    parent_result_spaces
):
    monkeypatch.setattr(os, 'name', 'nt')
    with pytest.raises(AssertionError):
        workspace.call_build_tool(
            build_tool, 'rolling', workspace_root,
            parent_result_spaces=parent_result_spaces)
    assert not recorded_calls


def test_call_build_tool_posix(
    monkeypatch, tmp_path, workspace_root, recorded_calls
):
    underlay = tmp_path / 'underlay'
    underlay.mkdir()
    (underlay / 'setup.sh').write_text('')
    (underlay / '.colcon_install_layout').write_text('')
    underlay = str(underlay)
    monkeypatch.setattr(os, 'name', 'posix')
    caller_env = {'FOO': 'bar'}
    workspace.call_build_tool(
        'colcon', 'rolling', workspace_root,
        cmake_args=['-DBUILD_TESTING=0'],
        parent_result_spaces=[underlay], env=caller_env)

    cmd, kwargs = recorded_calls[0]
    assert cmd == (
        'COLCON_CURRENT_PREFIX=%s . %s && '
        'PYTHONIOENCODING=utf_8 PYTHONUNBUFFERED=1 %s' % (
            underlay, os.path.join(underlay, 'setup.sh'), COLCON_BUILD))
    assert kwargs['env'] is caller_env
