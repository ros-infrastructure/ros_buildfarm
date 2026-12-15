@# A Jenkins abort sends Ctrl+C, which stops the container, but a hard kill
@# of the step (agent loss, taskkill /F) leaves it running. Remove the
@# containers named in the .cid files of the previous build before anything
@# touches the folders they mount. 'docker rm -f' may fail because the
@# container's own --rm removal is already in progress, so only fail if the
@# container is still running afterwards.
@{
lines = ['echo # BEGIN SECTION: Remove containers of aborted builds']
for cid_file in cid_files:
    lines += [
        'if exist "' + cid_file + '" (',
        '  for /f "usebackq" %%i in ("' + cid_file + '") do'
        ' for /f %%c in (\'docker ps -a -q --no-trunc --filter "id=%%i"\') do'
        ' docker rm -f %%c',
        '  for /f "usebackq" %%i in ("' + cid_file + '") do'
        ' for /f %%c in (\'docker ps -q --no-trunc --filter "id=%%i"\') do'
        ' (echo Container %%c is still running & exit /b 1)',
        '  del "' + cid_file + '" || exit /b 1',
        ')',
    ]
lines.append('echo # END SECTION')
}@
@(SNIPPET(
    'builder_batch',
    script='\n'.join(lines),
))@
