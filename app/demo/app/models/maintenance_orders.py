from datetime import datetime
from app import db

class MaintenanceOrder(db.Model):
    """维修工单表 - 管理房屋维修需求"""
    __tablename__ = 'maintenance_orders'
    
    id = db.Column(db.Integer, primary_key=True, comment='工单编号')
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False, comment='出租区域编号')
    tenant_id = db.Column(db.Integer, db.ForeignKey('tenants.id'), nullable=True, comment='租客编号')
    issue_type = db.Column(db.String(50), nullable=False, comment='问题类型')
    priority = db.Column(db.String(10), default='medium', comment='紧急程度')  # low=低, medium=中, high=高, urgent=紧急
    description = db.Column(db.Text, nullable=False, comment='问题描述')
    status = db.Column(db.String(15), default='pending', comment='工单状态')  # pending=待处理, in_progress=进行中, completed=已完成, cancelled=已取消
    cost = db.Column(db.Numeric(10,2), comment='维修费用')
    contractor_name = db.Column(db.String(100), comment='承包商姓名')
    contractor_phone = db.Column(db.String(20), comment='承包商电话')
    
    # 时间字段
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    scheduled_date = db.Column(db.Date, comment='计划维修日期')
    completed_date = db.Column(db.Date, comment='完成日期')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    # 关系
    tenant = db.relationship('Tenant', backref='maintenance_orders')
    # room关系已经通过Room模型的backref='room'自动创建
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'room_id': self.room_id,
            'room_number': self.room.room_number if self.room else None,
            'tenant_id': self.tenant_id,
            'tenant_name': self.tenant.name if self.tenant else '公共区域',
            'issue_type': self.issue_type,
            'priority': self.priority,
            'priority_display': self.get_priority_display(),
            'description': self.description,
            'status': self.status,
            'status_display': self.get_status_display(),
            'cost': float(self.cost) if self.cost else 0,
            'contractor_name': self.contractor_name,
            'contractor_phone': self.contractor_phone,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'scheduled_date': self.scheduled_date.strftime('%Y-%m-%d') if self.scheduled_date else None,
            'completed_date': self.completed_date.strftime('%Y-%m-%d') if self.completed_date else None
        }
    
    def get_priority_display(self):
        """获取优先级的显示名称"""
        priority_map = {
            'low': '低',
            'medium': '中',
            'high': '高',
            'urgent': '紧急'
        }
        return priority_map.get(self.priority, self.priority)
    
    def get_status_display(self):
        """获取状态的显示名称"""
        status_map = {
            'pending': '待处理',
            'in_progress': '处理中',
            'completed': '已完成',
            'cancelled': '已取消'
        }
        return status_map.get(self.status, self.status)
    
    def __repr__(self):
        return f'<MaintenanceOrder #{self.id} - {self.issue_type}>' 