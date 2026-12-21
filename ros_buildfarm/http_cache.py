# Copyright 2014, 2020 Open Source Robotics Foundation, Inc.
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

from gzip import GzipFile
import hashlib
from io import BytesIO
import logging
import os

from .url_utils import load_url

logger = logging.getLogger(__name__)


def fetch_and_cache_gzip(url, cache_dir):
    cache_filename = os.path.join(
        cache_dir, hashlib.md5(url.encode()).hexdigest())
    if not os.path.exists(cache_filename):
        _fetch_gzip_url(url, cache_filename)
    return cache_filename


def fetch_and_cache_plaintext(url, cache_dir):
    cache_filename = os.path.join(
        cache_dir, hashlib.md5(url.encode()).hexdigest())
    if not os.path.exists(cache_filename):
        _fetch_plain_url(url, cache_filename)
    return cache_filename


def _fetch_gzip_url(url, dst_filename):
    dst_dirname = os.path.dirname(dst_filename)
    if not os.path.exists(dst_dirname):
        os.makedirs(dst_dirname)
    logger.debug('Downloading gz url: %s' % url)
    gz_str = load_url(url, skip_decode=True)
    gz_stream = BytesIO(gz_str)
    g = GzipFile(fileobj=gz_stream, mode='rb')
    with open(dst_filename, 'wb') as f:
        f.write(g.read())


def _fetch_plain_url(url, dst_filename):
    dst_dirname = os.path.dirname(dst_filename)
    if not os.path.exists(dst_dirname):
        os.makedirs(dst_dirname)
    logger.debug('Downloading url: %s' % url)
    with open(dst_filename, 'wb') as f:
        f.write(load_url(url, skip_decode=True))
