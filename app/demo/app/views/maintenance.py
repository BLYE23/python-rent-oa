"""
维修管理视图
管理房屋维修工单，包括创建、跟踪、完成等功能
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app import db
from app.models.maintenance_orders import MaintenanceOrder
from app.models.rooms import Room
from app.models.tenant import Tenant
from app.utils.decorators import admin_required
from datetime import datetime, date
from sqlalchemy import extract, func

# 创建蓝图
bp = Blueprint('maintenance', __name__, url_prefix='/maintenance')

@bp.route('/')
@admin_required
def list_orders():
    """维修工单列表页"""
    page = request.args.get('page', 1, type=int)
    per_page = 15
    status = request.args.get('status', '')
    priority = request.args.get('priority', '')
    room_id = request.args.get('room_id', '', type=str)
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    # 设置默认日期范围
    today = date.today()
    if not date_from:
        date_from = today.replace(day=1).strftime('%Y-%m-%d')
    default_date_to = today.strftime('%Y-%m-%d')
    
    # 构建查询
    query = MaintenanceOrder.query
    
    if status:
        # 状态映射：中文状态转换为英文状态
        status_mapping = {
            '待处理': 'pending',
            '进行中': 'in_progress',
            '已完成': 'completed',
            '已取消': 'cancelled'
        }
        # 如果是中文状态，转换为英文；如果已经是英文，直接使用
        db_status = status_mapping.get(status, status)
        query = query.filter_by(status=db_status)
        
    if priority:
        query = query.filter_by(priority=priority)
        
    if room_id:
        query = query.filter_by(room_id=room_id)
        
    # 日期筛选
    if date_from:
        try:
            from_date = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(MaintenanceOrder.created_at >= from_date)
        except ValueError:
            pass
            
    if date_to:
        try:
            to_date = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(MaintenanceOrder.created_at <= to_date)
        except ValueError:
            pass
    
    # 按创建时间降序排列
    query = query.order_by(MaintenanceOrder.created_at.desc())
    
    # 分页
    orders_pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    # 统计数据
    status_stats = {
        'pending': MaintenanceOrder.query.filter_by(status='pending').count(),
        'in_progress': MaintenanceOrder.query.filter_by(status='in_progress').count(),
        'completed': MaintenanceOrder.query.filter_by(status='completed').count(),
        'cancelled': MaintenanceOrder.query.filter_by(status='cancelled').count()
    }
    
    priority_stats = {
        'urgent': MaintenanceOrder.query.filter_by(priority='urgent').count(),
        'high': MaintenanceOrder.query.filter_by(priority='high').count(),
        'medium': MaintenanceOrder.query.filter_by(priority='medium').count(),
        'low': MaintenanceOrder.query.filter_by(priority='low').count()
    }
    
    # 获取区域列表用于筛选
    rooms = Room.query.all()
    
    return render_template('maintenance/list.html',
                         orders=orders_pagination.items,
                         pagination=orders_pagination,
                         status_stats=status_stats,
                         priority_stats=priority_stats,
                         rooms=rooms,
                         current_status=status,
                         current_priority=priority,
                         current_room_id=room_id,
                         date_from=date_from,
                         date_to=date_to,
                         default_date_to=default_date_to)

@bp.route('/create', methods=['GET', 'POST'])
@admin_required
def create_order():
    """生成维修工单"""
    if request.method == 'POST':
        try:
            order = MaintenanceOrder(
                room_id=int(request.form['room_id']),
                tenant_id=int(request.form['tenant_id']) if request.form.get('tenant_id') else None,
                issue_type=request.form['issue_type'],
                priority=request.form['priority'],
                description=request.form['description'],
                status=request.form.get('status', 'pending'),
                cost=float(request.form['cost']) if request.form.get('cost') else None,
                contractor_name=request.form.get('contractor_name'),
                contractor_phone=request.form.get('contractor_phone'),
                scheduled_date=datetime.strptime(request.form['scheduled_date'], '%Y-%m-%d').date() if request.form.get('scheduled_date') else None
            )
            
            db.session.add(order)
            db.session.commit()
            
            flash('维修工单创建成功！', 'success')
            return redirect(url_for('maintenance.list_orders'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'创建维修工单失败：{str(e)}', 'danger')
    
    # 获取区域和租客数据
    rooms = Room.query.all()
    tenants = Tenant.query.filter_by(is_active=True).all()
    
    return render_template('maintenance/form.html', 
                         order=None, 
                         action='create',
                         rooms=rooms,
                         tenants=tenants,
                         today=date.today().strftime('%Y-%m-%d'))

@bp.route('/<int:order_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_order(order_id):
    """编辑维修工单"""
    order = MaintenanceOrder.query.get_or_404(order_id)
    
    if request.method == 'POST':
        try:
            order.room_id = int(request.form['room_id'])
            order.tenant_id = int(request.form['tenant_id']) if request.form.get('tenant_id') else None
            order.issue_type = request.form['issue_type']
            order.priority = request.form['priority']
            order.description = request.form['description']
            order.status = request.form.get('status', 'pending')
            order.cost = float(request.form['cost']) if request.form.get('cost') else None
            order.contractor_name = request.form.get('contractor_name')
            order.contractor_phone = request.form.get('contractor_phone')
            order.scheduled_date = datetime.strptime(request.form['scheduled_date'], '%Y-%m-%d').date() if request.form.get('scheduled_date') else None
            order.completed_date = datetime.strptime(request.form['completed_date'], '%Y-%m-%d').date() if request.form.get('completed_date') else None
            order.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            flash('维修工单更新成功！', 'success')
            return redirect(url_for('maintenance.list_orders'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'更新维修工单失败：{str(e)}', 'danger')
    
    # 获取区域和租客数据
    rooms = Room.query.all()
    tenants = Tenant.query.filter_by(is_active=True).all()
    
    return render_template('maintenance/form.html', 
                         order=order, 
                         action='edit',
                         rooms=rooms,
                         tenants=tenants)

@bp.route('/<int:order_id>/view')
@admin_required
def view_order(order_id):
    """查看维修工单详情"""
    order = MaintenanceOrder.query.get_or_404(order_id)
    return render_template('maintenance/detail.html', order=order)

@bp.route('/<int:order_id>/delete', methods=['POST'])
@admin_required
def delete_order(order_id):
    """删除维修工单"""
    order = MaintenanceOrder.query.get_or_404(order_id)
    
    try:
        db.session.delete(order)
        db.session.commit()
        flash('维修工单删除成功！', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'删除维修工单失败：{str(e)}', 'danger')
    
    return redirect(url_for('maintenance.list_orders'))

@bp.route('/<int:order_id>/update-status', methods=['POST'])
@admin_required
def update_status(order_id):
    """更新工单状态"""
    order = MaintenanceOrder.query.get_or_404(order_id)
    new_status = request.form.get('new_status')
    
    # 状态映射
    status_mapping = {
        '待处理': 'pending',
        '进行中': 'in_progress',
        '已完成': 'completed',
        '已取消': 'cancelled'
    }
    
    # 如果传入的是中文状态，转换为英文
    if new_status in status_mapping:
        new_status = status_mapping[new_status]
    
    if new_status not in ['pending', 'in_progress', 'completed', 'cancelled']:
        flash('无效的工单状态', 'danger')
        return redirect(url_for('maintenance.list_orders'))
    
    try:
        order.status = new_status
        order.updated_at = datetime.utcnow()
        
        # 如果状态更改为已完成，设置完成日期
        if new_status == 'completed':
            order.completed_date = date.today()
        elif new_status != 'completed':
            order.completed_date = None
        
        db.session.commit()
        
        flash(f'工单 #{order.id} 状态已更新为：{order.get_status_display()}', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'状态更新失败：{str(e)}', 'danger')
    
    return redirect(url_for('maintenance.list_orders'))

@bp.route('/urgent')
@admin_required
def urgent_orders():
    """紧急维修工单列表"""
    urgent_orders = MaintenanceOrder.query.filter(
        MaintenanceOrder.priority.in_(['urgent', 'high']),
        MaintenanceOrder.status.in_(['pending', 'in_progress'])
    ).order_by(MaintenanceOrder.priority.desc(), MaintenanceOrder.created_at.asc()).all()
    
    return render_template('maintenance/urgent.html', orders=urgent_orders)

@bp.route('/calendar')
@admin_required
def calendar():
    """维修工单日历视图"""
    # 获取本月的计划维修工单
    today = date.today()
    month_start = today.replace(day=1)
    
    if today.month == 12:
        month_end = today.replace(year=today.year + 1, month=1, day=1)
    else:
        month_end = today.replace(month=today.month + 1, day=1)
    
    scheduled_orders = MaintenanceOrder.query.filter(
        MaintenanceOrder.scheduled_date >= month_start,
        MaintenanceOrder.scheduled_date < month_end,
        MaintenanceOrder.status.in_(['pending', 'in_progress'])
    ).order_by(MaintenanceOrder.scheduled_date.asc()).all()
    
    return render_template('maintenance/calendar.html', 
                         orders=scheduled_orders,
                         current_month=today.strftime('%Y-%m'))

@bp.route('/monthly-report')
@admin_required
def monthly_report():
    """月度维修报表"""
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的维修工单，预加载关联数据
    from sqlalchemy.orm import joinedload
    monthly_orders = MaintenanceOrder.query.options(
        joinedload(MaintenanceOrder.room).joinedload(Room.tenants),
        joinedload(MaintenanceOrder.tenant)
    ).filter(
        extract('year', MaintenanceOrder.created_at) == year,
        extract('month', MaintenanceOrder.created_at) == month
    ).order_by(MaintenanceOrder.created_at.desc()).all()
    
    # 按状态统计
    stats_by_status = {}
    for order in monthly_orders:
        status = order.status
        if status not in stats_by_status:
            stats_by_status[status] = {'count': 0}
        stats_by_status[status]['count'] += 1
    
    # 按优先级统计
    stats_by_priority = {}
    for order in monthly_orders:
        priority = order.priority
        if priority not in stats_by_priority:
            stats_by_priority[priority] = {'count': 0}
        stats_by_priority[priority]['count'] += 1
    
    # 按问题类型统计
    stats_by_issue = {}
    for order in monthly_orders:
        issue_type = order.issue_type
        if issue_type not in stats_by_issue:
            stats_by_issue[issue_type] = {'count': 0}
        stats_by_issue[issue_type]['count'] += 1
    
    return render_template('maintenance/monthly_report.html',
                         orders=monthly_orders,
                         stats_by_status=stats_by_status,
                         stats_by_priority=stats_by_priority,
                         stats_by_issue=stats_by_issue,
                         year=year,
                         month=month)

@bp.route('/monthly-report/export-excel')
@admin_required
def export_monthly_excel():
    """导出月度维修报表到Excel"""
    try:
        from flask import make_response
        import io
        import xlsxwriter
        from urllib.parse import quote
    except ImportError:
        flash('Excel导出功能需要安装xlsxwriter库。请联系管理员安装相关依赖。', 'warning')
        return redirect(url_for('maintenance.monthly_report'))
    
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    
    # 获取指定月份的维修工单数据
    monthly_orders = MaintenanceOrder.query.filter(
        extract('year', MaintenanceOrder.created_at) == year,
        extract('month', MaintenanceOrder.created_at) == month
    ).order_by(MaintenanceOrder.created_at.desc()).all()
    
    try:
        # 创建Excel文件
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        
        # 创建工作表
        worksheet = workbook.add_worksheet(f'Maintenance_Report_{year}_{month:02d}')
        
        # 定义格式
        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#D7E4BC',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        cell_format = workbook.add_format({
            'align': 'left',
            'valign': 'vcenter',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        money_format = workbook.add_format({
            'num_format': '$#,##0.00',
            'align': 'left',
            'border': 1,
            'font_name': 'Arial Unicode MS'
        })
        
        # 设置列宽
        worksheet.set_column('A:A', 12)  # 日期
        worksheet.set_column('B:B', 12)  # 工单号
        worksheet.set_column('C:C', 30)  # 问题描述
        worksheet.set_column('D:D', 12)  # 区域
        worksheet.set_column('E:E', 15)  # 租客
        worksheet.set_column('F:F', 10)  # 优先级
        worksheet.set_column('G:G', 10)  # 状态
        worksheet.set_column('H:H', 15)  # 维修费用
        
        # 写入标题
        headers = ['日期', '工单号', '问题描述', '区域', '租客', '优先级', '状态', '维修费用']
        for col, header in enumerate(headers):
            worksheet.write(0, col, header, header_format)
        
        # 写入数据
        for row, order in enumerate(monthly_orders, 1):
            worksheet.write(row, 0, order.created_at.strftime('%Y-%m-%d'), cell_format)
            worksheet.write(row, 1, order.order_number or str(order.id), cell_format)
            worksheet.write(row, 2, order.description or '-', cell_format)
            worksheet.write(row, 3, order.room.room_number if order.room else '-', cell_format)
            worksheet.write(row, 4, order.tenant.name if order.tenant else '-', cell_format)
            worksheet.write(row, 5, order.priority or '-', cell_format)
            worksheet.write(row, 6, order.get_status_display(), cell_format)
            
            if order.cost:
                worksheet.write(row, 7, float(order.cost), money_format)
            else:
                worksheet.write(row, 7, '-', cell_format)
        
        # 添加总计行
        if monthly_orders:
            total_row = len(monthly_orders) + 1
            worksheet.write(total_row, 0, '总计', header_format)
            for col in range(1, 7):
                worksheet.write(total_row, col, '', header_format)
            
            total_cost = sum(float(order.cost) for order in monthly_orders if order.cost)
            worksheet.write(total_row, 7, total_cost, money_format)
        
        workbook.close()
        output.seek(0)
        
        # 生成响应
        filename = f'Maintenance_Report_{year}_{month:02d}.xlsx'
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        flash(f'导出Excel文件时发生错误：{str(e)}', 'danger')
        return redirect(url_for('maintenance.monthly_report', year=year, month=month))

@bp.route('/api/room-tenant/<int:room_id>')
@admin_required
def api_get_tenant_by_room(room_id):
    """API: 根据区域ID获取租客信息"""
    room = Room.query.get_or_404(room_id)
    current_tenant = Tenant.query.filter_by(room_id=room_id, is_active=True).first()
    
    return jsonify({
        'room_number': room.room_number,
        'tenant_id': current_tenant.id if current_tenant else None,
        'tenant_name': current_tenant.name if current_tenant else None,
        'tenant_phone': current_tenant.phone if current_tenant else None
    }) 