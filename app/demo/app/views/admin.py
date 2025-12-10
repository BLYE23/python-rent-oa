import os
import json
from datetime import datetime
import io
import time

from flask import Blueprint, render_template, redirect, url_for, request, flash, send_file, make_response, jsonify
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash
from functools import wraps
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models.user import User
from app.models.tenant import Tenant
from app.models.payment import Payment
from app.models.rooms import Room
from app.models.income_records import IncomeRecord
from app.models.expense_records import ExpenseRecord
from app.models.third_party_bills import ThirdPartyBill
from app.models.maintenance_orders import MaintenanceOrder
from app.models.recurring_bills import MonthlyExpense
from app.models.system_settings import SystemSettings

# 创建蓝图
bp = Blueprint('admin', __name__)

# 管理员权限装饰器
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('tenant.index'))
        return f(*args, **kwargs)
    return decorated_function


def _backup_all_tables(data):
    """备份所有数据表的辅助函数"""
    # 1. 备份用户数据
    try:
        users = User.query.all()
        for user in users:
            user_data = {
                'id': user.id,
                'username': user.username,
                'is_admin': user.is_admin,
                'created_at': user.created_at.isoformat() if user.created_at else None
                # 注意：不备份密码哈希，安全考虑
            }
            data['users'].append(user_data)
    except Exception as e:
        print(f"备份用户数据时出错: {e}")

    # 2. 备份区域数据
    try:
        rooms = Room.query.all()
        for room in rooms:
            try:
                # 安全地构建区域数据字典
                room_data = {
                    'id': getattr(room, 'id', None),
                    'room_number': getattr(room, 'room_number', ''),
                    'room_type': getattr(room, 'room_type', ''),
                    'area': float(getattr(room, 'area', 0)) if getattr(room, 'area', None) else 0,
                    'floor': getattr(room, 'floor', ''),
                    'standard_rent': float(getattr(room, 'standard_rent', 0)) if getattr(room, 'standard_rent', None) else 0,
                    'is_available': getattr(room, 'is_available', True),
                    'created_at': room.created_at.isoformat() if getattr(room, 'created_at', None) else None,
                    'updated_at': room.updated_at.isoformat() if getattr(room, 'updated_at', None) else None
                }
                data['rooms'].append(room_data)
            except Exception as e:
                print(f"备份区域 {getattr(room, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份区域数据时出错: {e}")

    # 3. 备份租客数据
    try:
        tenants = Tenant.query.all()
        for tenant in tenants:
            try:
                # 安全地构建租客数据字典
                tenant_data = {
                    'id': tenant.id,
                    'room_id': getattr(tenant, 'room_id', None),
                    'first_name': getattr(tenant, 'first_name', ''),
                    'last_name': getattr(tenant, 'last_name', ''),
                    'name': f"{getattr(tenant, 'first_name', '')} {getattr(tenant, 'last_name', '')}".strip(),
                    'phone': getattr(tenant, 'phone', ''),
                    'email': getattr(tenant, 'email', ''),
                    'move_in_date': tenant.move_in_date.isoformat() if getattr(tenant, 'move_in_date', None) else None,
                    'contract_end_date': tenant.contract_end_date.isoformat() if getattr(tenant, 'contract_end_date', None) else None,
                    'monthly_rent': float(tenant.monthly_rent) if getattr(tenant, 'monthly_rent', None) else 0,
                    'deposit_amount': float(tenant.deposit_amount) if getattr(tenant, 'deposit_amount', None) else 0,
                    'rent_due_day': getattr(tenant, 'rent_due_day', 1),
                    'is_active': getattr(tenant, 'is_active', True),
                    'created_at': tenant.created_at.isoformat() if getattr(tenant, 'created_at', None) else None,
                    'updated_at': tenant.updated_at.isoformat() if getattr(tenant, 'updated_at', None) else None
                }
                # 安全地获取区域号
                try:
                    if hasattr(tenant, 'room') and tenant.room:
                        tenant_data['room_number'] = getattr(tenant.room, 'room_number', '')
                    else:
                        tenant_data['room_number'] = ''
                except:
                    tenant_data['room_number'] = ''
                
                data['tenants'].append(tenant_data)
            except Exception as e:
                print(f"备份租客 {getattr(tenant, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份租客数据时出错: {e}")

    # 4. 备份付款数据
    try:
        payments = Payment.query.all()
        for payment in payments:
            try:
                # 安全地构建付款数据字典
                payment_data = {
                    'id': payment.id,
                    'tenant_id': getattr(payment, 'tenant_id', None),
                    'amount': float(payment.amount) if getattr(payment, 'amount', None) else 0,
                    'paid_at': payment.paid_at.isoformat() if getattr(payment, 'paid_at', None) else None,
                    'method': getattr(payment, 'method', ''),
                    'note': getattr(payment, 'note', ''),
                    'created_at': payment.created_at.isoformat() if getattr(payment, 'created_at', None) else None,
                    'updated_at': payment.updated_at.isoformat() if getattr(payment, 'updated_at', None) else None
                }
                data['payments'].append(payment_data)
            except Exception as e:
                print(f"备份付款 {getattr(payment, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份付款数据时出错: {e}")

    # 5. 备份收入记录
    try:
        income_records = IncomeRecord.query.all()
        for record in income_records:
            try:
                # 安全地构建收入记录数据字典
                record_data = {
                    'id': getattr(record, 'id', None),
                    'tenant_id': getattr(record, 'tenant_id', None),
                    'amount': float(getattr(record, 'amount', 0)) if getattr(record, 'amount', None) else 0,
                    'income_type': getattr(record, 'income_type', ''),
                    'income_date': record.income_date.isoformat() if getattr(record, 'income_date', None) else None,
                    'description': getattr(record, 'description', ''),
                    'created_at': record.created_at.isoformat() if getattr(record, 'created_at', None) else None
                }
                data['income_records'].append(record_data)
            except Exception as e:
                print(f"备份收入记录 {getattr(record, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份收入记录时出错: {e}")

    # 6. 备份支出记录
    try:
        expense_records = ExpenseRecord.query.all()
        for record in expense_records:
            try:
                # 安全地构建支出记录数据字典
                record_data = {
                    'id': getattr(record, 'id', None),
                    'amount': float(getattr(record, 'amount', 0)) if getattr(record, 'amount', None) else 0,
                    'expense_type': getattr(record, 'expense_type', ''),
                    'expense_date': record.expense_date.isoformat() if getattr(record, 'expense_date', None) else None,
                    'description': getattr(record, 'description', ''),
                    'created_at': record.created_at.isoformat() if getattr(record, 'created_at', None) else None
                }
                data['expense_records'].append(record_data)
            except Exception as e:
                print(f"备份支出记录 {getattr(record, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份支出记录时出错: {e}")

    # 7. 备份第三方账单
    try:
        third_party_bills = ThirdPartyBill.query.all()
        for bill in third_party_bills:
            try:
                # 安全地构建第三方账单数据字典
                bill_data = {
                    'id': getattr(bill, 'id', None),
                    'bill_type': getattr(bill, 'bill_type', ''),
                    'amount': float(getattr(bill, 'amount', 0)) if getattr(bill, 'amount', None) else 0,
                    'bill_date': bill.bill_date.isoformat() if getattr(bill, 'bill_date', None) else None,
                    'due_date': bill.due_date.isoformat() if getattr(bill, 'due_date', None) else None,
                    'vendor_name': getattr(bill, 'vendor_name', ''),
                    'description': getattr(bill, 'description', ''),
                    'is_paid': getattr(bill, 'is_paid', False),
                    'created_at': bill.created_at.isoformat() if getattr(bill, 'created_at', None) else None
                }
                data['third_party_bills'].append(bill_data)
            except Exception as e:
                print(f"备份第三方账单 {getattr(bill, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份第三方账单时出错: {e}")

    # 8. 备份维修工单
    try:
        maintenance_orders = MaintenanceOrder.query.all()
        for order in maintenance_orders:
            try:
                # 安全地构建维修工单数据字典
                order_data = {
                    'id': getattr(order, 'id', None),
                    'room_id': getattr(order, 'room_id', None),
                    'title': getattr(order, 'title', ''),
                    'description': getattr(order, 'description', ''),
                    'priority': getattr(order, 'priority', ''),
                    'status': getattr(order, 'status', ''),
                    'estimated_cost': float(getattr(order, 'estimated_cost', 0)) if getattr(order, 'estimated_cost', None) else 0,
                    'actual_cost': float(getattr(order, 'actual_cost', 0)) if getattr(order, 'actual_cost', None) else 0,
                    'created_at': order.created_at.isoformat() if getattr(order, 'created_at', None) else None,
                    'completed_at': order.completed_at.isoformat() if getattr(order, 'completed_at', None) else None
                }
                data['maintenance_orders'].append(order_data)
            except Exception as e:
                print(f"备份维修工单 {getattr(order, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份维修工单时出错: {e}")

    # 9. 备份月度支出记录
    try:
        monthly_expenses = MonthlyExpense.query.all()
        for expense in monthly_expenses:
            try:
                # 安全地构建月度支出数据字典
                expense_data = {
                    'id': getattr(expense, 'id', None),
                    'expense_name': getattr(expense, 'expense_name', ''),
                    'expense_type': getattr(expense, 'expense_type', ''),
                    'amount': float(getattr(expense, 'amount', 0)) if getattr(expense, 'amount', None) else 0,
                    'expense_date': expense.expense_date.isoformat() if getattr(expense, 'expense_date', None) else None,
                    'payment_method': getattr(expense, 'payment_method', ''),
                    'vendor': getattr(expense, 'vendor', ''),
                    'description': getattr(expense, 'description', ''),
                    'created_at': expense.created_at.isoformat() if getattr(expense, 'created_at', None) else None
                }
                data['monthly_expenses'].append(expense_data)
            except Exception as e:
                print(f"备份月度支出记录 {getattr(expense, 'id', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份月度支出记录时出错: {e}")

    # 已弃用的定期账单备份已移除（数据已迁移到月度支出）

    # 11. 备份系统设置
    try:
        system_settings = SystemSettings.query.all()
        for setting in system_settings:
            try:
                # 安全地构建系统设置数据字典
                setting_data = {
                    'id': getattr(setting, 'id', None),
                    'setting_key': getattr(setting, 'setting_key', ''),
                    'setting_value': getattr(setting, 'setting_value', ''),
                    'setting_type': getattr(setting, 'setting_type', 'string'),
                    'description': getattr(setting, 'description', ''),
                    'created_at': setting.created_at.isoformat() if getattr(setting, 'created_at', None) else None,
                    'updated_at': setting.updated_at.isoformat() if getattr(setting, 'updated_at', None) else None
                }
                data['system_settings'].append(setting_data)
            except Exception as e:
                print(f"备份系统设置 {getattr(setting, 'setting_key', 'Unknown')} 时出错: {e}")
                continue
    except Exception as e:
        print(f"备份系统设置时出错: {e}")


