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

import gzip
import hashlib
import os

import pytest
from ros_buildfarm import http_cache


def _cache_path(cache_dir, url):
    return os.path.join(
        cache_dir, hashlib.md5(url.encode()).hexdigest())


def test_fetch_and_cache_gzip(tmp_path, monkeypatch):
    payload = b'valid: true\n'
    url = 'https://example.com/Packages.gz'
    cache_dir = str(tmp_path / 'cache')
    monkeypatch.setattr(
        http_cache, '_load_url', lambda *args, **kwargs: gzip.compress(payload))

    path = http_cache.fetch_and_cache_gzip(url, cache_dir)

    assert path == _cache_path(cache_dir, url)
    with open(path, 'rb') as f:
        assert f.read() == payload


def test_fetch_and_cache_plaintext(tmp_path, monkeypatch):
    payload = b'<repomd/>'
    url = 'https://example.com/repomd.xml'
    cache_dir = str(tmp_path / 'cache')
    monkeypatch.setattr(
        http_cache, '_load_url', lambda *args, **kwargs: payload)

    path = http_cache.fetch_and_cache_plaintext(url, cache_dir)

    assert path == _cache_path(cache_dir, url)
    with open(path, 'rb') as f:
        assert f.read() == payload


def test_failed_download_does_not_poison_cache(tmp_path, monkeypatch):
    url = 'https://example.com/repomd.xml'
    cache_dir = str(tmp_path / 'cache')
    calls = []

    def failing_load_url(*args, **kwargs):
        calls.append(url)
        raise OSError('network is down')

    monkeypatch.setattr(http_cache, '_load_url', failing_load_url)

    with pytest.raises(OSError):
        http_cache.fetch_and_cache_plaintext(url, cache_dir)
    assert os.listdir(cache_dir) == []

    monkeypatch.setattr(
        http_cache, '_load_url', lambda *args, **kwargs: b'<repomd/>')
    path = http_cache.fetch_and_cache_plaintext(url, cache_dir)
    with open(path, 'rb') as f:
        assert f.read() == b'<repomd/>'
    assert len(calls) == 1


def test_corrupt_gzip_does_not_poison_cache(tmp_path, monkeypatch):
    url = 'https://example.com/Packages.gz'
    cache_dir = str(tmp_path / 'cache')
    monkeypatch.setattr(
        http_cache, '_load_url', lambda *args, **kwargs: b'not a gzip file')

    with pytest.raises(OSError):
        http_cache.fetch_and_cache_gzip(url, cache_dir)
    assert os.listdir(cache_dir) == []

    payload = b'valid: true\n'
    monkeypatch.setattr(
        http_cache, '_load_url', lambda *args, **kwargs: gzip.compress(payload))
    path = http_cache.fetch_and_cache_gzip(url, cache_dir)
    with open(path, 'rb') as f:
        assert f.read() == payload


def test_existing_cache_entry_is_reused(tmp_path, monkeypatch):
    url = 'https://example.com/repomd.xml'
    cache_dir = str(tmp_path / 'cache')
    os.makedirs(cache_dir)
    path = _cache_path(cache_dir, url)
    with open(path, 'wb') as f:
        f.write(b'cached')

    def unexpected_download(*args, **kwargs):
        raise AssertionError('the cached file must not be downloaded again')

    monkeypatch.setattr(http_cache, '_load_url', unexpected_download)

    assert http_cache.fetch_and_cache_plaintext(url, cache_dir) == path
    with open(path, 'rb') as f:
        assert f.read() == b'cached'
