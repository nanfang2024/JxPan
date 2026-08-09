@echo off
chcp 65001 >nul
REM ============================================================
REM   JxPan Desktop Windows 打包脚本
REM   使用：双击或在项目根目录执行 build\build.bat
REM ============================================================

cd /d "%~dp0\.."

echo [1/4] 检查 Python 环境...
python --version || py --version
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+ 并加入 PATH
    pause
    exit /b 1
)

echo [2/4] 安装依赖...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

echo [3/4] 清理旧产物...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [4/4] 打包 exe...
python -m PyInstaller JxPan.spec --noconfirm
if errorlevel 1 (
    echo [错误] 打包失败
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   打包完成！
echo   可执行文件位于： dist\JxPanDesktop\JxPanDesktop.exe
echo ============================================================
pause