@bp.route('/settings')
@login_required
@admin_required
def settings():
    """系统设置页面"""
    users = User.query.all()
    return render_template('settings.html', users=users)


@bp.route('/settings/add-user', methods=['POST'])
@login_required
@admin_required
def add_user():
    """添加新用户"""
    username = request.form.get('username')
    password = request.form.get('password')
    is_admin = 'is_admin' in request.form
    
    if not username or not password:
        flash('用户名和密码不能为空', 'danger')
        return redirect(url_for('admin.settings'))
    
    if User.query.filter_by(username=username).first():
        flash('此用户名已存在', 'danger')
        return redirect(url_for('admin.settings'))
    
    try:
        user = User(username=username, is_admin=is_admin)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('用户已添加成功', 'success')
    except SQLAlchemyError as e:
        db.session.rollback()
        flash(f'添加用户失败: {str(e)}', 'danger')
    
    return redirect(url_for('admin.settings'))


@bp.route('/settings/edit-user/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def edit_user(user_id):
    """编辑用户信息"""
    user = User.query.get_or_404(user_id)
    
    # 防止删除最后一个管理员账户
    if user.is_admin and not 'is_admin' in request.form:
        admin_count = User.query.filter_by(is_admin=True).count()
        if admin_count <= 1:
            flash('必须保留至少一个管理员账户', 'danger')
            return redirect(url_for('admin.settings'))
    
    password = request.form.get('password')
    current_password = request.form.get('current_password')
    is_admin = 'is_admin' in request.form
    
    # 如果是修改自己的密码，需要验证当前密码
    if user.id == current_user.id and password:
        if not current_password:
            flash('修改自己的密码需要提供当前密码', 'danger')
            return redirect(url_for('admin.settings'))
        
        if not user.check_password(current_password):
            flash('当前密码错误', 'danger')
            return redirect(url_for('admin.settings'))
    
    try:
        if password:
            user.set_password(password)
        
        user.is_admin = is_admin
        db.session.commit()
        flash('用户信息更新成功', 'success')
    except SQLAlchemyError as e:
        db.session.rollback()
        flash(f'更新用户信息失败: {str(e)}', 'danger')
    
    return redirect(url_for('admin.settings'))


@bp.route('/settings/delete-user/<int:user_id>')
@login_required
@admin_required
def delete_user(user_id):
    """删除用户"""
    if current_user.id == user_id:
        flash('不能删除当前登录用户', 'danger')
        return redirect(url_for('admin.settings'))
    
    user = User.query.get_or_404(user_id)
    
    # 防止删除最后一个管理员账户
    if user.is_admin:
        admin_count = User.query.filter_by(is_admin=True).count()
        if admin_count <= 1:
            flash('必须保留至少一个管理员账户', 'danger')
            return redirect(url_for('admin.settings'))
    
    try:
        db.session.delete(user)
        db.session.commit()
        flash('用户已删除成功', 'success')
    except SQLAlchemyError as e:
        db.session.rollback()
        flash(f'删除用户失败: {str(e)}', 'danger')
    
    return redirect(url_for('admin.settings'))


@bp.route('/backup/database')
@login_required
@admin_required
def backup_database(return_path=False):
    """备份数据库"""
    try:
        # 确保备份目录存在
        backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        
        # 创建时间戳
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 准备数据
        data = {
            'backup_date': datetime.now().isoformat(),
            'backup_info': {
                'version': '1.0',
                'system': '租客管理系统',
                'total_tables': 10
            },
            'users': [],
            'tenants': [],
            'rooms': [],
            'payments': [],
            'income_records': [],
            'expense_records': [],
            'third_party_bills': [],
            'maintenance_orders': [],
            'monthly_expenses': [],
            'system_settings': []
        }
        
        # 备份所有数据表
        _backup_all_tables(data)
        
        # 更新备份信息统计
        data['backup_info']['stats'] = {
            'users': len(data['users']),
            'tenants': len(data['tenants']),
            'rooms': len(data['rooms']),
            'payments': len(data['payments']),
            'income_records': len(data['income_records']),
            'expense_records': len(data['expense_records']),
            'third_party_bills': len(data['third_party_bills']),
            'maintenance_orders': len(data['maintenance_orders']),
            'monthly_expenses': len(data['monthly_expenses']),
            'system_settings': len(data['system_settings'])
        }
        
        # 写入JSON文件
        filename = f'backup_{timestamp}.json'
        filepath = os.path.join(backup_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        # 如果需要返回路径，直接返回
        if return_path:
            return filepath
            
        # 创建内存文件对象用于下载
        buffer = io.BytesIO()
        with open(filepath, 'rb') as f:
            buffer.write(f.read())
        buffer.seek(0)
        
        flash('数据库备份已成功创建', 'success')
        
        return send_file(
            buffer,
            mimetype='application/json',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        if return_path:
            return None
        flash(f'创建备份过程中发生错误: {str(e)}', 'danger')
        return redirect(url_for('admin.settings'))


def create_auto_backup(return_path=False):
    """创建自动备份，用于应用退出时调用"""
    try:
        # 确保备份目录存在
        backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        
        # 创建时间戳
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 准备数据
        data = {
            'backup_date': datetime.now().isoformat(),
            'backup_info': {
                'version': '1.0',
                'system': '租客管理系统',
                'total_tables': 10
            },
            'users': [],
            'tenants': [],
            'rooms': [],
            'payments': [],
            'income_records': [],
            'expense_records': [],
            'third_party_bills': [],
            'maintenance_orders': [],
            'monthly_expenses': [],
            'system_settings': []
        }
        
        # 备份所有数据表
        _backup_all_tables(data)
        
        # 写入JSON文件
        filename = f'auto_backup_{timestamp}.json'
        filepath = os.path.join(backup_dir, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"自动备份已创建: {filepath}")
        
        if return_path:
            return filepath
        return True
        
    except Exception as e:
        print(f"创建自动备份时发生错误: {str(e)}")
        return False


@bp.route('/backup/export-json')
@login_required
@admin_required
def export_json_data():
    """导出JSON数据"""
    try:
        # 准备数据
        data = {
            'export_date': datetime.now().isoformat(),
            'export_info': {
                'version': '1.0',
                'system': '租客管理系统',
                'total_tables': 10
            },
            'users': [],
            'tenants': [],
            'rooms': [],
            'payments': [],
            'income_records': [],
            'expense_records': [],
            'third_party_bills': [],
            'maintenance_orders': [],
            'monthly_expenses': [],
            'system_settings': []
        }
        
        # 备份所有数据表
        _backup_all_tables(data)
        
        # 更新导出信息统计
        data['export_info']['stats'] = {
            'users': len(data['users']),
            'tenants': len(data['tenants']),
            'rooms': len(data['rooms']),
            'payments': len(data['payments']),
            'income_records': len(data['income_records']),
            'expense_records': len(data['expense_records']),
            'third_party_bills': len(data['third_party_bills']),
            'maintenance_orders': len(data['maintenance_orders']),
            'monthly_expenses': len(data['monthly_expenses']),
            'system_settings': len(data['system_settings'])
        }
        
        # 创建JSON响应
        response = jsonify(data)
        response.headers['Content-Disposition'] = f'attachment; filename=export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        response.headers['Content-Type'] = 'application/json'
        
        return response
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500 