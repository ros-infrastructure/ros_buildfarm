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

from ros_buildfarm.jenkins_credentials import get_credential_path
from ros_buildfarm.jenkins_credentials import get_credential_volume_mounts
from ros_buildfarm.jenkins_credentials import get_relative_credential_path


def test_relative_credential_path_uses_posix_separators():
    # The relative path is embedded in Docker volume mounts and Jenkins job
    # XML, which are always evaluated on Linux.
    assert get_relative_credential_path() == '.buildfarm/jenkins.ini'


def test_credential_volume_mounts_use_posix_separators():
    assert get_credential_volume_mounts() == (
        '~/.buildfarm',
        '/home/buildfarm/.buildfarm',
    )


def test_credential_path_is_native():
    assert get_credential_path() == os.path.join(
        os.path.expanduser('~'), '.buildfarm', 'jenkins.ini')
