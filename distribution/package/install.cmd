@echo off
rem Installs the Digital Mind for you alone. It needs no administrator, no Python and no internet.
"%~dp0python\python.exe" -I -X utf8 "%~dp0digital_mind.py" install %*
set result=%errorlevel%
echo %cmdcmdline% | find /i "%~nx0" >nul && if not defined DIGITAL_MIND_QUIET pause
exit /b %result%
