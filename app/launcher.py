import os
import sys
import webbrowser
from pathlib import Path
from threading import Timer

# 设置工作目录为应用根目录
app_dir = Path(__file__).parent.absolute()
root_dir = app_dir.parent

# 确保数据目录存在
data_dir = root_dir / "data"
db_dir = data_dir / "db"
db_dir.mkdir(parents=True, exist_ok=True)

# 设置SQLite数据库路径
db_file = db_dir / "tenantdb.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{db_file}"

# 添加程序目录到路径
demo_dir = app_dir / "demo"
sys.path.insert(0, str(demo_dir))

# 切换到demo目录
os.chdir(demo_dir)

def open_browser(port=5000):
    """在默认浏览器中打开应用"""
    try:
        url = f"http://localhost:{port}"
        print(f"正在尝试打开浏览器: {url}")
        webbrowser.open(url)
    except Exception as e:
        print(f"无法打开浏览器: {e}")

# 导入和启动应用
try:
    from app import create_app
    
    app = create_app()
    
    if __name__ == "__main__":
        port = 5000
        print(f"{'=' * 60}")
        print(f"  租客管理系统便携版启动中...")
        print(f"  访问地址: http://localhost:{port}")
        print(f"{'=' * 60}")
        
        # 延迟后在浏览器中打开应用
        Timer(1.5, open_browser, [port]).start()
        
        # 启动应用
        app.run(host='0.0.0.0', port=port, debug=False)
        
except ImportError as e:
    print(f"导入错误: {e}")
    print("请确保已安装所有依赖，运行 scripts/install_deps.bat")
    input("按任意键退出...")
    sys.exit(1) 