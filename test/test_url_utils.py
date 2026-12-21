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
import socket
from urllib.error import HTTPError
from urllib.error import URLError

import pytest
from ros_buildfarm import url_utils


class FakeResponse:

    def __init__(self, contents):
        """Create a fake response that serves the given contents."""
        self._contents = contents
        self.closed = False

    def read(self, size=-1):
        if self.closed:
            raise ValueError('read from a closed response')
        if size is None or size < 0:
            contents, self._contents = self._contents, b''
            return contents
        contents, self._contents = self._contents[:size], self._contents[size:]
        return contents

    def close(self):
        self.closed = True


class PartiallyReadableResponse(FakeResponse):

    def __init__(self, contents):
        """Create a response that fails after the first read."""
        super(PartiallyReadableResponse, self).__init__(contents)
        self._partial_read = False

    def read(self, size=-1):
        if not self._partial_read:
            self._partial_read = True
            return super(PartiallyReadableResponse, self).read(size)
        raise ConnectionResetError('connection reset by peer')


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(url_utils.time, 'sleep', lambda seconds: None)


@pytest.mark.parametrize('status_code', sorted(url_utils.RETRYABLE_HTTP_STATUS_CODES))
def test_load_url_retries_transient_http_error(status_code, monkeypatch, no_sleep):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise HTTPError(url, status_code, 'server error', {}, None)
        return FakeResponse(b'payload')

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    assert url_utils.load_url('https://example.com') == 'payload'
    assert len(calls) == 2


def test_load_url_does_not_retry_client_error(monkeypatch, no_sleep):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        raise HTTPError(url, 404, 'not found', {}, None)

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    with pytest.raises(HTTPError) as excinfo:
        url_utils.load_url('https://example.com')

    assert len(calls) == 1
    assert 'https://example.com' in excinfo.value.msg


@pytest.mark.parametrize('reason', [
    socket.timeout('timed out'),
    ConnectionRefusedError('connection refused'),
])
def test_load_url_retries_connection_error(reason, monkeypatch, no_sleep):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise URLError(reason)
        return FakeResponse(b'payload')

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    assert url_utils.load_url('https://example.com') == 'payload'
    assert len(calls) == 2


def test_load_url_stops_after_retries_are_exhausted(monkeypatch, no_sleep):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        raise HTTPError(url, 503, 'unavailable', {}, None)

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    with pytest.raises(HTTPError):
        url_utils.load_url('https://example.com', retry=2)

    assert len(calls) == 3


def test_load_url_keeps_skip_decode_on_retry(monkeypatch, no_sleep):
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise HTTPError(url, 503, 'unavailable', {}, None)
        return FakeResponse(b'\xff\xfe')

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    assert url_utils.load_url(
        'https://example.com', retry=1, skip_decode=True) == b'\xff\xfe'


def test_download_file_retries_and_writes_file(monkeypatch, no_sleep, tmp_path):
    target = tmp_path / 'download.txt'
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise HTTPError(url, 503, 'unavailable', {}, None)
        return FakeResponse(b'payload')

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    assert url_utils.download_file('https://example.com', str(target)) == str(target)
    assert target.read_bytes() == b'payload'
    assert len(calls) == 2


def test_download_file_removes_partial_file_before_retry(
        monkeypatch, no_sleep, tmp_path):
    target = tmp_path / 'download.txt'
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            return PartiallyReadableResponse(b'partial')
        assert not os.path.exists(str(target))
        return FakeResponse(b'complete')

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    url_utils.download_file('https://example.com', str(target))
    assert target.read_bytes() == b'complete'
    assert len(calls) == 2


def test_download_file_does_not_retry_client_error(
        monkeypatch, no_sleep, tmp_path):
    target = tmp_path / 'download.txt'
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        raise HTTPError(url, 404, 'not found', {}, None)

    monkeypatch.setattr(url_utils, 'urlopen', fake_urlopen)

    with pytest.raises(HTTPError):
        url_utils.download_file('https://example.com', str(target))

    assert len(calls) == 1
    assert not target.exists()
