@echo off
chcp 65001 >nul
title 工科多源学习资源与动态规划助手 - 一键启动
cd /d "%~dp0"

echo ========================================================
echo   工科多源学习资源与动态规划助手 (CS-Planner)
echo   广州商学院 现代信息产业学院 《Python程序设计》课程设计
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 首次运行，正在创建 Python 虚拟环境 .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [错误] 未检测到可用的 Python 3.10+ 环境，请先安装 Python 并加入 PATH。
        pause
        exit /b 1
    )
    echo [2/3] 正在安装项目依赖包（优先使用清华镜像源）...
    ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
    if errorlevel 1 (
        echo [提示] 镜像源安装异常，正在回退默认 PyPI 源重试...
        ".venv\Scripts\python.exe" -m pip install -r requirements.txt
        if errorlevel 1 (
            echo [错误] 依赖安装失败，请检查网络连接后重试。
            pause
            exit /b 1
        )
    )
) else (
    echo [1/2] 已检测到现有虚拟环境 .venv，跳过安装步骤。
)

echo [启动] 正在初始化本地 SQLite 数据库并启动 Web 界面...
echo [提示] 启动后浏览器会自动打开 http://localhost:8501 ；关闭本窗口或按 Ctrl+C 即可停止服务。
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats false
if errorlevel 1 (
    echo.
    echo [错误] 系统启动异常，请查看上方日志信息。
    pause
)
