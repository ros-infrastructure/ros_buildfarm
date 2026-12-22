@{
filename = 'git.py'
# cmd writes a file only line by line: escape the special characters with '^',
# including '"' so that cmd never starts a quoted string, and double '%'
echo_lines = []
for line in wrapper_scripts[filename].splitlines():
    line = line.replace('^', '^^').replace('%', '%%')
    for c in '&|<>()"':
        line = line.replace(c, '^' + c)
    echo_lines.append('echo(' + line)
}@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'echo # BEGIN SECTION: Embed wrapper scripts',
        'if exist wrapper_scripts rmdir /s /q wrapper_scripts || exit /b 1',
        'mkdir wrapper_scripts || exit /b 1',
        '(',
    ] + echo_lines + [
        ') > wrapper_scripts\\%s || exit /b 1' % filename,
        'echo # END SECTION',
    ]),
))@
@{
import re
cmds = []
if ros_buildfarm_repository.version and re.match('[0-9a-f]{40}', ros_buildfarm_repository.version):
    # cannot create a shallow clone for hashes
    cmds += [
        'python -u wrapper_scripts\\git.py clone %s ros_buildfarm || exit /b 1' % ros_buildfarm_repository.url,
        'git -C ros_buildfarm checkout %s || exit /b 1' % ros_buildfarm_repository.version,
    ]
else:
    # shallow clone when version is a branch or tag
    cmds.append('python -u wrapper_scripts\\git.py clone --depth 1 %s%s ros_buildfarm || exit /b 1' % ('-b %s ' % ros_buildfarm_repository.version if ros_buildfarm_repository.version else '', ros_buildfarm_repository.url))
}@
@(SNIPPET(
    'builder_batch',
    script='\n'.join([
        'echo # BEGIN SECTION: Clone ros_buildfarm',
        'if exist ros_buildfarm rmdir /s /q ros_buildfarm || exit /b 1',
    ] + cmds + [
        'git -C ros_buildfarm --no-pager log -n 1 || exit /b 1',
        'rmdir /s /q ros_buildfarm\\.git || exit /b 1',
        'if exist ros_buildfarm\\doc rmdir /s /q ros_buildfarm\\doc || exit /b 1',
        'echo # END SECTION',
    ]),
))@
