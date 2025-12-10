from datetime import datetime
from app import db

class IncomeRecord(db.Model):
    """收入记录表 - 管理所有收入类型"""
    __tablename__ = 'income_records'
    
    id = db.Column(db.Integer, primary_key=True, comment='记录编号')
    income_type = db.Column(db.String(20), nullable=False, comment='收入类型')  # 租金收入、服务费收入、其他收入
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenants.id'), nullable=True, comment='租客编号')
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=True, comment='出租区域编号')
    amount = db.Column(db.Numeric(10,2), nullable=False, comment='收入金额')
    income_date = db.Column(db.Date, nullable=False, comment='收入日期')
    payment_method = db.Column(db.String(50), comment='支付方式')  # 现金、支票、转账等
    description = db.Column(db.Text, comment='收入描述')
    invoice_number = db.Column(db.String(50), comment='发票号码')
    
    # 新增字段 - 用于数据迁移
    customer_name = db.Column(db.String(200), comment='客户名称')
    transaction_type = db.Column(db.String(50), comment='交易类型')
    status = db.Column(db.String(20), comment='支付状态')
    notes = db.Column(db.Text, comment='备注信息')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    # 关系
    tenant = db.relationship('Tenant', backref='income_records')
    room = db.relationship('Room', backref='income_records')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'income_type': self.income_type,
            'income_type_display': self.get_income_type_display(),
            'tenant_id': self.tenant_id,
            'tenant_name': self.tenant.name if self.tenant else '非租客收入',
            'room_id': self.room_id,
            'room_number': self.room.room_number if self.room else None,
            'amount': float(self.amount),
            'income_date': self.income_date.strftime('%Y-%m-%d') if self.income_date else None,
            'payment_method': self.payment_method,
            'description': self.description,
            'invoice_number': self.invoice_number,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_income_type_display(self):
        """获取收入类型的显示名称"""
        type_map = {
            'rent': '租金收入',
            'service': '服务费收入', 
            'other': '其他收入',
            '房租': '租金收入',
            '服务费': '服务费收入',
            '其他': '其他收入',
            '押金': '押金收入'
        }
        return type_map.get(self.income_type, self.income_type)
    
    def __repr__(self):
        return f'<IncomeRecord ${self.amount} - {self.income_type}>' 