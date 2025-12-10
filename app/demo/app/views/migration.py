#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据迁移视图
处理Excel文件上传和数据迁移
"""

import os
import logging
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from werkzeug.utils import secure_filename
from flask_login import login_required, current_user

from app.utils.migration_service import MigrationService
from app.utils.excel_parser import ExcelParser

# 创建蓝图
bp = Blueprint('migration', __name__, url_prefix='/migration')

# 配置日志
logger = logging.getLogger(__name__)

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {'xls', 'xlsx'}

def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@bp.route('/')
@login_required
def index():
    """数据迁移首页"""
    migration_service = MigrationService()
    migration_history = migration_service.get_migration_history()
    
    return render_template('migration/index.html', 
                         migration_history=migration_history)

@bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    """文件上传页面"""
    if request.method == 'POST':
        # 检查是否有文件
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '请选择要上传的文件'})
        
        file = request.files['file']
        file_type = request.form.get('file_type')
        
        # 检查文件是否选择
        if file.filename == '':
            return jsonify({'success': False, 'error': '请选择要上传的文件'})
        
        # 检查文件类型
        if not file_type or file_type not in ['customers', 'sales']:
            return jsonify({'success': False, 'error': '请选择正确的文件类型'})
        
        # 检查文件扩展名
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': '不支持的文件格式，请上传 .xls 或 .xlsx 文件'})
        
        try:
            # 保存文件
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"{timestamp}_{filename}"
            
            # 创建上传目录
            upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'migration')
            os.makedirs(upload_dir, exist_ok=True)
            
            file_path = os.path.join(upload_dir, filename)
            file.save(file_path)
            
            # 验证文件
            parser = ExcelParser()
            is_valid, error_msg = parser.validate_file(file_path, file_type)
            
            if not is_valid:
                os.remove(file_path)  # 删除无效文件
                return jsonify({'success': False, 'error': f'文件验证失败: {error_msg}'})
            
            # 执行数据迁移
            migration_service = MigrationService()
            
            if file_type == 'customers':
                result = migration_service.migrate_customers_file(file_path, filename)
            else:  # sales
                result = migration_service.migrate_sales_file(file_path, filename)
            
            # 删除临时文件
            try:
                os.remove(file_path)
            except:
                pass
            
            # 处理迁移结果
            if result['success']:
                if result['failed_records'] == 0:
                    message = f'数据迁移成功！共处理 {result["total_records"]} 条记录'
                else:
                    message = f'数据迁移部分成功！成功 {result["success_records"]} 条，失败 {result["failed_records"]} 条'
                
                return jsonify({
                    'success': True,
                    'message': message,
                    'total_records': result['total_records'],
                    'success_records': result['success_records'],
                    'failed_records': result['failed_records']
                })
            else:
                return jsonify({
                    'success': False,
                    'error': result.get("error", "未知错误")
                })
            
        except Exception as e:
            logger.error(f"文件上传处理时出错: {e}")
            return jsonify({
                'success': False,
                'error': f'文件处理时出错: {str(e)}'
            })
    
    return render_template('migration/upload.html')

@bp.route('/history')
@login_required
def history():
    """迁移历史页面"""
    migration_service = MigrationService()
    migration_history = migration_service.get_migration_history()
    
    return render_template('migration/history.html', 
                         migration_history=migration_history)

@bp.route('/details/<int:migration_id>')
@login_required
def details(migration_id):
    """迁移详情页面"""
    migration_service = MigrationService()
    migration_details = migration_service.get_migration_details(migration_id)
    
    if not migration_details:
        flash('迁移记录不存在', 'error')
        return redirect(url_for('migration.history'))
    
    return render_template('migration/details.html', 
                         migration=migration_details)

@bp.route('/api/validate', methods=['POST'])
@login_required
def validate_file():
    """API: 验证文件格式"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '请选择文件'})
        
        file = request.files['file']
        file_type = request.form.get('file_type')
        
        if not file_type or file_type not in ['customers', 'sales']:
            return jsonify({'success': False, 'error': '请选择正确的文件类型'})
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': '不支持的文件格式'})
        
        # 保存临时文件进行验证
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        
        upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'temp')
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, filename)
        file.save(file_path)
        
        # 验证文件
        parser = ExcelParser()
        is_valid, error_msg = parser.validate_file(file_path, file_type)
        
        # 删除临时文件
        try:
            os.remove(file_path)
        except:
            pass
        
        if is_valid:
            return jsonify({'success': True, 'message': '文件格式正确'})
        else:
            return jsonify({'success': False, 'error': error_msg})
            
    except Exception as e:
        logger.error(f"文件验证时出错: {e}")
        return jsonify({'success': False, 'error': str(e)})

@bp.route('/api/preview', methods=['POST'])
@login_required
def preview_file():
    """API: 预览文件内容"""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': '请选择文件'})
        
        file = request.files['file']
        file_type = request.form.get('file_type')
        
        if not file_type or file_type not in ['customers', 'sales']:
            return jsonify({'success': False, 'error': '请选择正确的文件类型'})
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': '不支持的文件格式'})
        
        # 保存临时文件进行预览
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{timestamp}_{filename}"
        
        upload_dir = os.path.join(current_app.root_path, 'static', 'uploads', 'temp')
        os.makedirs(upload_dir, exist_ok=True)
        
        file_path = os.path.join(upload_dir, filename)
        file.save(file_path)
        
        # 解析文件内容
        parser = ExcelParser()
        
        if file_type == 'customers':
            data = parser.parse_customers_file(file_path)
            preview_data = data[:10]  # 只显示前10条
        else:  # sales
            data = parser.parse_sales_file(file_path)
            preview_data = data[:10]  # 只显示前10条
        
        # 删除临时文件
        try:
            os.remove(file_path)
        except:
            pass
        
        return jsonify({
            'success': True,
            'total_records': len(data),
            'preview_data': preview_data,
            'file_type': file_type
        })
        
    except Exception as e:
        logger.error(f"文件预览时出错: {e}")
        return jsonify({'success': False, 'error': str(e)})