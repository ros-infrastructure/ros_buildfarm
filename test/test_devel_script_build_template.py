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

from ros_buildfarm.templates import expand_template


def test_build_template_rewrites_python3():
    # a space and the platform's separator, e.g. 'my python\python.exe' on Windows
    python_executable = os.path.join('my python', 'python.exe')
    out = expand_template('devel/devel_script_build.sh.em', {
        'scripts': ['python3 -u a.py\nPYTHONPATH=x python3 -u b.py'],
        'python_executable': python_executable}).splitlines()
    assert "'my python/python.exe' -u a.py" in out
    assert "PYTHONPATH=x 'my python/python.exe' -u b.py" in out
    # without a python_executable (e.g. prerelease) the lines stay unchanged
    assert 'python3 -u a.py' in expand_template(
        'devel/devel_script_build.sh.em',
        {'scripts': ['python3 -u a.py'], 'python_executable': None})
