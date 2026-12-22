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

import pytest
from ros_buildfarm.templates import expand_template


@pytest.mark.parametrize('testing,environment,script', [
    (False, 'default', 'build_and_install.py'),
    (True, 'test', 'build_and_test.py'),
])
def test_devel_task_windows(testing, environment, script):
    content = expand_template('devel/devel_task_windows.Dockerfile.em', {
        'os_code_name': 'ltsc2025',
        'rosdistro_name': 'rolling',
        'ros_version': 2,
        'build_tool': 'colcon',
        'build_tool_args': None,
        'build_tool_test_args': None,
        'build_environment_variables': [],
        'testing': testing,
    })
    lines = content.splitlines()

    # both Pixi files are copied and installed through the retry wrapper,
    # which never solves again
    assert 'COPY pixi.toml pixi.lock C:\\pixi_ws\\' in lines
    assert 'COPY pixi.bat C:\\wrapper_scripts\\' in lines
    installs = [line for line in lines if ' install ' in line]
    assert len(installs) == 1
    assert installs[0].startswith('RUN C:\\wrapper_scripts\\pixi.bat install ')
    assert installs[0].endswith(' -e ' + environment)
    assert 'pixi add' not in content
    wrapper = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        'ros_buildfarm', 'wrapper', 'pixi.bat')
    with open(wrapper, 'r') as h:
        calls = [line for line in h.read().splitlines() if 'pixi.exe ' in line]
    assert calls and all(' --frozen ' in line for line in calls)

    # the build script runs in the environment that was installed
    cmds = [line for line in lines if line.startswith('CMD ')]
    assert len(cmds) == 1
    assert ' -e %s python -u ' % environment in cmds[0]
    assert '\\scripts\\devel\\%s ' % script in cmds[0]
