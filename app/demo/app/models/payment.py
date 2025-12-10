from datetime import datetime

from app import db

class Payment(db.Model):
    """付款模型 - 存储租客付款记录"""
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenants.id'), nullable=False)
    amount = db.Column(db.Numeric(10,2), nullable=False)
    paid_at = db.Column(db.Date, nullable=False)
    method = db.Column(db.String(50))
    note = db.Column(db.Text)
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    tenant = db.relationship('Tenant', backref='payments')
    
    def to_dict(self):
        """转换为字典，用于API响应和报表生成"""
        return {
            'id': self.id,
            'tenant_id': self.tenant_id,
            'tenant_name': self.tenant.name,
            'amount': float(self.amount),
            'paid_at': self.paid_at.strftime('%m/%d/%Y') if self.paid_at else None,
            'method': self.method,
            'note': self.note,
            'created_at': self.created_at.strftime('%m/%d/%Y %H:%M:%S')
        }
    
    def __repr__(self):
        return f'<Payment ${self.amount} - Tenant #{self.tenant_id}>' 