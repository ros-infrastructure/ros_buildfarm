@[if build_tool == 'colcon']@
set "test_result_CMD=colcon test-result --test-result-base "%WORKSPACE%\@workspace_path\test_results" --all"
@[else]@
echo Unsupported build tool: @build_tool
exit /b 1
@[end if]@

set "test_result_RC=0"
where colcon >nul 2>nul
if %ERRORLEVEL% neq 0 goto test_result_not_found
colcon test-result --help >nul 2>nul
if %ERRORLEVEL% neq 0 goto test_result_no_extension
echo Invoking: %test_result_CMD%
%test_result_CMD%
set "test_result_RC=%ERRORLEVEL%"
goto test_result_done
:test_result_not_found
echo 'colcon' not found on the PATH. Please make sure the tool is installed and the environment is setup (if applicable) to output the test result summary.
goto test_result_done
:test_result_no_extension
echo 'colcon test-result' not available. Please make sure the necessary extension is installed to output the test result summary.
:test_result_done
if not defined ABORT_ON_TEST_FAILURE goto test_result_end
if "%ABORT_ON_TEST_FAILURE%" == "0" goto test_result_end
exit /b %test_result_RC%
:test_result_end
