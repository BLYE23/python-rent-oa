from datetime import date, datetime, timedelta
from decimal import Decimal
import os
from werkzeug.utils import secure_filename

from dateutil.relativedelta import relativedelta
from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import func, extract
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models.tenant import Tenant
from app.models.payment import Payment
from app.models.rooms import Room
from app.models.income_records import IncomeRecord
from app.models.expense_records import ExpenseRecord
from app.models.third_party_bills import ThirdPartyBill
from app.models.recurring_bills import MonthlyExpense
from app.utils.validators import validate_tenant

# 创建蓝图
bp = Blueprint('tenant', __name__)

def allowed_file(filename):
    """检查文件类型是否允许"""
    ALLOWED_EXTENSIONS = {'pdf'}
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_contract_file(file, tenant_id):
    """保存合同文件"""
    if file and allowed_file(file.filename):
        filename = secure_filename(f"contract_{tenant_id}_{file.filename}")
        upload_folder = os.path.join(current_app.root_path, 'static', 'uploads', 'contracts')
        
        # 确保上传目录存在
        os.makedirs(upload_folder, exist_ok=True)
        
        file_path = os.path.join(upload_folder, filename)
        file.save(file_path)
        
        # 返回相对于static目录的路径
        return f'/static/uploads/contracts/{filename}'
    return None

