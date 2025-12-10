from datetime import datetime
from decimal import Decimal

from app import db

class Tenant(db.Model):
    """租客信息表 - 存储租客信息和租约细节"""
    __tablename__ = 'tenants'
    
    id = db.Column(db.Integer, primary_key=True, comment='租客编号')
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False, comment='出租区域编号')
    first_name = db.Column(db.String(50), nullable=False, comment='名')  # 分离姓名
    last_name = db.Column(db.String(50), nullable=False, comment='姓')   # 分离姓名
    phone = db.Column(db.String(20), comment='电话号码')
    email = db.Column(db.String(100), comment='电子邮箱')
    move_in_date = db.Column(db.Date, comment='入住日期')
    contract_end_date = db.Column(db.Date, comment='租约结束日期')
    monthly_rent = db.Column(db.Numeric(10,2), comment='月租金')  # 实际月租金
    deposit_amount = db.Column(db.Numeric(10,2), comment='押金金额')
    rent_due_day = db.Column(db.Integer, default=1, comment='租金到期日')  # 每月几号交租
    is_active = db.Column(db.Boolean, default=True, comment='租客状态')  # 是否为当前租客
    
    # 合同相关字段 - 只保留PDF文件路径
    contract_file_path = db.Column(db.String(255), comment='合同文件路径')
    
    # 新增字段 - 用于数据迁移
    address = db.Column(db.String(255), comment='地址')
    city = db.Column(db.String(100), comment='城市')
    state = db.Column(db.String(100), comment='州/省')
    country = db.Column(db.String(100), comment='国家')
    zip_code = db.Column(db.String(20), comment='邮编')
    company_name = db.Column(db.String(200), comment='公司名称')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    @property
    def name(self):
        """为兼容性提供组合姓名"""
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def overdue_amount(self):
        """计算逾期金额"""
        if self.monthly_rent and self.is_rent_overdue():
            # 逾期时显示整个月租金，而不是按天计算
            return float(self.monthly_rent)
        return 0.0
    
    @property
    def overdue_days(self):
        """获取逾期天数"""
        return self.get_overdue_days()
    
    def to_dict(self):
        """转换为字典，用于API响应和报表生成"""
        return {
            'id': self.id,
            'room_id': self.room_id,
            'room_number': self.room.room_number if self.room else None,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'name': self.name,
            'phone': self.phone,
            'email': self.email,
            'move_in_date': self.move_in_date.strftime('%Y-%m-%d') if self.move_in_date else None,
            'contract_end_date': self.contract_end_date.strftime('%Y-%m-%d') if self.contract_end_date else None,
            'monthly_rent': float(self.monthly_rent) if self.monthly_rent else 0,
            'deposit_amount': float(self.deposit_amount) if self.deposit_amount else 0,
            'rent_due_day': self.rent_due_day,
            'is_active': self.is_active,
            'status_display': '当前租客' if self.is_active else '已搬离',
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_overdue_days(self):
        """计算租金逾期天数"""
        from datetime import date
        from dateutil.relativedelta import relativedelta
        import calendar
        
        today = date.today()
        
        # 检查基本条件
        if not self.rent_due_day or not self.move_in_date or self.move_in_date > today:
            return 0
        
        # 计算租客入住后的第一个应缴费月份
        first_rent_month = self.move_in_date.replace(day=1)
        if self.move_in_date.day > self.rent_due_day:
            first_rent_month = first_rent_month + relativedelta(months=1)
        
        # 检查从第一个应缴费月份到现在的每个月份
        current_check_month = first_rent_month
        earliest_overdue = None
        
        while current_check_month <= today.replace(day=1):
            # 计算该月的实际应缴费日期（考虑月份天数）
            month_days = calendar.monthrange(current_check_month.year, current_check_month.month)[1]
            actual_due_day = min(self.rent_due_day, month_days)
            actual_due_date = current_check_month.replace(day=actual_due_day)
            
            # 只检查已经过期的月份
            if today > actual_due_date:
                # 检查该月是否已支付租金
                from app.models.income_records import IncomeRecord
                from sqlalchemy import extract
                
                monthly_payment = IncomeRecord.query.filter(
                    IncomeRecord.tenant_id == self.id,
                    IncomeRecord.income_type == '房租',
                    extract('year', IncomeRecord.income_date) == current_check_month.year,
                    extract('month', IncomeRecord.income_date) == current_check_month.month
                ).first()
                
                if not monthly_payment:
                    # 发现逾期月份
                    if earliest_overdue is None:
                        earliest_overdue = actual_due_date
            
            # 检查下一个月
            current_check_month = current_check_month + relativedelta(months=1)
        
        # 如果发现逾期，计算逾期天数
        if earliest_overdue:
            return (today - earliest_overdue).days
        
        return 0
    
    def is_rent_overdue(self):
        """判断租金是否逾期"""
        return self.get_overdue_days() > 0
    
    def get_last_payment(self):
        """获取最近一次租金支付记录"""
        from app.models.income_records import IncomeRecord
        return IncomeRecord.query.filter(
            IncomeRecord.tenant_id == self.id,
            IncomeRecord.income_type == '房租'
        ).order_by(IncomeRecord.income_date.desc()).first()
    
    @property
    def last_payment_date(self):
        """获取最近付款日期"""
        last_payment = self.get_last_payment()
        return last_payment.income_date if last_payment else None
    
    def __repr__(self):
        return f'<Tenant {self.name} - Room {self.room.room_number if self.room else "Unknown"}>' 