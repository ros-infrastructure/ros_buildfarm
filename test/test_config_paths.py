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
from pathlib import Path

import pytest
from ros_buildfarm.config import load_yaml


def test_load_yaml_relative_to_cwd(tmp_path, monkeypatch):
    # The directory name contains a space on purpose.
    cwd = tmp_path / 'dir with space'
    (cwd / 'cfg' / 'sub').mkdir(parents=True)
    (cwd / 'cfg' / 'index.yaml').write_text(
        'a: 1\n'
        'included: !include sub/included.yaml\n'
        'link: !relative_url sub/included.yaml\n')
    (cwd / 'cfg' / 'sub' / 'included.yaml').write_text('b: 2\n')
    monkeypatch.chdir(str(cwd))

    data = load_yaml('cfg/index.yaml')

    assert data['a'] == 1
    assert data['included'] == {'b': 2}
    assert data['link'] == (Path.cwd() / 'cfg' / 'sub' / 'included.yaml').as_uri()


def test_load_yaml_native_local_paths(tmp_path, monkeypatch):
    (tmp_path / 'cfg').mkdir()
    (tmp_path / 'cfg' / 'index.yaml').write_text(
        'a: 1\ninc: !include other.yaml\n')
    (tmp_path / 'cfg' / 'other.yaml').write_text('b: 2\n')
    monkeypatch.chdir(str(tmp_path))
    expected = {'a': 1, 'inc': {'b': 2}}

    # absolute path in the platform's notation, e.g. C:\...\index.yaml on Windows
    assert load_yaml(str(tmp_path / 'cfg' / 'index.yaml')) == expected
    # relative path with the platform's separator
    assert load_yaml(os.path.join('cfg', 'index.yaml')) == expected


@pytest.mark.skipif(
    os.name == 'nt',
    reason='On Windows these are real drive paths outside tmp_path; '
           'test_load_yaml_native_local_paths covers Windows')
@pytest.mark.parametrize('rel', ['C:/index.yaml', 'C:\\cfg\\index.yaml'])
def test_load_yaml_drive_letter_like_path(tmp_path, monkeypatch, rel):
    # Local paths that start like a URL scheme ('C:') must not be read as URLs.
    target = tmp_path / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('a: 1\ninc: !include other.yaml\n')
    (target.parent / 'other.yaml').write_text('b: 2\n')
    monkeypatch.chdir(str(tmp_path))
    assert load_yaml(rel) == {'a': 1, 'inc': {'b': 2}}
