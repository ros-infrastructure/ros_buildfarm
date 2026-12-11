@@echo off
@# Each build step runs as a subroutine with its own environment, starting in
@# the workspace like a Jenkins batch step, so its 'exit /b' only ends the step.
@# Labels and 'goto' are used instead of parenthesized blocks, since cmd.exe
@# expands %ERRORLEVEL% in a block when the block is parsed.
setlocal

echo Devel job: @devel_job_name
echo.
echo By default this script will not return an error code if any tests fail.
echo If you want the script to return a non-zero return code in that case
echo you can set the environment variable ABORT_ON_TEST_FAILURE=1.
echo.

set "WORKSPACE=%CD%"
echo Use workspace: %WORKSPACE%
echo.

set "other_items="
for /f "delims=" %%f in ('dir /b /a') do if /i not "%%f" == "%~nx0" set "other_items=1"
if not defined other_items goto check_done
echo This script should be executed either in an empty folder or in a folder only containing the script itself 1>&2
if /i "%~1" == "-y" goto check_continue
set "answer="
set /p "answer=Do you wish to continue anyway, this might overwrite existing files and folders? (y/N) "
if /i "%answer%" == "y" goto check_continue
if /i "%answer%" == "yes" goto check_continue
exit /b 1
:check_continue
echo.
:check_done

echo.
echo Clone source repositories
echo.

rem list of repositories to clone
@[for repo_spec, _ in scms]@
rem - @repo_spec.name (@repo_spec.type, @repo_spec.url, @repo_spec.version)
@[end for]@

if not exist ws\src mkdir ws\src || exit /b 1

@[for i, scm in enumerate(scms)]@
@{
repo_spec, path = scm
path = path.replace('/', '\\')
}@
if exist "@path" goto clone_skip_@(i)
@[  if repo_spec.type == 'git']@
echo + git clone --recurse-submodules -b @repo_spec.version @repo_spec.url @path
git clone --recurse-submodules -b @repo_spec.version @repo_spec.url @path || exit /b 1
echo + git -C @path --no-pager log -n 1
git -C @path --no-pager log -n 1 || exit /b 1
@[  else]@
echo Unsupported repository type '@repo_spec.type' (@repo_spec.url)
exit /b 1
@[  end if]@
goto clone_done_@(i)
:clone_skip_@(i)
echo Skip cloning '@repo_spec.name' as it already exists (@path)
:clone_done_@(i)
echo.

@[end for]@

echo.
echo Build workspace
echo.

@[for i, script in enumerate(scripts)]@
echo Build step @(i + 1)
call :build_step_@(i + 1)
if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%
echo.

@[end for]@

echo.
echo Test results
echo.

@(TEMPLATE(
    'devel/devel_script_test_results_windows.bat.em',
    build_tool=build_tool,
    workspace_path='ws',
))@
exit /b 0

@{
# run Python scripts with the interpreter which generated this script
python_command = '"%s"' % python_executable
}@
@[for i, script in enumerate(scripts)]@
:build_step_@(i + 1)
setlocal
cd /d "%WORKSPACE%"
@[  for line in script.splitlines()]@
@{
if line.startswith('python '):
    line = python_command + line[len('python'):]
line = line.replace(' python ', ' %s ' % python_command)
}@
@line
@[  end for]@
exit /b 0

@[end for]@
