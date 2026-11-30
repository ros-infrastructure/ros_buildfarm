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

from ros_buildfarm.templates import expand_template


def test_pixi_toml():
    content = expand_template('snippet/pixi.toml.em', {
        'platform': 'win-64',
        'dependencies': {
            'python': '3.14.*',
            'colcon-core': '>=0.21.1',
            'setuptools': '*',
        },
        'test_dependencies': {
            'pytest': '*',
            'flake8': '*',
        },
    })
    assert content == """\
[workspace]
name = "ros_buildfarm"
channels = ["conda-forge"]
platforms = ["win-64"]

[dependencies]
"colcon-core" = ">=0.21.1"
"python" = "3.14.*"
"setuptools" = "*"

[feature.test.dependencies]
"flake8" = "*"
"pytest" = "*"

[environments]
test = ["test"]
"""
