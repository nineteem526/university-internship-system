@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title 高校实习管理系统 - 一键启动

set "BASE_PORT=%~1"
if "%BASE_PORT%"=="" set "BASE_PORT=8000"

set "PORT="
for /f "usebackq delims=" %%P in (`python -c "import socket,sys; base=int(sys.argv[1]); exec('def free(p):\n c=socket.socket(); c.settimeout(0.2)\n busy=(c.connect_ex((\x27127.0.0.1\x27,p))==0)\n c.close()\n if busy: return False\n s=socket.socket()\n try:\n  if hasattr(socket,\x27SO_EXCLUSIVEADDRUSE\x27): s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)\n  s.bind((\x270.0.0.0\x27,p)); return True\n except OSError: return False\n finally: s.close()\nprint(next((p for p in range(base, base+100) if free(p)), base))')" "%BASE_PORT%"`) do set "PORT=%%P"

if "%PORT%"=="" set "PORT=%BASE_PORT%"

echo ========================================================
echo            高校实习管理系统（工程项目实习）
echo ========================================================
echo.
if not "%PORT%"=="%BASE_PORT%" (
    echo [提示] 端口 %BASE_PORT% 已被占用，已自动切换至空闲端口 %PORT%
    echo.
)
echo [PC 管理端访问]   http://127.0.0.1:%PORT%
echo [移动端 H5 报名]  http://127.0.0.1:%PORT%/m/tasks
echo   (同一局域网手机/平板可在登录后点击右上角二维码扫码访问)
echo.
echo [默认演示账号]（统一密码：123456）
echo   - 教务员：admin（张教务）
echo   - 教  师：T1001（王教授）/ T1002（李副教授）/ T1003（陈讲师）/ T1004（赵老师）
echo   - 学  生：20230101 ~ 20230110
echo ========================================================
echo.

cd /d "%~dp0backend"
if not exist "app\main.py" (
    echo [错误] 未找到 backend\app\main.py，请检查目录结构。
    pause
    exit /b 1
)

echo 正在启动服务（监听 0.0.0.0:%PORT%，按 Ctrl+C 停止）...
python -m uvicorn app.main:app --host 0.0.0.0 --port %PORT%

echo.
echo 服务已退出。
pause
