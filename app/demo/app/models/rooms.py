from datetime import datetime
from app import db
import json

class Room(db.Model):
    """出租区域表 - 管理区域/单元信息"""
    __tablename__ = 'rooms'
    
    id = db.Column(db.Integer, primary_key=True, comment='区域编号')
    room_number = db.Column(db.String(20), nullable=False, unique=True, comment='区域号码')
    room_type = db.Column(db.String(50), comment='划分区域')
    area = db.Column(db.String(20), comment='面积')
    floor = db.Column(db.String(10), comment='楼层')
    standard_rent = db.Column(db.Numeric(10,2), comment='标准月租金')
    rental_status = db.Column(db.String(20), default='待出租', comment='出租状态')  # 待出租、已出租、维修中
    description = db.Column(db.Text, comment='区域描述')
    photos = db.Column(db.Text, comment='照片和视频文件路径，JSON格式存储')
    
    # 元数据
    created_at = db.Column(db.DateTime, default=datetime.utcnow, comment='创建时间')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment='更新时间')
    
    # 关系
    tenants = db.relationship('Tenant', backref='room', lazy=True)
    maintenance_orders = db.relationship('MaintenanceOrder', backref='room', lazy=True)
    
    @property
    def monthly_rent(self):
        """为模板兼容性提供monthly_rent属性"""
        return self.standard_rent
    
    @property 
    def status(self):
        """为模板兼容性提供status属性"""
        return self.rental_status
    
    def get_photos_list(self):
        """获取照片和视频列表"""
        if self.photos:
            try:
                return json.loads(self.photos)
            except (json.JSONDecodeError, TypeError):
                return []
        return []
    
    def add_photo(self, file_path, file_type='image'):
        """添加照片或视频"""
        photos_list = self.get_photos_list()
        photos_list.append({
            'path': file_path,
            'type': file_type,
            'uploaded_at': datetime.utcnow().isoformat()
        })
        self.photos = json.dumps(photos_list)
    
    def remove_photo(self, file_path):
        """删除照片或视频"""
        photos_list = self.get_photos_list()
        photos_list = [p for p in photos_list if p['path'] != file_path]
        self.photos = json.dumps(photos_list)
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'room_number': self.room_number,
            'room_type': self.room_type,
            'area': self.area,
            'floor': self.floor,
            'standard_rent': float(self.standard_rent) if self.standard_rent else 0,
            'monthly_rent': float(self.standard_rent) if self.standard_rent else 0,  # 兼容性
            'rental_status': self.rental_status,
            'status': self.rental_status,  # 兼容性
            'description': self.description,
            'photos': self.get_photos_list(),
            'is_occupied': self.rental_status == '已出租',
            'current_tenant': self.get_current_tenant(),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
    
    def get_current_tenant(self):
        """获取当前租客信息"""
        current_tenant = next((t for t in self.tenants if t.is_active), None)
        return current_tenant
    
    def __repr__(self):
        return f'<Room {self.room_number} - {self.rental_status}>' 