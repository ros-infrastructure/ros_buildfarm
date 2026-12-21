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

import pytest
from ros_buildfarm.ci_job import _get_ci_job_config
from ros_buildfarm.config.ci_build_file import CIBuildFile
from ros_buildfarm.templates import expand_template


def _ci_build_file(**extra):
    data = {
        'type': 'ci-build',
        'version': 1,
        'repos_files': ['https://example.com/ws.repos'],
        'targets': {'ubuntu': {'noble': {'amd64': {}}}},
    }
    data.update(extra)
    return CIBuildFile('test', data)


@pytest.mark.parametrize('extra,expected', [
    ({}, False),
    ({'tests_require_gpu': True}, True),
    ({'tests_require_gpu': False}, False),
])
def test_ci_build_file_tests_require_gpu(extra, expected):
    assert _ci_build_file(**extra).tests_require_gpu is expected


@pytest.mark.parametrize('value', [{'default': False}, 'false'])
def test_ci_build_file_tests_require_gpu_rejects_non_bool(value):
    # Source build files spell this key as a dict; bool() of it is True.
    with pytest.raises(AssertionError):
        _ci_build_file(tests_require_gpu=value)


@pytest.mark.parametrize('tests_require_gpu', [True, False])
def test_ci_job_xml_gpu_flags(tests_require_gpu):
    build_file = _ci_build_file(tests_require_gpu=tests_require_gpu)
    index = SimpleNamespace(
        distributions={'rolling': {'distribution_type': 'ros2'}})
    job_xml = _get_ci_job_config(
        index, 'rolling', build_file, 'ubuntu', 'noble', 'amd64',
        build_file.repos_files, build_file.repository_names,
        build_file.package_names, build_file.package_dependencies,
        [], [], None, [])

    assert ('/dev/nvidia[0-9]' in job_xml) is tests_require_gpu
    # Only the build-and-test container gets the GPU.
    assert job_xml.count('--gpus all') == (1 if tests_require_gpu else 0)
    if tests_require_gpu:
        # The device check runs before anything is built.
        assert job_xml.index('/dev/nvidia[0-9]') < \
            job_xml.index('Run Dockerfile - build and install')


@pytest.mark.parametrize('testing', [True, False])
def test_devel_task_dockerfile_expands_without_gpu_data(testing):
    # Mirrors the data of scripts/ci/build_task_generator.py and
    # scripts/devel/create_devel_task_generator.py, which no longer
    # provide 'require_gpu_support'.
    data = {
        'os_name': 'ubuntu', 'os_code_name': 'noble', 'arch': 'amd64',
        'distribution_repository_urls': [],
        'distribution_repository_keys': [],
        'rosdistro_name': 'rolling', 'uid': 1000,
        'build_tool': 'colcon', 'build_tool_args': None,
        'build_tool_test_args': None, 'ros_version': 2,
        'build_environment_variables': [],
        'install_lists': ['install_list.txt'],
        'dependencies': [], 'dependency_versions': [],
        'testing': testing, 'run_abichecker': False,
        'workspace_root': '/tmp/ws', 'parent_result_space': [],
    }
    content = expand_template('devel/devel_task.Dockerfile.em', data)
    script = 'build_and_test.py' if testing else 'build_and_install.py'
    assert script in content
    assert '--require-gpu-support' not in content
