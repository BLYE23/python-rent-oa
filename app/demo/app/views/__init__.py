"""
视图模块初始化文件
集中导入所有视图蓝图
"""

# 导入各个业务视图蓝图
from app.views.tenant import bp as tenant_bp
from app.views.admin import bp as admin_bp
from app.views.auth import bp as auth_bp
from app.views.reports import bp as reports_bp

# 各种业务功能蓝图将由具体的视图文件提供
# 例如：from app.views.rooms import bp as rooms_bp

# 新增蓝图
from app.views.rooms import bp as rooms_bp
from app.views.payment import bp as payment_bp
from app.views.income import bp as income_bp
from app.views.expenses import bp as expenses_bp
from app.views.third_party import bp as third_party_bp
from app.views.maintenance import bp as maintenance_bp
from app.views.recurring_bills import bp as recurring_bills_bp 