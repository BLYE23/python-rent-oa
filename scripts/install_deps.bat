@echo off
echo 正在安装必要的依赖包...
cd %~dp0\..\python
.\python.exe -m pip install -r %~dp0\..\app\demo\requirements.txt
echo.
echo 依赖包安装完成！
echo.
pause 