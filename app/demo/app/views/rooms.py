"""
出租区域管理视图
管理区域/单元的增删改查功能
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file, abort
from app import db
from app.models.rooms import Room
from app.models.tenant import Tenant
from app.utils.decorators import admin_required
from app.utils.file_upload import save_uploaded_file, serve_file, delete_file, get_file_info
from datetime import datetime
import os

# 创建蓝图
bp = Blueprint('rooms', __name__, url_prefix='/rooms')

@bp.route('/')
@admin_required
def list_rooms():
    """区域列表页"""
    # 获取查询参数
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 12, type=int)
    search = request.args.get('search', '').strip()
    status_filter = request.args.get('status', '')
    type_filter = request.args.get('type', '')
    
    # 构建查询
    query = Room.query
    
    # 搜索过滤
    if search:
        query = query.filter(Room.room_number.contains(search))
    
    # 状态过滤
    if status_filter:
        query = query.filter(Room.rental_status == status_filter)
    
    # 类型过滤
    if type_filter:
        query = query.filter(Room.room_type.contains(type_filter))
    
    # 分页
    pagination = query.order_by(Room.room_number).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 获取分页的区域数据
    rooms = pagination.items
    
    # 计算统计数据
    total_rooms = Room.query.count()
    occupied_rooms = Room.query.filter_by(rental_status='已出租').count()
    available_rooms = Room.query.filter_by(rental_status='待出租').count()
    
    # 计算月租金收入 - 只计算已出租区域的租金
    monthly_income = db.session.query(db.func.sum(Room.standard_rent)).filter(
        Room.rental_status == '已出租'
    ).scalar() or 0
    
    stats = {
        'total_rooms': total_rooms,
        'occupied_rooms': occupied_rooms,
        'available_rooms': available_rooms,
        'monthly_income': float(monthly_income)
    }
    
    return render_template('rooms/list.html', 
                         rooms=rooms,
                         pagination=pagination,
                         search=search,
                         status_filter=status_filter,
                         type_filter=type_filter,
                         stats=stats)

@bp.route('/add', methods=['GET', 'POST'])
@admin_required
def add_room():
    """添加新区域"""
    if request.method == 'POST':
        try:
            room = Room(
                room_number=request.form['room_number'],
                room_type=request.form.get('room_type'),
                area=request.form.get('area'),
                floor=request.form.get('floor'),
                standard_rent=float(request.form['standard_rent']) if request.form.get('standard_rent') else None,
                rental_status=request.form.get('rental_status', '待出租'),
                description=request.form.get('description')
            )
            
            # 处理文件上传
            uploaded_files = []
            if 'room_photos' in request.files:
                files = request.files.getlist('room_photos')
                for file in files:
                    if file and file.filename:
                        file_path = save_uploaded_file(file, 'uploads/rooms')
                        if file_path:
                            uploaded_files.append(file_path)
            
            # 保存文件路径到数据库
            if uploaded_files:
                room.photos = ','.join(uploaded_files)
            
            db.session.add(room)
            db.session.commit()
            
            flash(f'区域 {room.room_number} 添加成功！', 'success')
            return redirect(url_for('rooms.list_rooms'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'添加区域失败：{str(e)}', 'danger')
    
    return render_template('rooms/form.html', room=None, action='add')

@bp.route('/<int:room_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_room(room_id):
    """编辑区域信息"""
    room = Room.query.get_or_404(room_id)
    
    if request.method == 'POST':
        try:
            room.room_number = request.form['room_number']
            room.room_type = request.form.get('room_type')
            room.area = request.form.get('area')
            room.floor = request.form.get('floor')
            room.standard_rent = float(request.form['standard_rent']) if request.form.get('standard_rent') else None
            room.rental_status = request.form.get('rental_status', '待出租')
            room.description = request.form.get('description')
            room.updated_at = datetime.utcnow()
            
            # 处理文件上传
            if 'room_photos' in request.files:
                files = request.files.getlist('room_photos')
                uploaded_files = []
                
                # 保留现有文件
                if room.photos:
                    uploaded_files.extend(room.photos.split(','))
                
                # 添加新文件
                for file in files:
                    if file and file.filename:
                        file_path = save_uploaded_file(file, 'uploads/rooms')
                        if file_path:
                            uploaded_files.append(file_path)
                
                room.photos = ','.join(uploaded_files)
            
            db.session.commit()
            
            flash(f'区域 {room.room_number} 更新成功！', 'success')
            return redirect(url_for('rooms.list_rooms'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新区域失败：{str(e)}', 'danger')
    
    return render_template('rooms/form.html', room=room, action='edit')

@bp.route('/<int:room_id>/view')
@admin_required
def view_room(room_id):
    """查看区域详情"""
    room = Room.query.get_or_404(room_id)
    
    # 获取当前租客
    current_tenant = Tenant.query.filter_by(room_id=room_id, is_active=True).first()
    
    # 获取历史租客
    historical_tenants = Tenant.query.filter_by(room_id=room_id, is_active=False).order_by(Tenant.move_in_date.desc()).limit(5).all()
    
    # 获取维修记录
    from app.models.maintenance_orders import MaintenanceOrder
    maintenance_history = MaintenanceOrder.query.filter_by(room_id=room_id).order_by(MaintenanceOrder.created_at.desc()).limit(5).all()
    
    # 处理照片和视频信息
    photos_info = []
    if room.photos:
        photo_paths = room.photos.split(',')
        for path in photo_paths:
            if path.strip():
                file_info = get_file_info(path.strip())
                if file_info:
                    photos_info.append(file_info)
    
    return render_template('rooms/detail.html', 
                         room=room,
                         current_tenant=current_tenant,
                         historical_tenants=historical_tenants,
                         maintenance_history=maintenance_history,
                         photos_info=photos_info)

@bp.route('/<int:room_id>/delete', methods=['POST'])
@admin_required
def delete_room(room_id):
    """删除区域"""
    room = Room.query.get_or_404(room_id)
    
    # 检查是否有当前租客
    current_tenant = Tenant.query.filter_by(room_id=room_id, is_active=True).first()
    if current_tenant:
        flash(f'无法删除区域 {room.room_number}：该区域当前有租客居住', 'danger')
        return redirect(url_for('rooms.list_rooms'))
    
    try:
        # 删除相关文件
        if room.photos:
            photo_paths = room.photos.split(',')
            for path in photo_paths:
                if path.strip():
                    delete_file(path.strip())
        
        # 首先删除所有相关的maintenance_orders记录
        from app.models.maintenance_orders import MaintenanceOrder
        MaintenanceOrder.query.filter_by(room_id=room_id).delete()
        
        # 删除所有相关的租客记录 (历史租客)
        historical_tenants = Tenant.query.filter_by(room_id=room_id).all()
        for tenant in historical_tenants:
            # 删除租客相关的收入记录
            from app.models.income_records import IncomeRecord
            IncomeRecord.query.filter_by(tenant_id=tenant.id).delete()
            
            # 删除租客记录
            db.session.delete(tenant)
        
        # 最后删除区域
        room_number = room.room_number
        db.session.delete(room)
        db.session.commit()
        
        flash(f'区域 {room_number} 及其所有相关记录已删除', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'删除区域失败：{str(e)}', 'danger')
    
    return redirect(url_for('rooms.list_rooms'))

@bp.route('/api/available')
@admin_required
def api_available_rooms():
    """API: 获取可用区域列表"""
    rooms = Room.query.filter_by(rental_status='待出租').all()
    return jsonify([{
        'id': room.id,
        'room_number': room.room_number,
        'room_type': room.room_type,
        'standard_rent': float(room.standard_rent) if room.standard_rent else 0
    } for room in rooms])

@bp.route('/<int:room_id>/change-status', methods=['POST'])
@admin_required
def change_status(room_id):
    """更改区域状态"""
    room = Room.query.get_or_404(room_id)
    new_status = request.form.get('status')
    
    if new_status not in ['待出租', '已出租']:
        flash(f'无效的区域状态', 'danger')
        return redirect(url_for('rooms.view_room', room_id=room_id))
    
    try:
        room.rental_status = new_status
        room.updated_at = datetime.utcnow()
        db.session.commit()
        
        flash(f'区域 {room.room_number} 状态已更新为：{new_status}', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'更新状态失败：{str(e)}', 'danger')
    
    return redirect(url_for('rooms.view_room', room_id=room_id))

@bp.route('/download/<path:file_path>')
@admin_required
def download_file(file_path):
    """下载文件"""
    return serve_file(file_path)

@bp.route('/<int:room_id>/delete-photo', methods=['POST'])
@admin_required
def delete_photo(room_id):
    """删除区域照片或视频"""
    room = Room.query.get_or_404(room_id)
    file_path = request.form.get('file_path')
    
    if not file_path:
        flash('文件路径不能为空', 'danger')
        return redirect(url_for('rooms.view_room', room_id=room_id))
    
    try:
        # 删除文件
        if delete_file(file_path):
            # 从数据库中移除文件路径
            if room.photos:
                photo_paths = room.photos.split(',')
                photo_paths = [p.strip() for p in photo_paths if p.strip() != file_path]
                room.photos = ','.join(photo_paths)
                db.session.commit()
                flash('文件删除成功', 'success')
            else:
                flash('文件删除成功', 'success')
        else:
            flash('文件删除失败', 'danger')
            
    except Exception as e:
        flash(f'删除文件失败：{str(e)}', 'danger')
    
    return redirect(url_for('rooms.view_room', room_id=room_id)) 