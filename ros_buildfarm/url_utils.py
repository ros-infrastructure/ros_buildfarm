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

"""Utility functions for fetching URLs with retry logic."""

import os
import shutil
import socket
import time
try:
    from urllib.error import HTTPError
    from urllib.error import URLError
    from urllib.request import urlopen
except ImportError:
    from urllib2 import HTTPError
    from urllib2 import URLError
    from urllib2 import urlopen


# HTTP status codes which typically indicate a transient server-side failure.
RETRYABLE_HTTP_STATUS_CODES = frozenset([429, 500, 502, 503, 504])


def load_url(url, retry=2, retry_period=1, timeout=10, skip_decode=False):
    """
    Download the contents of a URL, retrying transient failures.

    The ``retry`` argument is the number of additional attempts. Transient
    failures are server-side HTTP errors (see
    ``RETRYABLE_HTTP_STATUS_CODES``), timeouts and connection errors.

    :param url: the URL to download
    :param retry: number of additional attempts after the first one
    :param retry_period: seconds to wait between attempts
    :param timeout: timeout for the request in seconds
    :param skip_decode: return the raw bytes instead of decoding them as UTF-8
    """
    try:
        fh = urlopen(url, timeout=timeout)
        try:
            contents = fh.read()
        finally:
            fh.close()
    except HTTPError as e:
        if e.code in RETRYABLE_HTTP_STATUS_CODES and retry:
            time.sleep(retry_period)
            return load_url(
                url, retry=retry - 1, retry_period=retry_period,
                timeout=timeout, skip_decode=skip_decode)
        e.msg += ' (%s)' % url
        raise
    except URLError as e:
        if isinstance(e.reason, (socket.timeout, ConnectionError)) and retry:
            time.sleep(retry_period)
            return load_url(
                url, retry=retry - 1, retry_period=retry_period,
                timeout=timeout, skip_decode=skip_decode)
        raise URLError(str(e) + ' (%s)' % url)
    except socket.timeout as e:
        if retry:
            time.sleep(retry_period)
            return load_url(
                url, retry=retry - 1, retry_period=retry_period,
                timeout=timeout, skip_decode=skip_decode)
        raise socket.timeout(str(e) + ' (%s)' % url)
    if skip_decode:
        return contents
    return contents.decode('utf-8')


def download_file(url, filename, retry=2, retry_period=1, timeout=10):
    """
    Download a URL into a local file, retrying transient failures.

    The ``retry`` argument is the number of additional attempts. A partially
    written file is removed before each retry so that a failed download never
    leaves a truncated file behind.

    :param url: the URL to download
    :param filename: path of the local file to write
    :param retry: number of additional attempts after the first one
    :param retry_period: seconds to wait between attempts
    :param timeout: timeout for the request in seconds
    :return: the path of the downloaded file
    """
    try:
        _download(url, filename, timeout)
    except HTTPError as e:
        _remove_partial_file(filename)
        if e.code in RETRYABLE_HTTP_STATUS_CODES and retry:
            time.sleep(retry_period)
            return download_file(
                url, filename, retry=retry - 1,
                retry_period=retry_period, timeout=timeout)
        e.msg += ' (%s)' % url
        raise
    except URLError as e:
        _remove_partial_file(filename)
        if isinstance(e.reason, (socket.timeout, ConnectionError)) and retry:
            time.sleep(retry_period)
            return download_file(
                url, filename, retry=retry - 1,
                retry_period=retry_period, timeout=timeout)
        raise URLError(str(e) + ' (%s)' % url)
    except socket.timeout as e:
        _remove_partial_file(filename)
        if retry:
            time.sleep(retry_period)
            return download_file(
                url, filename, retry=retry - 1,
                retry_period=retry_period, timeout=timeout)
        raise socket.timeout(str(e) + ' (%s)' % url)
    except ConnectionError as e:
        _remove_partial_file(filename)
        if retry:
            time.sleep(retry_period)
            return download_file(
                url, filename, retry=retry - 1,
                retry_period=retry_period, timeout=timeout)
        raise ConnectionError(str(e) + ' (%s)' % url)
    return filename


def _download(url, filename, timeout):
    response = urlopen(url, timeout=timeout)
    try:
        with open(filename, 'wb') as f:
            shutil.copyfileobj(response, f)
    finally:
        response.close()


def _remove_partial_file(filename):
    if os.path.exists(filename):
        os.remove(filename)
