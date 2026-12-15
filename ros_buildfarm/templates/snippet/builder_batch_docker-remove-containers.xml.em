@# Aborting a build on Windows stops the docker client but not its container.
@# Remove the containers named in the .cid files of the previous build before
@# anything touches the folders they mount. A container which is gone already
@# is not an error, so only remove the ones 'docker ps' still lists.
@{
lines = ['echo # BEGIN SECTION: Remove containers of aborted builds']
for cid_file in cid_files:
    lines += [
        'if exist "' + cid_file + '" (',
        '  for /f "usebackq" %%i in ("' + cid_file + '") do'
        ' for /f %%c in (\'docker ps -a -q --no-trunc --filter "id=%%i"\') do'
        ' docker rm -f %%c || exit /b 1',
        '  del "' + cid_file + '" || exit /b 1',
        ')',
    ]
lines.append('echo # END SECTION')
}@
@(SNIPPET(
    'builder_batch',
    script='\n'.join(lines),
))@
