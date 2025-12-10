import os
import uuid
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import current_app, send_file, abort
import mimetypes

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv'}
ALLOWED_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS

def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_type(filename):
    """获取文件类型"""
    ext = filename.rsplit('.', 1)[1].lower()
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        return 'image'
    elif ext in ALLOWED_VIDEO_EXTENSIONS:
        return 'video'
    return 'unknown'

def save_uploaded_file(file, upload_folder='uploads'):
    """保存上传的文件"""
    if file and allowed_file(file.filename):
        # 生成安全的文件名
        filename = secure_filename(file.filename)
        # 添加时间戳和UUID避免文件名冲突
        name, ext = os.path.splitext(filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        new_filename = f"{name}_{timestamp}_{unique_id}{ext}"
        
        # 确保上传目录存在
        upload_path = os.path.join(current_app.root_path, 'static', upload_folder)
        os.makedirs(upload_path, exist_ok=True)
        
        # 保存文件
        file_path = os.path.join(upload_path, new_filename)
        file.save(file_path)
        
        # 返回相对路径，使用正斜杠
        return upload_folder.replace('\\', '/') + '/' + new_filename
    
    return None

def delete_file(file_path):
    """删除文件"""
    if file_path:
        # 将正斜杠转换为系统路径分隔符
        file_path = file_path.replace('/', os.sep)
        full_path = os.path.join(current_app.root_path, 'static', file_path)
        if os.path.exists(full_path):
            os.remove(full_path)
            return True
    return False

def serve_file(file_path):
    """提供文件下载服务"""
    if not file_path:
        abort(404)
    
    # 将正斜杠转换为系统路径分隔符
    file_path = file_path.replace('/', os.sep)
    full_path = os.path.join(current_app.root_path, 'static', file_path)
    
    if not os.path.exists(full_path):
        abort(404)
    
    # 获取文件的MIME类型
    mime_type, _ = mimetypes.guess_type(full_path)
    if not mime_type:
        mime_type = 'application/octet-stream'
    
    return send_file(full_path, mimetype=mime_type, as_attachment=True)

def get_file_info(file_path):
    """获取文件信息"""
    if not file_path:
        return None
    
    # 将正斜杠转换为系统路径分隔符
    file_path = file_path.replace('/', os.sep)
    full_path = os.path.join(current_app.root_path, 'static', file_path)
    
    if not os.path.exists(full_path):
        return None
    
    file_stat = os.stat(full_path)
    file_type = get_file_type(file_path)
    
    return {
        'path': file_path.replace(os.sep, '/'),  # 返回正斜杠格式
        'name': os.path.basename(file_path),
        'type': file_type,
        'size': file_stat.st_size,
        'size_formatted': format_file_size(file_stat.st_size),
        'modified': datetime.fromtimestamp(file_stat.st_mtime)
    }

def format_file_size(size_bytes):
    """格式化文件大小"""
    if size_bytes == 0:
        return "0B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f}{size_names[i]}" 