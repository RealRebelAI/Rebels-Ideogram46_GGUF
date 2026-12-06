@echo off
setlocal
REM Run while ComfyUI is closed. Only patches ComfyUI-GGUF/loader.py.
set "PATCH=%~dp0patch_ideogram_gguf.py"
set "PYEXE=%~dp0..\..\..\python_embeded\python.exe"
if not exist "%PYEXE%" set "PYEXE=python"
echo Rebels-Ideogram46 - GGUF architecture compatibility fix
echo Target: sibling custom_nodes\ComfyUI-GGUF\loader.py
echo.
"%PYEXE%" "%PATCH%" %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo Patch failed with code %RC%.
pause
exit /b %RC%
