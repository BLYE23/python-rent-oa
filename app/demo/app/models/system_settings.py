from app import db
from datetime import datetime

class SystemSettings(db.Model):
    """系统设置模型"""
    __tablename__ = 'system_settings'
    
    id = db.Column(db.Integer, primary_key=True)
    setting_key = db.Column(db.String(100), unique=True, nullable=False)
    setting_value = db.Column(db.Text)
    setting_type = db.Column(db.String(20), default='string')  # string, boolean, integer, float
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<SystemSettings {self.setting_key}:{self.setting_value}>'
    
    @staticmethod
    def get_setting(key, default=None):
        """获取设置值"""
        setting = SystemSettings.query.filter_by(setting_key=key).first()
        if setting:
            # 根据类型转换值
            if setting.setting_type == 'boolean':
                return setting.setting_value.lower() in ['true', '1', 'yes', 'on']
            elif setting.setting_type == 'integer':
                try:
                    return int(setting.setting_value)
                except (ValueError, TypeError):
                    return default
            elif setting.setting_type == 'float':
                try:
                    return float(setting.setting_value)
                except (ValueError, TypeError):
                    return default
            else:
                return setting.setting_value
        return default
    
    @staticmethod
    def set_setting(key, value, setting_type='string', description=None):
        """设置配置值"""
        setting = SystemSettings.query.filter_by(setting_key=key).first()
        if setting:
            setting.setting_value = str(value)
            setting.setting_type = setting_type
            if description:
                setting.description = description
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSettings(
                setting_key=key,
                setting_value=str(value),
                setting_type=setting_type,
                description=description
            )
            db.session.add(setting)
        
        db.session.commit()
        return setting
    
    @staticmethod
    def initialize_default_settings():
        """初始化默认系统设置"""
        default_settings = [
            ('system_name', '租客管理系统', 'string', '系统名称'),
            ('company_name', '房产管理公司', 'string', '公司名称'),
            ('admin_email', 'admin@example.com', 'string', '管理员邮箱'),
            ('contract_expiry_notice_days', '30', 'integer', '合同到期提醒天数'),
            ('enable_auto_backup', 'true', 'boolean', '启用自动备份'),
            ('backup_retention_days', '30', 'integer', '备份保留天数'),
            ('items_per_page', '20', 'integer', '每页显示项目数'),
            ('enable_email_notifications', 'false', 'boolean', '启用邮件通知'),
            ('currency_symbol', '¥', 'string', '货币符号'),
            ('date_format', 'YYYY-MM-DD', 'string', '日期格式'),
        ]
        
        for key, value, setting_type, description in default_settings:
            if not SystemSettings.query.filter_by(setting_key=key).first():
                SystemSettings.set_setting(key, value, setting_type, description) 