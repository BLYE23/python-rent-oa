import os
import time
import sys
import warnings
from datetime import datetime
import os.path

from flask import Flask, render_template
try:
    from flask_sqlalchemy import SQLAlchemy
    from flask_migrate import Migrate
    from flask_login import LoginManager
    from flask_wtf import CSRFProtect
    from sqlalchemy.exc import OperationalError
    
    # 创建扩展实例，但暂不初始化
    db = SQLAlchemy()
    migrate = Migrate()
    login_manager = LoginManager()
    csrf = CSRFProtect()
    
    DEPENDENCIES_LOADED = True
except ImportError as e:
    warnings.warn(f"无法导入关键依赖: {e}")
    print("请安装必要的依赖: pip install -r requirements.txt")
    DEPENDENCIES_LOADED = False
    
    # 创建空的占位符，避免导入错误
    class DummyDB:
        def init_app(self, app): pass
        def create_all(self): pass
        def session(self): pass
    
    db = DummyDB()
    migrate = None
    login_manager = None
    csrf = None

def create_app():
    """工厂函数：创建应用实例"""
    app = Flask(__name__, 
               template_folder='../templates',  # 模板目录保持在原位置
               static_folder='static')          # 修复：静态文件目录在当前demo目录下
    
    # 配置应用
    configure_app(app)
    
    # 检查模板文件
    app.config['BASE_TEMPLATE_EXISTS'] = os.path.exists(os.path.join(app.template_folder, 'base.html'))
    
    # 注册错误处理默认上下文（确保在任何错误情况下都能提供基本变量）
    @app.context_processor
    def inject_base_data():
        return {
            'current_year': datetime.now().year,
            'app_name': '租客管理系统',
            'base_exists': app.config.get('BASE_TEMPLATE_EXISTS', False)
        }
    
    if not DEPENDENCIES_LOADED:
        # 如果依赖未加载，返回一个只包含错误信息的应用
        @app.route('/')
        def index():
            return render_template('error.html', 
                                error_code="依赖错误", 
                                message="系统依赖未完全加载，请安装所有必要依赖")
        return app
    
    try:
        # 初始化扩展
        db.init_app(app)
        migrate.init_app(app, db)
        csrf.init_app(app)
        
        # 初始化登录管理器
        login_manager.init_app(app)
        login_manager.login_view = 'auth.login'
        login_manager.login_message = None
        login_manager.login_message_category = 'warning'
        
        # 注册蓝图
        from app.views import rooms, income, expenses, third_party, maintenance, recurring_bills, payment
        from app.views.tenant import bp as tenant_bp
        from app.views.admin import bp as admin_bp  
        from app.views.auth import bp as auth_bp
        from app.views.reports import bp as reports_bp
        from app.views.migration import bp as migration_bp

        app.register_blueprint(auth_bp)
        app.register_blueprint(tenant_bp)
        app.register_blueprint(rooms.bp)
        app.register_blueprint(payment.bp)
        app.register_blueprint(income.bp)
        app.register_blueprint(expenses.bp)
        app.register_blueprint(third_party.bp)
        app.register_blueprint(maintenance.bp)
        app.register_blueprint(recurring_bills.bp)
        app.register_blueprint(admin_bp)
        app.register_blueprint(reports_bp)
        app.register_blueprint(migration_bp)
        
        # 注册错误处理程序
        register_error_handlers(app)
        
        # 注册上下文处理器
        register_context_processors(app)
        
        # 创建数据库表
        with app.app_context():
            try:
                create_database_tables(app)
            except Exception as e:
                warnings.warn(f"创建数据库表时出错: {e}")
    except Exception as e:
        warnings.warn(f"应用初始化过程中出错: {e}")
        
        # 提供一个基本的错误处理路由
        @app.route('/')
        def index():
            return render_template('error.html', 
                                error_code="初始化错误", 
                                message=f"应用初始化失败: {str(e)}")
    
    return app

def configure_app(app):
    """配置应用实例"""
    # 安全配置
    if os.environ.get('FLASK_ENV') == 'production' and not os.environ.get('SECRET_KEY'):
        print("警告: 生产环境下未设置SECRET_KEY环境变量，系统将自动生成随机密钥", flush=True)
        app.config['SECRET_KEY'] = os.urandom(24).hex()
    else:
        app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', os.urandom(24).hex())

    # 数据库配置 - 使用正确的数据库路径
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL',
        'sqlite:///../../data/db/tenantdb.sqlite'  # 修复：使用正确的数据库路径
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

def create_database_tables(app):
    """创建数据库表并添加默认管理员用户"""
    if not DEPENDENCIES_LOADED:
        warnings.warn("依赖未加载，跳过数据库表创建")
        return
        
    try:
        from app.models.user import User
    except ImportError:
        warnings.warn("无法导入User模型，跳过数据库表创建")
        return
    
    for attempt in range(1, 11):
        try:
            db.create_all()
            
            # 创建默认管理员账户（如果不存在）
            admin = User.query.filter_by(username='admin').first()
            if not admin:
                # 使用环境变量来配置默认管理员账号
                default_username = os.environ.get('DEFAULT_ADMIN_USER', 'admin')
                default_password = os.environ.get('DEFAULT_ADMIN_PASSWORD')
                
                if not default_password and os.environ.get('FLASK_ENV') != 'production':
                    default_password = 'admin'  # 只在非生产环境使用默认密码
                    print("[警告] 使用默认管理员密码，请在生产环境中设置DEFAULT_ADMIN_PASSWORD环境变量", flush=True)
                
                if default_password:  # 只有设置了密码才创建默认管理员
                    admin = User(username=default_username, is_admin=True)
                    admin.set_password(default_password)
                    db.session.add(admin)
                    db.session.commit()
                    print(f"[startup] 默认管理员用户 '{default_username}' 已创建", flush=True)
                else:
                    print("[startup] 未设置DEFAULT_ADMIN_PASSWORD环境变量，跳过默认管理员创建", flush=True)
            

            
            print(f"[startup] 数据库表创建成功，尝试次数: {attempt}/10", flush=True)
            break
        except OperationalError:
            print(f"[startup] 数据库未就绪，重试 {attempt}/10...", flush=True)
            time.sleep(2)
        except Exception as e:
            print(f"[startup] 创建数据库表时出错: {e}", flush=True)
            if attempt == 10:
                raise
            time.sleep(2)
    else:
        raise RuntimeError("数据库表创建失败")

def register_error_handlers(app):
    """注册错误处理程序"""
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        if DEPENDENCIES_LOADED:
            db.session.rollback()  # 回滚任何失败的事务
        return render_template('500.html'), 500

def register_context_processors(app):
    """注册上下文处理器，使特定变量在所有模板中可用"""
    @app.context_processor
    def inject_common_data():
        return {
            'current_year': datetime.now().year,
            'app_name': '租客管理系统'
        } 