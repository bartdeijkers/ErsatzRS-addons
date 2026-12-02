@echo off
setlocal DisableDelayedExpansion
node.exe "%~dp0libexec\viewer.mjs" "%~1"
exit /b %ERRORLEVEL%