# 仪表盘
@bp.route('/')
@login_required
def index():
    """显示主页 - 租客管理系统概览"""
    today = date.today()
    
    try:
        # 获取当前租客数量
        current_tenants = Tenant.query.filter_by(is_active=True).count()
        
        # 获取总区域数量
        from app.models.rooms import Room
        total_rooms = Room.query.count()
        
        # 计算出租率
        occupancy_rate = (current_tenants / total_rooms * 100) if total_rooms > 0 else 0
        
        # 获取本月收入
        from app.models.income_records import IncomeRecord
        from sqlalchemy import func, extract
        
        current_month_income = db.session.query(func.sum(IncomeRecord.amount))\
            .filter(extract('year', IncomeRecord.income_date) == today.year,
                    extract('month', IncomeRecord.income_date) == today.month)\
            .scalar() or Decimal('0.00')
        
        # 获取本月支出
        from app.models.expense_records import ExpenseRecord
        current_month_expense = db.session.query(func.sum(ExpenseRecord.amount))\
            .filter(extract('year', ExpenseRecord.expense_date) == today.year,
                    extract('month', ExpenseRecord.expense_date) == today.month)\
            .scalar() or Decimal('0.00')
        
        # 获取最近租客列表
        recent_tenants = Tenant.query.filter_by(is_active=True).order_by(Tenant.created_at.desc()).limit(5).all()
        
        # 获取即将到期的租客
        from datetime import timedelta
        expiry_threshold = today + timedelta(days=30)
        expiring_tenants = Tenant.query.filter(
            Tenant.is_active == True,
            Tenant.contract_end_date <= expiry_threshold,
            Tenant.contract_end_date >= today
        ).order_by(Tenant.contract_end_date).limit(5).all()
        
        # 获取逾期付款的租客
        overdue_tenants = []
        for tenant in Tenant.query.filter_by(is_active=True).all():
            if tenant.is_rent_overdue():
                overdue_tenants.append(tenant)
        
        # 准备统计数据
        stats = {
            'total_tenants': current_tenants,
            'current_month_rent_income': float(current_month_income),
            'overdue_tenants_count': len(overdue_tenants),
            'available_rooms': total_rooms - current_tenants
        }
        
        # 获取最近收入记录
        recent_income_records = IncomeRecord.query.order_by(IncomeRecord.income_date.desc()).limit(5).all()
        
        # 获取每月固定支出费用记录
        monthly_recurring_payments = MonthlyExpense.query.filter(
            extract('year', MonthlyExpense.expense_date) == today.year,
            extract('month', MonthlyExpense.expense_date) == today.month
        ).order_by(MonthlyExpense.expense_date.desc()).limit(5).all()
        
        # 准备月度收支报表数据
        monthly_income_stats = {
            'rent_income': db.session.query(func.sum(IncomeRecord.amount))\
                .filter(IncomeRecord.income_type == '房租',
                       extract('year', IncomeRecord.income_date) == today.year,
                       extract('month', IncomeRecord.income_date) == today.month)\
                .scalar() or Decimal('0.00'),
            'service_income': db.session.query(func.sum(IncomeRecord.amount))\
                .filter(IncomeRecord.income_type == '服务费',
                       extract('year', IncomeRecord.income_date) == today.year,
                       extract('month', IncomeRecord.income_date) == today.month)\
                .scalar() or Decimal('0.00'),
            'other_income': db.session.query(func.sum(IncomeRecord.amount))\
                .filter(IncomeRecord.income_type == '其他',
                       extract('year', IncomeRecord.income_date) == today.year,
                       extract('month', IncomeRecord.income_date) == today.month)\
                .scalar() or Decimal('0.00')
        }
        
        monthly_expense_stats = {
            'operational_expense': db.session.query(func.sum(ExpenseRecord.amount))\
                .filter(extract('year', ExpenseRecord.expense_date) == today.year,
                       extract('month', ExpenseRecord.expense_date) == today.month)\
                .scalar() or Decimal('0.00'),
            'third_party_expense': db.session.query(func.sum(ThirdPartyBill.amount))\
                .filter(ThirdPartyBill.payment_status == 'paid',
                       extract('year', ThirdPartyBill.payment_date) == today.year,
                       extract('month', ThirdPartyBill.payment_date) == today.month)\
                .scalar() or Decimal('0.00'),
            'recurring_expense': db.session.query(func.sum(MonthlyExpense.amount))\
                .filter(extract('year', MonthlyExpense.expense_date) == today.year,
                       extract('month', MonthlyExpense.expense_date) == today.month)\
                .scalar() or Decimal('0.00')
        }
        
        # 计算总收入和支出
        total_monthly_income = sum([
            monthly_income_stats['rent_income'],
            monthly_income_stats['service_income'], 
            monthly_income_stats['other_income']
        ])
        
        total_monthly_expense = sum([
            monthly_expense_stats['operational_expense'],
            monthly_expense_stats['third_party_expense'],
            monthly_expense_stats['recurring_expense']
        ])
        
        # 净收益
        net_profit = total_monthly_income - total_monthly_expense
        
        # 转换为浮点数以便模板使用
        monthly_summary = {
            'total_income': float(total_monthly_income),
            'total_expense': float(total_monthly_expense),
            'net_profit': float(net_profit),
            'rent_income': float(monthly_income_stats['rent_income']),
            'service_income': float(monthly_income_stats['service_income']),
            'other_income': float(monthly_income_stats['other_income']),
            'operational_expense': float(monthly_expense_stats['operational_expense']),
            'third_party_expense': float(monthly_expense_stats['third_party_expense']),
            'recurring_expense': float(monthly_expense_stats['recurring_expense'])
        }
        
        return render_template('dashboard.html', 
                              stats=stats, 
                              recent_income_records=recent_income_records,
                              monthly_recurring_payments=monthly_recurring_payments,
                              overdue_tenants=overdue_tenants,
                              monthly_summary=monthly_summary,
                              today=today)
                              
    except Exception as e:
        # 如果数据库字段不存在，返回基本页面
        print(f"数据库错误: {str(e)}")
        return render_template('dashboard.html',
                              stats={
                                  'total_tenants': 0,
                                  'current_month_rent_income': 0.0,
                                  'overdue_tenants_count': 0,
                                  'available_rooms': 0
                              },
                              recent_income_records=[],
                              monthly_recurring_payments=[],
                              overdue_tenants=[],
                              monthly_summary={
                                  'total_income': 0.0,
                                  'total_expense': 0.0,
                                  'net_profit': 0.0,
                                  'rent_income': 0.0,
                                  'service_income': 0.0,
                                  'other_income': 0.0,
                                  'operational_expense': 0.0,
                                  'third_party_expense': 0.0,
                                  'recurring_expense': 0.0
                              },
                              today=today)


@bp.route('/tenants')
@login_required
def list_tenants():
    """显示租客列表页面"""
    try:
        # 获取搜索参数
        search = request.args.get('search', '')
        status_filter = request.args.get('status', 'all')
        
        # 构建查询
        query = Tenant.query
        
        # 应用搜索过滤
        if search:
            query = query.filter(
                db.or_(
                    Tenant.first_name.contains(search),
                    Tenant.last_name.contains(search),
                    Tenant.phone.contains(search),
                    Tenant.email.contains(search)
                )
            )
        
        # 应用状态过滤
        if status_filter == 'active':
            query = query.filter_by(is_active=True)
        elif status_filter == 'inactive':
            query = query.filter_by(is_active=False)
        
        # 获取租客列表
        tenants = query.order_by(Tenant.created_at.desc()).all()
        
        # 计算统计数据
        total_tenants = len(tenants)
        active_tenants = len([t for t in tenants if t.is_active])
        inactive_tenants = total_tenants - active_tenants
        
        return render_template('tenants.html',
                              tenants=tenants,
                              search=search,
                              status_filter=status_filter,
                              total_tenants=total_tenants,
                              active_tenants=active_tenants,
                              inactive_tenants=inactive_tenants,
                              today=date.today())
                              
    except Exception as e:
        print(f"租客列表页面错误: {str(e)}")
        flash('获取租客列表时发生错误', 'danger')
        return render_template('tenants.html',
                              tenants=[],
                              search='',
                              status_filter='all',
                              total_tenants=0,
                              active_tenants=0,
                              inactive_tenants=0,
                              today=date.today())


