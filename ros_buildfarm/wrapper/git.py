# Copyright 2016 Open Source Robotics Foundation, Inc.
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
import subprocess
import sys
from time import sleep


def main(argv=None):
    if argv is None:
        argv = list(sys.argv)
        argv.pop(0)
    max_tries = 10
    known_error_strings = (
        'Connection timed out',
    )
    if os.name == 'nt':
        # as reported by git for Windows (2.54.0.windows.1)
        known_error_strings += (
            'Could not connect to server',
            'Could not resolve host',
            'The requested URL returned error: 429',
            'The requested URL returned error: 5',
        )

    command = next(iter(argv))
    if command == 'clone':
        rc, _, _ = call_git_repeatedly(
            argv, known_error_strings, max_tries)
        return rc
    else:
        assert "Command '%s' not implemented" % command


def call_git_repeatedly(argv, known_error_strings, max_tries):
    command = next(iter(argv))
    for i in range(1, max_tries + 1):
        if i > 1:
            sleep_time = 5 + 2 * i
            print("Reinvoke 'git %s' (%d/%d) after sleeping %s seconds" %
                  (command, i, max_tries, sleep_time))
            sleep(sleep_time)
        rc, known_error_conditions = call_git(argv, known_error_strings)
        if rc == 0 or not known_error_conditions:
            break
        print('')
        print('Invocation failed due to the following known error conditions: '
              ', '.join(known_error_conditions))
        print('')
        # retry in case of failure with known error condition
    return rc, known_error_conditions, i


def call_git(argv, known_error_strings):
    known_error_conditions = list()

    cmd = list(('git',)) + list(argv)
    print("Invoking '%s'" % ' '.join(cmd))
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    while True:
        line = proc.stdout.readline()
        if not line:
            break
        line = line.decode()
        sys.stdout.write(line)
        for known_error_string in known_error_strings:
            if known_error_string in line:
                if known_error_string not in known_error_conditions:
                    known_error_conditions.append(known_error_string)
    proc.wait()
    rc = proc.returncode
    return rc, known_error_conditions


if __name__ == '__main__':
    sys.exit(main())
