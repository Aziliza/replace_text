'''
Author: qianyu
Date: 2026-05-07
Description: 文本替换网页应用后端
'''
import os
import uuid
import json
import hashlib
import cv2
import numpy as np
import base64
import logging
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from main import detect_text_and_bboxes, inpaint_image_with_bboxes, render_text_to_svg, generate_mask_from_bboxes

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
LOG_FOLDER = 'logs'
CACHE_FOLDER = 'cache'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_FOLDER, exist_ok=True)
os.makedirs(LOG_FOLDER, exist_ok=True)
os.makedirs(CACHE_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER
app.config['LOG_FOLDER'] = LOG_FOLDER
app.config['CACHE_FOLDER'] = CACHE_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

CACHE_FILE = os.path.join(CACHE_FOLDER, 'detection_cache.json')

# 日志配置
log_filename = os.path.join(LOG_FOLDER, f'app_{datetime.now().strftime("%Y%m%d")}.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 内存中的操作日志
operation_logs = []


def log_operation(action, message, level='INFO'):
    '''记录操作日志'''
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_entry = {
        'timestamp': timestamp,
        'action': action,
        'message': message,
        'level': level
    }
    operation_logs.append(log_entry)
    
    if level == 'ERROR':
        logger.error(f'{action}: {message}')
    else:
        logger.info(f'{action}: {message}')


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def calculate_file_hash(filepath):
    '''计算文件的MD5哈希值'''
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def load_cache():
    '''加载缓存数据'''
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_cache(cache_data):
    '''保存缓存数据'''
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logger.error(f'保存缓存失败: {e}')
        return False


def get_cached_detection(file_hash):
    '''获取缓存的文本检测结果'''
    cache = load_cache()
    if file_hash in cache:
        return cache[file_hash]
    return None


def set_cached_detection(file_hash, detection_result):
    '''缓存文本检测结果'''
    cache = load_cache()
    cache[file_hash] = detection_result
    return save_cache(cache)


def clear_cache():
    '''清空缓存'''
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)
    return True


def get_file_path(filename):
    '''获取文件路径，优先检查processed目录，再检查upload目录'''
    filepath = os.path.join(app.config['PROCESSED_FOLDER'], filename)
    if os.path.exists(filepath):
        return filepath
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if os.path.exists(filepath):
        return filepath
    return None


def img_to_base64(img):
    _, buffer = cv2.imencode('.png', img)
    return base64.b64encode(buffer).decode('utf-8')


def draw_bboxes_on_image(img_path, bboxes, colors=None):
    img = cv2.imread(img_path)
    if colors is None:
        colors = [(0, 255, 0)] * len(bboxes)
    
    for i, bbox in enumerate(bboxes):
        x1, y1, x2, y2 = bbox
        color = colors[i] if i < len(colors) else (0, 255, 0)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
    
    return img


@app.route('/')
def index():
    log_operation('页面访问', '用户访问主页')
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        log_operation('上传失败', '没有上传文件', 'ERROR')
        return jsonify({'error': '没有上传文件'}), 400
    
    file = request.files['file']
    if file.filename == '':
        log_operation('上传失败', '没有选择文件', 'ERROR')
        return jsonify({'error': '没有选择文件'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())
        ext = filename.rsplit('.', 1)[1].lower()
        new_filename = f"{unique_id}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
        file.save(filepath)
        
        log_operation('文件上传', f'成功上传文件: {filename} -> {new_filename}')
        
        try:
            file_hash = calculate_file_hash(filepath)
            cached_result = get_cached_detection(file_hash)
            
            if cached_result:
                log_operation('缓存命中', f'使用缓存的文本检测结果: {file_hash[:8]}...')
                detection_result = cached_result
            else:
                detection_result = detect_text_and_bboxes(filepath)
                set_cached_detection(file_hash, detection_result)
                log_operation('文本检测', f'检测到 {len(detection_result["texts"])} 个文本框')
            
            img = cv2.imread(filepath)
            img_bgr = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            preview_base64 = img_to_base64(img_bgr)
            
            return jsonify({
                'success': True,
                'filename': new_filename,
                'original_filename': filename,
                'texts': detection_result['texts'],
                'bboxes': detection_result['bboxes'],
                'preview': preview_base64
            })
        except Exception as e:
            log_operation('处理失败', str(e), 'ERROR')
            return jsonify({'error': f'处理失败: {str(e)}'}), 500
    
    log_operation('上传失败', '不支持的文件格式', 'ERROR')
    return jsonify({'error': '不支持的文件格式'}), 400


@app.route('/inpaint', methods=['POST'])
def inpaint():
    data = request.json
    filename = data.get('filename')
    bbox = data.get('bbox')
    algorithm = data.get('algorithm', 'telea')
    radius = data.get('radius', 3)
    
    if not filename or not bbox:
        log_operation('修复失败', '缺少必要参数', 'ERROR')
        return jsonify({'error': '缺少必要参数'}), 400
    
    filepath = get_file_path(filename)
    if not filepath:
        log_operation('修复失败', f'文件不存在: {filename}', 'ERROR')
        return jsonify({'error': '文件不存在'}), 404
    
    log_operation('掩码修复', f'开始修复文本框: {bbox}, 算法: {algorithm}')
    
    try:
        unique_id = str(uuid.uuid4())
        output_filename = f"inpainted_{unique_id}.png"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        inpainted_img = inpaint_image_with_bboxes(
            filepath, [bbox], output_path,
            inpaint_radius=radius,
            method=algorithm
        )
        
        img_bgr = cv2.cvtColor(inpainted_img, cv2.COLOR_RGB2BGR)
        result_base64 = img_to_base64(img_bgr)
        
        log_operation('掩码修复', f'修复完成，保存为: {output_filename}')
        
        return jsonify({
            'success': True,
            'filename': output_filename,
            'preview': result_base64
        })
    except Exception as e:
        log_operation('修复失败', str(e), 'ERROR')
        return jsonify({'error': f'修复失败: {str(e)}'}), 500


@app.route('/generate-mask', methods=['POST'])
def generate_mask():
    data = request.json
    filename = data.get('filename')
    bboxes = data.get('bboxes', [])
    
    if not filename:
        log_operation('Mask生成失败', '缺少必要参数', 'ERROR')
        return jsonify({'error': '缺少必要参数'}), 400
    
    filepath = get_file_path(filename)
    if not filepath:
        log_operation('Mask生成失败', f'文件不存在: {filename}', 'ERROR')
        return jsonify({'error': '文件不存在'}), 404
    
    log_operation('Mask生成', f'开始生成Mask，包含 {len(bboxes)} 个文本框')
    
    try:
        img = cv2.imread(filepath)
        mask = generate_mask_from_bboxes(img.shape, bboxes)
        
        mask_colored = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        mask_base64 = img_to_base64(mask_colored)
        
        unique_id = str(uuid.uuid4())
        mask_filename = f"mask_{unique_id}.png"
        mask_path = os.path.join(app.config['PROCESSED_FOLDER'], mask_filename)
        cv2.imwrite(mask_path, mask)
        
        log_operation('Mask生成', f'Mask生成完成: {mask_filename}')
        
        return jsonify({
            'success': True,
            'mask_filename': mask_filename,
            'mask_preview': mask_base64
        })
    except Exception as e:
        log_operation('Mask生成失败', str(e), 'ERROR')
        return jsonify({'error': f'Mask生成失败: {str(e)}'}), 500


@app.route('/inpaint-with-mask', methods=['POST'])
def inpaint_with_mask():
    data = request.json
    filename = data.get('filename')
    mask_base64 = data.get('mask')
    algorithm = data.get('algorithm', 'lama')
    radius = data.get('radius', 3)
    
    if not filename or not mask_base64:
        log_operation('Mask修复失败', '缺少必要参数', 'ERROR')
        return jsonify({'error': '缺少必要参数'}), 400
    
    filepath = get_file_path(filename)
    if not filepath:
        log_operation('Mask修复失败', f'文件不存在: {filename}', 'ERROR')
        return jsonify({'error': '文件不存在'}), 404
    
    log_operation('Mask修复', f'开始使用Mask修复，算法: {algorithm}')
    
    try:
        mask_data = base64.b64decode(mask_base64.split(',')[1] if ',' in mask_base64 else mask_base64)
        nparr = np.frombuffer(mask_data, np.uint8)
        mask = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
        
        unique_id = str(uuid.uuid4())
        output_filename = f"inpainted_mask_{unique_id}.png"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        inpainted_img = inpaint_image_with_bboxes(
            filepath, [], output_path,
            inpaint_radius=radius,
            method=algorithm,
            mask=mask
        )
        
        img_bgr = cv2.cvtColor(inpainted_img, cv2.COLOR_RGB2BGR)
        result_base64 = img_to_base64(img_bgr)
        
        log_operation('Mask修复', f'修复完成，保存为: {output_filename}')
        
        return jsonify({
            'success': True,
            'filename': output_filename,
            'preview': result_base64
        })
    except Exception as e:
        log_operation('Mask修复失败', str(e), 'ERROR')
        return jsonify({'error': f'修复失败: {str(e)}'}), 500


@app.route('/inpaint-multiple', methods=['POST'])
def inpaint_multiple():
    data = request.json
    filename = data.get('filename')
    bboxes = data.get('bboxes', [])
    algorithm = data.get('algorithm', 'telea')
    radius = data.get('radius', 3)
    
    if not filename:
        log_operation('批量修复失败', '缺少必要参数', 'ERROR')
        return jsonify({'error': '缺少必要参数'}), 400
    
    filepath = get_file_path(filename)
    if not filepath:
        log_operation('批量修复失败', f'文件不存在: {filename}', 'ERROR')
        return jsonify({'error': '文件不存在'}), 404
    
    log_operation('批量修复', f'开始修复 {len(bboxes)} 个文本框, 算法: {algorithm}')
    
    try:
        unique_id = str(uuid.uuid4())
        output_filename = f"inpainted_{unique_id}.png"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        inpainted_img = inpaint_image_with_bboxes(
            filepath, bboxes, output_path,
            inpaint_radius=radius,
            method=algorithm
        )
        
        img_bgr = cv2.cvtColor(inpainted_img, cv2.COLOR_RGB2BGR)
        result_base64 = img_to_base64(img_bgr)
        
        log_operation('批量修复', f'修复完成，保存为: {output_filename}')
        
        return jsonify({
            'success': True,
            'filename': output_filename,
            'preview': result_base64
        })
    except Exception as e:
        log_operation('批量修复失败', str(e), 'ERROR')
        return jsonify({'error': f'修复失败: {str(e)}'}), 500


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/processed/<filename>')
def processed_file(filename):
    return send_from_directory(app.config['PROCESSED_FOLDER'], filename)


@app.route('/generate-svg', methods=['POST'])
def generate_svg():
    data = request.json
    filename = data.get('filename')
    bboxes = data.get('bboxes', [])
    texts = data.get('texts', [])
    font_family = data.get('font_family', 'SimHei, Heiti SC, Microsoft YaHei, sans-serif')
    font_size = data.get('font_size')
    font_bold = data.get('font_bold', True)
    text_color = data.get('text_color', 'black')
    
    if not filename:
        log_operation('SVG生成失败', '缺少必要参数', 'ERROR')
        return jsonify({'error': '缺少必要参数'}), 400
    
    filepath = get_file_path(filename)
    if not filepath:
        log_operation('SVG生成失败', f'文件不存在: {filename}', 'ERROR')
        return jsonify({'error': '文件不存在'}), 404
    
    log_operation('SVG生成', f'开始生成SVG，包含 {len(texts)} 个文本')
    
    try:
        unique_id = str(uuid.uuid4())
        output_filename = f"output_{unique_id}.svg"
        output_path = os.path.join(app.config['PROCESSED_FOLDER'], output_filename)
        
        render_text_to_svg(
            filepath, bboxes, texts,
            font_family=font_family,
            font_size=font_size,
            font_bold=font_bold,
            text_color=text_color,
            output_path=output_path
        )
        
        log_operation('SVG生成', f'SVG生成完成: {output_filename}')
        
        return jsonify({
            'success': True,
            'filename': output_filename
        })
    except Exception as e:
        log_operation('SVG生成失败', str(e), 'ERROR')
        return jsonify({'error': f'SVG生成失败: {str(e)}'}), 500


@app.route('/logs', methods=['GET'])
def get_logs():
    '''获取操作日志'''
    return jsonify({
        'success': True,
        'logs': operation_logs[-50:],  # 返回最近50条日志
        'log_file': log_filename
    })


@app.route('/logs/download', methods=['GET'])
def download_logs():
    '''下载日志文件'''
    try:
        log_dir = app.config['LOG_FOLDER']
        log_files = sorted([f for f in os.listdir(log_dir) if f.endswith('.log')], reverse=True)
        
        if log_files:
            return send_from_directory(log_dir, log_files[0], as_attachment=True, 
                                     download_name=f'文本替换工具日志_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        else:
            return jsonify({'error': '没有找到日志文件'}), 404
    except Exception as e:
        log_operation('日志下载失败', str(e), 'ERROR')
        return jsonify({'error': str(e)}), 500


@app.route('/cache/stats', methods=['GET'])
def get_cache_stats():
    '''获取缓存统计信息'''
    cache = load_cache()
    cache_size = len(cache)
    cache_file_size = os.path.getsize(CACHE_FILE) if os.path.exists(CACHE_FILE) else 0
    
    return jsonify({
        'success': True,
        'cache_entries': cache_size,
        'cache_file_size': f"{cache_size / 1024:.2f} KB" if cache_file_size > 0 else "0 KB"
    })


@app.route('/cache/clear', methods=['POST'])
def clear_cache_endpoint():
    '''清空缓存'''
    try:
        clear_cache()
        log_operation('缓存管理', '缓存已清空')
        return jsonify({
            'success': True,
            'message': '缓存已清空'
        })
    except Exception as e:
        log_operation('缓存清空失败', str(e), 'ERROR')
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    log_operation('应用启动', 'Flask 应用已启动，运行在 http://0.0.0.0:5000')
    app.run(debug=True, host='0.0.0.0', port=5000)
