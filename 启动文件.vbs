' 静默启动器 - 在后台启动租客管理系统
Option Explicit

Dim WshShell, fso, currentPath, pythonPath, launcherPath

' 获取当前脚本所在目录
Set fso = CreateObject("Scripting.FileSystemObject")
currentPath = fso.GetParentFolderName(WScript.ScriptFullName)

' 设置Python和启动器路径
pythonPath = currentPath & "\python\python.exe"
launcherPath = currentPath & "\app\launcher.py"

' 创建Shell对象
Set WshShell = CreateObject("WScript.Shell")

' 使用0表示隐藏窗口运行命令(0=隐藏窗口)
WshShell.Run """" & pythonPath & """ """ & launcherPath & """", 0, False

' 不显示任何提示信息
' (删除了WScript.Echo语句)

' 释放对象
Set WshShell = Nothing
Set fso = Nothing