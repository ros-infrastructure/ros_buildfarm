@{
import re
cmds = []
if ros_buildfarm_repository.version and re.match('[0-9a-f]{40}', ros_buildfarm_repository.version):
    # cannot create a shallow clone for hashes
    cmds += [
        'git clone %s ros_buildfarm || exit /b 1' % ros_buildfarm_repository.url,
        'git -C ros_buildfarm checkout %s || exit /b 1' % ros_buildfarm_repository.version,
    ]
else:
    # shallow clone when version is a branch or tag
    cmds.append('git clone --depth 1 %s%s ros_buildfarm || exit /b 1' % ('-b %s ' % ros_buildfarm_repository.version if ros_buildfarm_repository.version else '', ros_buildfarm_repository.url))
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
