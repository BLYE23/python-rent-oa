from datetime import datetime
from app import db

class MonthlyExpense(db.Model):
    """每月固定支出记录表 - 简化的支出管理"""
    __tablename__ = 'monthly_expenses'
    
    id = db.Column(db.Integer, primary_key=True, comment='支出记录编号')
    expense_name = db.Column(db.String(100), nullable=False, comment='支出名称')  # 水费、网费、物业费等
    expense_type = db.Column(db.String(50), nullable=False, comment='支出类型')  # 水电费、网络费、物业费、其他
    amount = db.Column(db.Numeric(10,2), nullable=False, comment='支出金额')
    expense_date = db.Column(db.Date, nullable=False, comment='支出日期')
    payment_method = db.Column(db.String(50), comment='支付方式')  # 现金、转账、信用卡等
    vendor = db.Column(db.String(100), comment='供应商/服务商名称')
    description = db.Column(db.Text, comment='支出描述/备注')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'expense_name': self.expense_name,
            'expense_type': self.expense_type,
            'expense_type_display': self.get_expense_type_display(),
            'amount': float(self.amount),
            'expense_date': self.expense_date.strftime('%Y-%m-%d') if self.expense_date else None,
            'payment_method': self.payment_method,
            'vendor': self.vendor,
            'description': self.description,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_expense_type_display(self):
        """获取支出类型的显示名称"""
        type_map = {
            'utilities': '水电费',
            'internet': '网络费',
            'property': '物业费',
            'maintenance': '维护费',
            'insurance': '保险费',
            'other': '其他费用'
        }
        return type_map.get(self.expense_type, self.expense_type)
    
    def __repr__(self):
        return f'<MonthlyExpense {self.expense_name} - ${self.amount}>'

# 已弃用的模型已删除，如需数据迁移请使用备份文件 