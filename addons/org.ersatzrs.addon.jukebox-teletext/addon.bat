@echo off
setlocal DisableDelayedExpansion
node.exe "%~dp0libexec\pages.mjs" "%~1"
exit /b %ERRORLEVEL%
