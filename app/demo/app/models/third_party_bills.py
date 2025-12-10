from datetime import datetime
from app import db

class ThirdPartyBill(db.Model):
    """第三方服务账单表 - 管理专业服务和政府费用"""
    __tablename__ = 'third_party_bills'
    
    id = db.Column(db.Integer, primary_key=True, comment='账单编号')
    bill_type = db.Column(db.String(20), nullable=False, comment='账单类型')  # 律师、承包商、建筑师/设计师、政府
    vendor_name = db.Column(db.String(100), nullable=False, comment='服务商名称')
    amount = db.Column(db.Numeric(10,2), nullable=False, comment='账单金额')
    bill_date = db.Column(db.Date, nullable=False, comment='账单日期')
    due_date = db.Column(db.Date, comment='到期日期')
    payment_status = db.Column(db.String(10), default='pending', comment='支付状态')  # pending=待支付, paid=已支付, overdue=逾期
    invoice_number = db.Column(db.String(50), comment='发票号码')
    service_description = db.Column(db.Text, comment='服务描述')
    payment_date = db.Column(db.Date, comment='实际支付日期')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'bill_type': self.bill_type,
            'bill_type_display': self.get_bill_type_display(),
            'vendor_name': self.vendor_name,
            'amount': float(self.amount),
            'bill_date': self.bill_date.strftime('%Y-%m-%d') if self.bill_date else None,
            'due_date': self.due_date.strftime('%Y-%m-%d') if self.due_date else None,
            'payment_status': self.payment_status,
            'status_display': self.get_status_display(),
            'invoice_number': self.invoice_number,
            'service_description': self.service_description,
            'payment_date': self.payment_date.strftime('%Y-%m-%d') if self.payment_date else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_bill_type_display(self):
        """获取账单类型的显示名称"""
        type_map = {
            'legal': '律师费用',
            'contractor': '承包商费用',
            'designer': '建筑师/设计师',
            'government': '政府费用'
        }
        return type_map.get(self.bill_type, self.bill_type)
    
    def get_status_display(self):
        """获取状态的显示名称"""
        status_map = {
            'pending': '待支付',
            'paid': '已支付',
            'overdue': '已逾期'
        }
        return status_map.get(self.payment_status, self.payment_status)
    
    def __repr__(self):
        return f'<ThirdPartyBill ${self.amount} - {self.vendor_name}>' 