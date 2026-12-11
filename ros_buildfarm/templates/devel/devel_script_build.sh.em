# run all build steps
@{
import os
from pathlib import PurePath
import re
import shlex
section_id = 0
# quote the interpreter for bash, a Windows path also needs '/' separators
python_command = shlex.quote(PurePath(python_executable).as_posix()) \
    if python_executable else None
}@
@[for i, script in enumerate(scripts)]@
echo "Build step @(i + 1)"
@[  for j, line in enumerate(script.splitlines())]@
@[    if os.environ.get('TRAVIS') == 'true']@
@[      if line.startswith('echo "# BEGIN SECTION: ')]@
@{section_id += 1}@
echo "travis_fold:start:devel-build-section@(section_id)"
@[      end if]@
@[    end if]@
@{
# run Python scripts with the interpreter which generated this script
if python_command:
    if line.startswith('python3 '):
        line = python_command + line[len('python3'):]
    line = line.replace(' python3 ', ' %s ' % python_command)
}@
@line
@[    if os.environ.get('TRAVIS') == 'true']@
@[      if line == 'echo "# END SECTION"']@
echo "travis_fold:end:devel-build-section@(section_id)"
@[      end if]@
@[    end if]@
@[  end for]@
echo ""

@[end for]@