@bp.route('/tenants/<int:tenant_id>')
@login_required
def tenant_detail(tenant_id):
    """显示租客详细信息页面"""
    try:
        tenant = Tenant.query.get_or_404(tenant_id)
        
        # 修复：使用IncomeRecord查询租金支付记录，而不是Payment
        recent_payments = db.session.query(IncomeRecord)\
            .filter(IncomeRecord.tenant_id == tenant_id,
                    IncomeRecord.income_type == '房租')\
            .order_by(IncomeRecord.income_date.desc())\
            .limit(10).all()
        
        # 计算租金状态
        today = date.today()
        rent_status = '正常'
        rent_status_class = 'success'
        
        if tenant.monthly_rent and tenant.rent_due_day:
            # 检查本月是否已付款 - 修复：使用IncomeRecord查询
            current_month_payment = IncomeRecord.query.filter(
                IncomeRecord.tenant_id == tenant_id,
                IncomeRecord.income_type == '房租',
                extract('year', IncomeRecord.income_date) == today.year,
                extract('month', IncomeRecord.income_date) == today.month
            ).first()
            
            if not current_month_payment and today.day > tenant.rent_due_day:
                days_late = today.day - tenant.rent_due_day
                rent_status = f'逾期 {days_late} 天'
                rent_status_class = 'danger'
        
        return render_template('tenant_detail.html', 
                              tenant=tenant, 
                              payments=recent_payments,
                              rent_status=rent_status,
                              rent_status_class=rent_status_class,
                              today=today)
                              
    except Exception as e:
        print(f"租客详情页面错误: {str(e)}")
        flash('获取租客信息时发生错误', 'danger')
        return redirect(url_for('tenant.list_tenants'))


