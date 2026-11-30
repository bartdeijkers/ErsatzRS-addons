@echo off
setlocal DisableDelayedExpansion
node.exe "%~dp0libexec\pages.mts" "%~1"
exit /b %ERRORLEVEL%
