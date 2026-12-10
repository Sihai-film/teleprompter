@echo off
chcp 65001 >nul
cd /d "%~dp0app"
title 提词器（关掉这个窗口就停止）
echo.
echo   正在启动提词器，几秒钟就好 ...
echo   提示：这个窗口里别用鼠标点，点了会卡住；万一卡住按一下回车键。
echo.
set PY=
if exist "%~dp0app\python\python.exe" set "PY=%~dp0app\python\python.exe"
if not defined PY for /f "delims=" %%i in ('where python 2^>nul ^| findstr /v /i "WindowsApps"') do if not defined PY set "PY=%%i"
if not defined PY (
  echo   安装包不完整：「app\python」文件夹不见了，请把整个压缩包重新解压一遍。
  echo.
  pause
  exit /b
)
"%PY%" -u server.py %*
echo.
echo   提词器已经停了。如果上面有报错，把这个窗口截图发到项目 Issues。
pause