@bp.route('/tenants/new', methods=['GET', 'POST'])
@login_required
def add_tenant():
    """添加新租客"""
    if request.method == 'POST':
        # 获取表单数据
        data = {
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'phone': request.form.get('phone'),
            'email': request.form.get('email'),
            'room_number': request.form.get('room_number'),
            'move_in_date': request.form.get('move_in_date'),
            'contract_end_date': request.form.get('contract_end_date'),
            'deposit_amount': request.form.get('deposit_amount'),
            'credit_score': request.form.get('credit_score'),
            'street_address': request.form.get('street_address'),
            'city': request.form.get('city'),
            'state': request.form.get('state'),
            'zip_code': request.form.get('zip_code'),
            'rent_amount': request.form.get('rent_amount'),
            'rent_due_day': request.form.get('rent_due_day'),
            'is_sublease': 'is_sublease' in request.form,
            'sublease_end_date': request.form.get('sublease_end_date')
        }
        
        # 验证数据
        errors = validate_tenant(data)
        
        if errors:
            for field, message in errors.items():
                flash(message, 'danger')
            # 获取可用区域列表（只显示待出租的区域）
            available_rooms = Room.query.filter_by(rental_status='待出租').all()
            return render_template('tenant_form.html', 
                                form_title='添加新租客',
                                available_rooms=available_rooms,
                                cancel_url=url_for('tenant.list_tenants'),
                                form_data=data)  # 传递表单数据以便重新填充
        
        # 查找区域ID
        room = None
        if data['room_number']:
            room = Room.query.filter_by(room_number=data['room_number']).first()
            if not room:
                flash(f'区域号 {data["room_number"]} 不存在', 'danger')
                available_rooms = Room.query.filter_by(rental_status='待出租').all()
                return render_template('tenant_form.html', 
                                    form_title='添加新租客',
                                    available_rooms=available_rooms,
                                    cancel_url=url_for('tenant.list_tenants'),
                                    form_data=data)
        
        # 创建新租客
        try:
            tenant = Tenant(
                first_name=data['first_name'],
                last_name=data['last_name'],
                phone=data['phone'],
                email=data['email'],
                room_id=room.id if room else None,
                move_in_date=datetime.strptime(data['move_in_date'], '%Y-%m-%d').date() if data['move_in_date'] else None,
                contract_end_date=datetime.strptime(data['contract_end_date'], '%Y-%m-%d').date() if data['contract_end_date'] else None,
                monthly_rent=Decimal(data['rent_amount']) if data['rent_amount'] else None,
                deposit_amount=Decimal(data['deposit_amount']) if data['deposit_amount'] else None,
                rent_due_day=int(data['rent_due_day']) if data['rent_due_day'] else 1
            )
            
            db.session.add(tenant)
            db.session.flush()  # 获取tenant.id
            
            # 处理合同文件上传
            if 'contract_file' in request.files:
                contract_file = request.files['contract_file']
                if contract_file and contract_file.filename:
                    file_path = save_contract_file(contract_file, tenant.id)
                    if file_path:
                        tenant.contract_file_path = file_path
            
            # 更新区域状态为已出租
            if room:
                room.rental_status = '已出租'
            
            db.session.commit()
            
            flash(f'租客 {tenant.name} 添加成功', 'success')
            return redirect(url_for('tenant.tenant_detail', tenant_id=tenant.id))
            
        except SQLAlchemyError as e:
            db.session.rollback()
            flash(f'数据库错误: {str(e)}', 'danger')
            available_rooms = Room.query.filter_by(rental_status='待出租').all()
            return render_template('tenant_form.html', 
                                form_title='添加新租客',
                                available_rooms=available_rooms,
                                cancel_url=url_for('tenant.list_tenants'),
                                form_data=data)
        except ValueError as e:
            flash(f'数据格式错误: {str(e)}', 'danger')
            available_rooms = Room.query.filter_by(rental_status='待出租').all()
            return render_template('tenant_form.html', 
                                form_title='添加新租客',
                                available_rooms=available_rooms,
                                cancel_url=url_for('tenant.list_tenants'),
                                form_data=data)
    
    # GET 请求显示表单
    available_rooms = Room.query.filter_by(rental_status='待出租').all()
    return render_template('tenant_form.html', 
                          form_title='添加新租客',
                          available_rooms=available_rooms,
                          cancel_url=url_for('tenant.list_tenants'))


