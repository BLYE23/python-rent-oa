"""
数据模型包 - 租客管理系统
导入所有数据模型类
"""

# 导入数据库对象
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()

# 导入各个数据模型
from .user import User
from .tenant import Tenant
from .rooms import Room
from .payment import Payment
from .income_records import IncomeRecord
from .expense_records import ExpenseRecord
from .third_party_bills import ThirdPartyBill
from .maintenance_orders import MaintenanceOrder
from .recurring_bills import MonthlyExpense
from .migration import DataMigration

# 导出所有模型类，供其他模块使用
__all__ = [
    # 数据库对象
    'db',
    
    # 核心模型
    'User',
    'Tenant',
    'Room',
    'Payment',
    
    # 业务模型
    'IncomeRecord',
    'ExpenseRecord',
    'ThirdPartyBill',
    'MaintenanceOrder',
    'MonthlyExpense',
    'DataMigration'
] 