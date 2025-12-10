from datetime import datetime
from app import db

class ExpenseRecord(db.Model):
    """支出记录表 - 管理各种运营支出"""
    __tablename__ = 'expense_records'
    
    id = db.Column(db.Integer, primary_key=True, comment='记录编号')
    expense_type = db.Column(db.String(30), nullable=False, comment='支出类型')  # 公共费用、材料采购、日常运营
    amount = db.Column(db.Numeric(10,2), nullable=False, comment='支出金额')
    expense_date = db.Column(db.Date, nullable=False, comment='支出日期')
    payment_method = db.Column(db.String(50), comment='支付方式')  # 现金、银行转账、信用卡、支票、其他
    vendor_name = db.Column(db.String(100), comment='供应商名称')
    invoice_number = db.Column(db.String(50), comment='发票号码')
    description = db.Column(db.Text, comment='支出描述')
    receipt_path = db.Column(db.String(255), comment='收据文件路径')
    
    # 新增字段 - 用于数据迁移
    customer_name = db.Column(db.String(200), comment='客户名称')
    transaction_type = db.Column(db.String(50), comment='交易类型')
    status = db.Column(db.String(20), comment='支付状态')
    notes = db.Column(db.Text, comment='备注信息')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'expense_type': self.expense_type,
            'expense_type_display': self.get_expense_type_display(),
            'amount': float(self.amount),
            'expense_date': self.expense_date.strftime('%Y-%m-%d') if self.expense_date else None,
            'payment_method': self.payment_method,
            'vendor_name': self.vendor_name,
            'invoice_number': self.invoice_number,
            'description': self.description,
            'receipt_path': self.receipt_path,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_expense_type_display(self):
        """获取支出类型的显示名称"""
        type_map = {
            'public_utility': '公共费用',
            'material': '材料采购',
            'operation': '日常运营',
            '公共费用': '公共费用',
            '材料采购': '材料采购', 
            '运营费用': '日常运营',
            '日常运营': '日常运营',
            '维修费用': '维修费用',
            '其他': '其他'
        }
        return type_map.get(self.expense_type, self.expense_type)
    
    def __repr__(self):
        return f'<ExpenseRecord ${self.amount} - {self.expense_type}>' 