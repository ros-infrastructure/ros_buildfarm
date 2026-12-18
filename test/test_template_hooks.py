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
from types import SimpleNamespace

from ros_buildfarm.templates import get_hook_template_path


def test_get_hook_template_path_uses_forward_slashes():
    # the platform's separator, e.g. templates\snippet\scm.xml.em on Windows
    name = os.path.join('templates', 'snippet', 'scm.xml.em')
    path = get_hook_template_path({'file': SimpleNamespace(name=name)})
    assert path.endswith('/snippet/scm.xml.em')
