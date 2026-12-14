@echo off
rem Retry 'pixi install' on known network errors, like git.py does for
rem 'git clone'. A batch file, since Python only comes with the Pixi
rem environment which this installs. It always passes --frozen, so it never
rem solves.
setlocal enabledelayedexpansion

if not "%~1" == "install" (
  echo Command '%~1' not implemented 1>&2
  exit /b 1
)

set "max_tries=10"
set "log_file=%TEMP%\pixi_wrapper.log"
set "done="
for /l %%i in (1,1,%max_tries%) do if not defined done (
  if %%i gtr 1 (
    set /a "sleep_time=5+2*%%i, ping_count=6+2*%%i"
    echo Reinvoke 'pixi install' ^(%%i/%max_tries%^) after sleeping !sleep_time! seconds
    ping -n !ping_count! 127.0.0.1 > nul
  )
  echo Invoking 'pixi %* --frozen --color never --no-progress'
  pixi.exe %* --frozen --color never --no-progress > "%log_file%" 2>&1
  set "rc=!errorlevel!"
  type "%log_file%"
  rem as reported by Pixi 0.78.0, which already retries each request 3 times
  if !rc! equ 0 (set "done=1") else (findstr /c:"Request failed after" /c:"429 Too Many Requests" /c:"HTTP status server error" "%log_file%" > nul || set "done=1")
)
del "%log_file%"
exit /b %rc%