@bp.route('/tenants/<int:tenant_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_tenant(tenant_id):
    """编辑租客信息"""
    tenant = Tenant.query.get_or_404(tenant_id)
    
    if request.method == 'POST':
        # 获取表单数据
        data = {
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'phone': request.form.get('phone'),
            'email': request.form.get('email'),
            'room_number': request.form.get('room_number'),
            'move_in_date': request.form.get('move_in_date'),
            'contract_end_date': request.form.get('contract_end_date'),
            'deposit_amount': request.form.get('deposit_amount'),
            'credit_score': request.form.get('credit_score'),
            'street_address': request.form.get('street_address'),
            'city': request.form.get('city'),
            'state': request.form.get('state'),
            'zip_code': request.form.get('zip_code'),
            'rent_amount': request.form.get('rent_amount'),
            'rent_due_day': request.form.get('rent_due_day'),
            'is_sublease': 'is_sublease' in request.form,
            'sublease_end_date': request.form.get('sublease_end_date'),
            # 合同相关字段
            'contract_number': request.form.get('contract_number'),
            'contract_signed_date': request.form.get('contract_signed_date'),
            'contract_terms': request.form.get('contract_terms'),
            'contract_notes': request.form.get('contract_notes')
        }
        
        # 验证数据
        errors = validate_tenant(data)
        
        if errors:
            for field, message in errors.items():
                flash(message, 'danger')
            # 获取可用区域列表（包括当前区域）
            available_rooms = Room.query.filter(
                db.or_(Room.rental_status == '待出租', Room.id == tenant.room_id)
            ).all()
            return render_template('tenant_form.html', 
                                form_title='编辑租客',
                                tenant=tenant,
                                available_rooms=available_rooms,
                                cancel_url=url_for('tenant.tenant_detail', tenant_id=tenant.id))
        
        # 查找区域ID
        room = None
        if data['room_number']:
            room = Room.query.filter_by(room_number=data['room_number']).first()
            if not room:
                flash(f'区域号 {data["room_number"]} 不存在', 'danger')
                available_rooms = Room.query.filter(
                    db.or_(Room.rental_status == '待出租', Room.id == tenant.room_id)
                ).all()
                return render_template('tenant_form.html', 
                                    form_title='编辑租客',
                                    tenant=tenant,
                                    available_rooms=available_rooms,
                                    cancel_url=url_for('tenant.tenant_detail', tenant_id=tenant.id))
        
        # 更新租客信息
        try:
            # 如果更换了区域，需要更新区域状态
            old_room = tenant.room
            new_room = room
            
            tenant.first_name = data['first_name']
            tenant.last_name = data['last_name']
            tenant.phone = data['phone']
            tenant.email = data['email']
            tenant.room_id = room.id if room else None
            tenant.move_in_date = datetime.strptime(data['move_in_date'], '%Y-%m-%d').date() if data['move_in_date'] else None
            tenant.contract_end_date = datetime.strptime(data['contract_end_date'], '%Y-%m-%d').date() if data['contract_end_date'] else None
            tenant.monthly_rent = Decimal(data['rent_amount']) if data['rent_amount'] else None
            tenant.deposit_amount = Decimal(data['deposit_amount']) if data['deposit_amount'] else None
            tenant.rent_due_day = int(data['rent_due_day']) if data['rent_due_day'] else 1
            
            # 处理合同文件上传
            if 'contract_file' in request.files:
                contract_file = request.files['contract_file']
                if contract_file and contract_file.filename:
                    file_path = save_contract_file(contract_file, tenant.id)
                    if file_path:
                        tenant.contract_file_path = file_path
            
            # 处理区域状态变更
            if old_room and old_room != new_room:
                # 检查旧区域是否还有其他活跃租客
                other_tenants = Tenant.query.filter_by(room_id=old_room.id, is_active=True).filter(Tenant.id != tenant.id).count()
                if other_tenants == 0:
                    old_room.rental_status = '待出租'
                    
            if new_room:
                new_room.rental_status = '已出租'
            
            db.session.commit()
            
            flash('租客信息更新成功', 'success')
            return redirect(url_for('tenant.tenant_detail', tenant_id=tenant.id))
            
        except SQLAlchemyError as e:
            db.session.rollback()
            flash(f'数据库错误: {str(e)}', 'danger')
    
    # GET 请求显示表单
    available_rooms = Room.query.filter(
        db.or_(Room.rental_status == '待出租', Room.id == tenant.room_id)
    ).all()
    return render_template('tenant_form.html', 
                          form_title='编辑租客',
                          tenant=tenant,
                          available_rooms=available_rooms,
                          cancel_url=url_for('tenant.tenant_detail', tenant_id=tenant.id))


@bp.route('/tenants/<int:tenant_id>/contract')
@login_required
def view_contract(tenant_id):
    """查看租客合同PDF"""
    try:
        tenant = Tenant.query.get_or_404(tenant_id)
        
        if not tenant.contract_file_path:
            flash('该租客尚未上传合同文件', 'warning')
            return redirect(url_for('tenant.tenant_detail', tenant_id=tenant.id))
        
        return render_template('tenant_contract.html', 
                              tenant=tenant,
                              today=date.today(),
                              cancel_url=url_for('tenant.tenant_detail', tenant_id=tenant.id))
                              
    except Exception as e:
        print(f"合同查看页面错误: {str(e)}")
        flash('获取合同信息时发生错误', 'danger')
        return redirect(url_for('tenant.tenant_detail', tenant_id=tenant_id))


@bp.route('/tenants/<int:tenant_id>/delete')
@login_required
def delete_tenant(tenant_id):
    """删除租客及其所有付款记录"""
    tenant = Tenant.query.get_or_404(tenant_id)
    
    try:
        # 首先删除所有相关的payment记录
        from app.models.payment import Payment
        Payment.query.filter_by(tenant_id=tenant_id).delete()
        
        # 删除所有相关的maintenance_orders记录中的tenant_id引用
        from app.models.maintenance_orders import MaintenanceOrder
        maintenance_orders = MaintenanceOrder.query.filter_by(tenant_id=tenant_id).all()
        for order in maintenance_orders:
            order.tenant_id = None  # 将tenant_id设置为None，保留维修记录但移除租客关联
        
        # 最后删除租客
        tenant_name = tenant.name
        db.session.delete(tenant)
        db.session.commit()
        flash(f'租客 {tenant_name} 及其所有付款记录已删除', 'success')
    except SQLAlchemyError as e:
        db.session.rollback()
        flash(f'删除失败: {str(e)}', 'danger')
    
    return redirect(url_for('tenant.list_tenants'))


@bp.route('/api/tenants')
@login_required
def api_tenants():
    """API: 获取所有租客信息"""
    tenants = Tenant.query.all()
    return jsonify([tenant.to_dict() for tenant in tenants]) 