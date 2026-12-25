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

import subprocess
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest
from ros_buildfarm.config.ci_build_file import CIBuildFile
from ros_buildfarm.templates import expand_template


def _base_ci_data():
    return {
        'type': 'ci-build',
        'version': 1,
        'targets': {'ubuntu': {'resolute': {'amd64': {}}}},
    }


def _base_template_data(previous_build_artifacts):
    return {
        'job_priority': 50,
        'job_weight': 4,
        'node_label': 'ci-agent',
        'disabled': False,
        'ros_buildfarm_repository': SimpleNamespace(
            url='https://example.invalid/rb.git', version='master'),
        'script_generating_key_files': [],
        'rosdistro_name': 'rolling',
        'os_name': 'ubuntu',
        'os_code_name': 'resolute',
        'arch': 'amd64',
        'repository_args': [],
        'build_tool': 'colcon',
        'ros_version': 2,
        'build_environment_variables': [],
        'timeout_minutes': 240,
        'repos_file_urls': [],
        'repository_names': [],
        'package_names': [],
        'package_dependencies': False,
        'custom_rosdep_urls': [],
        'skip_rosdep_keys': [],
        'install_packages': [],
        'package_selection_args': None,
        'build_tool_args': None,
        'build_tool_test_args': None,
        'test_branch': None,
        'single_stage': True,
        'underlay_source_jobs': [],
        'underlay_source_paths': [],
        'trigger_timer': None,
        'trigger_jobs': [],
        'job_name': 'Rci__nightly-performance_ubuntu_resolute_amd64',
        'archive_files': [],
        'previous_build_artifacts': previous_build_artifacts,
        'show_images': {},
        'show_plots': {},
        'project_authorization_xml': None,
        'xunit_publisher_types': {},
        'benchmark_patterns': [],
        'benchmark_schema': None,
        'shared_ccache': False,
        'upload_directory': None,
    }


def test_ci_build_file_previous_build_artifacts_default_and_validation():
    bf_default = CIBuildFile('default', _base_ci_data())
    assert bf_default.previous_build_artifacts == []

    data = _base_ci_data()
    data['previous_build_artifacts'] = ['ws/test_results/buildfarm_perf_tests/trend_history.csv']
    bf_set = CIBuildFile('set', data)
    assert bf_set.previous_build_artifacts == [
        'ws/test_results/buildfarm_perf_tests/trend_history.csv']

    bad_type = _base_ci_data()
    bad_type['previous_build_artifacts'] = 'not-a-list'
    with pytest.raises(AssertionError):
        CIBuildFile('bad_type', bad_type)

    bad_elem = _base_ci_data()
    bad_elem['previous_build_artifacts'] = [123]
    with pytest.raises(AssertionError):
        CIBuildFile('bad_elem', bad_elem)


def test_copy_artifacts_snippet_optional_default_and_true():
    xml_default = expand_template(
        'snippet/copy_artifacts.xml.em',
        {
            'project': 'my_job',
            'artifacts': ['*.tar.bz2'],
            'target_directory': '$WORKSPACE/underlay1',
        },
    )
    root_default = ET.fromstring(xml_default)
    assert root_default.find('optional') is None

    xml_optional = expand_template(
        'snippet/copy_artifacts.xml.em',
        {
            'project': 'my_job',
            'artifacts': ['ws/test_results/buildfarm_perf_tests/trend_history.csv'],
            'target_directory': '$WORKSPACE/previous_artifacts',
            'optional': True,
        },
    )
    root_optional = ET.fromstring(xml_optional)
    assert root_optional.findtext('optional') == 'true'
    assert root_optional.findtext('project') == 'my_job'


@pytest.mark.parametrize('artifacts', [
    [],
    ['ws/test_results/buildfarm_perf_tests/trend_history.csv'],
])
def test_ci_job_xml_previous_build_artifacts(artifacts):
    xml = expand_template('ci/ci_job.xml.em', _base_template_data(artifacts))
    root = ET.fromstring(xml)

    for cmd_elem in root.findall('.//hudson.tasks.Shell/command'):
        result = subprocess.run(
            ['sh', '-n'],
            input=cmd_elem.text or '',
            text=True,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr

    copy_elems = root.findall('.//hudson.plugins.copyartifact.CopyArtifact')
    if not artifacts:
        assert copy_elems == []
        assert 'PREVIOUS_ARTIFACTS_DIR' not in xml
    else:
        assert len(copy_elems) == 1
        assert copy_elems[0].findtext('project') == (
            'Rci__nightly-performance_ubuntu_resolute_amd64')
        assert copy_elems[0].findtext('optional') == 'true'
        assert 'rm -fr $WORKSPACE/previous_artifacts' in xml
        assert 'mkdir -p $WORKSPACE/previous_artifacts' in xml
        assert xml.count('PREVIOUS_ARTIFACTS_DIR=/tmp/previous_artifacts') == 1
        assert ' -v $WORKSPACE/previous_artifacts:/tmp/previous_artifacts:ro' in xml
