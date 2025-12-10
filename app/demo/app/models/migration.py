from datetime import datetime
from app import db

class DataMigration(db.Model):
    """数据迁移记录表 - 记录Excel文件导入历史"""
    __tablename__ = 'data_migrations'
    
    id = db.Column(db.Integer, primary_key=True, comment='迁移记录编号')
    filename = db.Column(db.String(255), nullable=False, comment='文件名')
    file_type = db.Column(db.String(20), nullable=False, comment='文件类型')  # customers, sales
    total_records = db.Column(db.Integer, default=0, comment='总记录数')
    success_records = db.Column(db.Integer, default=0, comment='成功记录数')
    failed_records = db.Column(db.Integer, default=0, comment='失败记录数')
    error_log = db.Column(db.Text, comment='错误日志')
    status = db.Column(db.String(20), default='pending', comment='迁移状态')  # pending, success, failed, partial
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'filename': self.filename,
            'file_type': self.file_type,
            'total_records': self.total_records,
            'success_records': self.success_records,
            'failed_records': self.failed_records,
            'error_log': self.error_log,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S')
        }