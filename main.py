'''
Author: qianyu
Date: 2026-05-07 21:07:37
LastEditTime: 2026-05-08 15:34:30
'''
import cv2
import numpy as np
import base64
import json
import easyocr
from typing import List, Dict, Tuple, Optional, Union
from PIL import Image
try:
    from simple_lama_inpainting import SimpleLama
    LAMA_AVAILABLE = True
except ImportError:
    LAMA_AVAILABLE = False
    SimpleLama = None

simple_lama = None

def init_lama():
    global simple_lama
    if LAMA_AVAILABLE and simple_lama is None:
        try:
            simple_lama = SimpleLama(device="cuda")
        except:
            try:
                simple_lama = SimpleLama(device="cpu")
            except:
                simple_lama = None

def inpaint_with_lama(img_path: str, mask: np.ndarray) -> np.ndarray:
    """
    使用LAMA算法进行图像修复
    """
    if not LAMA_AVAILABLE or simple_lama is None:
        init_lama()
        if simple_lama is None:
            raise RuntimeError("LAMA算法不可用")
    
    img_pil = Image.open(img_path).convert('RGB')
    mask_pil = Image.fromarray(mask).convert('L')
    result_pil = simple_lama(img_pil, mask_pil)
    return np.array(result_pil)

def generate_mask_from_bboxes(img_shape: Tuple[int, int], bboxes: List[List[int]]) -> np.ndarray:
    """
    根据文本框生成mask图像
    """
    mask = np.zeros(img_shape[:2], dtype="uint8")
    for bbox in bboxes:
        x1, y1, x2, y2 = bbox
        cv2.rectangle(mask, (x1, y1), (x2, y2), 255, -1)
    return mask

def detect_text_and_bboxes(img_path: str, lang_list: List[str] = ['ch_sim', 'en']) -> Dict:
    """
    图像文本识别与边界检测方法
    
    输入：单张图像文件（支持常见格式如JPG、PNG）
    功能：识别图像中的文本内容，同时检测并定位每个文本框的四个边界坐标
    输出：包含文本内容字符串和对应文本框边界坐标数组的JSON对象
    
    Args:
        img_path: 图像文件路径
        lang_list: 语言列表，默认为中英文
        
    Returns:
        dict: 包含 'texts' 和 'bboxes' 的字典
    """
    reader = easyocr.Reader(lang_list)
    
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"无法找到或打开图片文件: {img_path}")
    
    result = reader.readtext(img_path)
    
    texts = []
    bboxes = []
    
    for detection in result:
        box = detection[0]
        text = detection[1]
        
        x_coords = [point[0] for point in box]
        y_coords = [point[1] for point in box]
        
        x_min = min(x_coords)
        y_min = min(y_coords)
        x_max = max(x_coords)
        y_max = max(y_coords)
        
        texts.append(text)
        bboxes.append([int(x_min), int(y_min), int(x_max), int(y_max)])
    
    return {
        'texts': texts,
        'bboxes': bboxes
    }


def inpaint_image_with_bboxes(img_path: str, bboxes: List[List[int]], 
                              output_path: Optional[str] = None,
                              inpaint_radius: int = 3,
                              method: str = 'telea',
                              mask: Optional[np.ndarray] = None) -> np.ndarray:
    """
    图像掩码生成与修复方法
    
    输入：原始图像文件和掩码区域的四个边界坐标
    功能：根据提供的边界坐标生成精确掩码，使用图像修复算法处理掩码区域
    输出：修复后的图像文件（保持与输入图像相同的格式和分辨率）
    
    Args:
        img_path: 原始图像文件路径
        bboxes: 边界坐标列表，每个边界为 [x1, y1, x2, y2]
        output_path: 输出文件路径（可选）
        inpaint_radius: 修复半径，默认为3
        method: 修复方法，支持 'telea', 'ns', 'gaussian', 'median', 'bilateral', 'lama'
        mask: 可选的自定义mask，如果提供则不通过bboxes生成
        
    Returns:
        np.ndarray: 修复后的图像
    """
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"无法找到或打开图片文件: {img_path}")
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    if mask is None:
        mask = np.zeros(img_rgb.shape[:2], dtype="uint8")
        for bbox in bboxes:
            x1, y1, x2, y2 = bbox
            cv2.rectangle(mask, (x1, y1), (x2, y2), 255, -1)
    
    if method == 'lama':
        inpainted_img = inpaint_with_lama(img_path, mask)
    elif method == 'telea':
        inpaint_method = cv2.INPAINT_TELEA
        inpainted_img = cv2.inpaint(img_rgb, mask, inpaint_radius, inpaint_method)
    elif method == 'ns':
        inpaint_method = cv2.INPAINT_NS
        inpainted_img = cv2.inpaint(img_rgb, mask, inpaint_radius, inpaint_method)
    elif method == 'gaussian':
        kernel_size = inpaint_radius * 2 + 1
        inpainted_img = cv2.GaussianBlur(img_rgb, (kernel_size, kernel_size), 0)
        inpainted_img = cv2.bitwise_and(inpainted_img, inpainted_img, mask=mask) + \
                       cv2.bitwise_and(img_rgb, img_rgb, mask=cv2.bitwise_not(mask))
    elif method == 'median':
        kernel_size = inpaint_radius * 2 + 1
        inpainted_img = cv2.medianBlur(img_rgb, kernel_size)
        inpainted_img = cv2.bitwise_and(inpainted_img, inpainted_img, mask=mask) + \
                       cv2.bitwise_and(img_rgb, img_rgb, mask=cv2.bitwise_not(mask))
    elif method == 'bilateral':
        diameter = inpaint_radius * 2 + 1
        inpainted_img = cv2.bilateralFilter(img_rgb, diameter, 75, 75)
        inpainted_img = cv2.bitwise_and(inpainted_img, inpainted_img, mask=mask) + \
                       cv2.bitwise_and(img_rgb, img_rgb, mask=cv2.bitwise_not(mask))
    else:
        inpaint_method = cv2.INPAINT_TELEA
        inpainted_img = cv2.inpaint(img_rgb, mask, inpaint_radius, inpaint_method)
    
    if output_path:
        cv2.imwrite(output_path, cv2.cvtColor(inpainted_img, cv2.COLOR_RGB2BGR))
    
    return inpainted_img


def render_text_to_svg(img_path: str, bboxes: List[List[int]], texts: List[str],
                       font_family: str = 'SimHei, Heiti SC, Microsoft YaHei, sans-serif',
                       font_size: Optional[int] = None,
                       font_bold: bool = True,
                       text_color: Union[str, Tuple[int, int, int]] = 'black',
                       output_path: str = 'output.svg') -> str:
    """
    SVG文本渲染与合成方法
    
    输入：基础图像文件、文本框的四个边界坐标、文本内容字符串、字体属性
    功能：在指定的文本框边界内，按照提供的字体属性渲染文本内容
    输出：包含原始图像与渲染文本的合成SVG文件
    
    Args:
        img_path: 基础图像文件路径
        bboxes: 边界坐标列表，每个边界为 [x1, y1, x2, y2]
        texts: 文本内容列表
        font_family: 字体名称
        font_size: 字号大小（可选，自动计算）
        font_bold: 是否加粗
        text_color: 文本颜色（RGB或十六进制）
        output_path: 输出SVG文件路径
        
    Returns:
        str: 生成的SVG文件路径
    """
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"无法找到或打开图片文件: {img_path}")
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    height, width = img_rgb.shape[:2]
    
    _, buffer = cv2.imencode('.png', cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
    img_base64 = base64.b64encode(buffer).decode('utf-8')
    
    if isinstance(text_color, tuple):
        text_color = f'rgb{text_color}'
    
    font_weight = 'bold' if font_bold else 'normal'
    
    svg_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
    <image href="data:image/png;base64,{img_base64}" width="{width}" height="{height}"/>
'''
    
    for i, (bbox, text) in enumerate(zip(bboxes, texts)):
        x1, y1, x2, y2 = bbox
        box_width = x2 - x1
        box_height = y2 - y1
        
        if font_size is None:
            fs = max(10, int(box_height * 0.85))
        else:
            fs = font_size
        
        svg_content += f'''    <text x="{x1}" y="{y1 + box_height - (box_height * 0.15)}" 
        font-family="{font_family}" 
        font-size="{fs}" 
        font-weight="{font_weight}" 
        fill="{text_color}"
        style="dominant-baseline: baseline;">{text}</text>
'''
    
    svg_content += '</svg>'
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(svg_content)
    
    return output_path


def complete_process(img_path: str, output_img: str = 'text_removed.jpg', 
                     output_svg: str = 'output.svg') -> Tuple[np.ndarray, str, Dict]:
    """
    完整处理流程示例函数
    
    整合了三个方法的完整流程
    
    Args:
        img_path: 输入图像路径
        output_img: 输出修复图像路径
        output_svg: 输出SVG路径
        
    Returns:
        tuple: (修复后的图像, SVG路径, 检测结果)
    """
    detection_result = detect_text_and_bboxes(img_path)
    inpainted_img = inpaint_image_with_bboxes(img_path, detection_result['bboxes'], output_img)
    svg_path = render_text_to_svg(output_img, detection_result['bboxes'], detection_result['texts'], 
                                  output_path=output_svg)
    
    return inpainted_img, svg_path, detection_result


if __name__ == '__main__':
    img_path = '1.png'
    
    try:
        print("=" * 50)
        print("方法1：图像文本识别与边界检测")
        print("=" * 50)
        detection_result = detect_text_and_bboxes(img_path)
        print("检测到的文本:")
        for i, (text, bbox) in enumerate(zip(detection_result['texts'], detection_result['bboxes'])):
            print(f"  {i+1}. '{text}' - 边界: {bbox}")
        
        print("\n" + "=" * 50)
        print("方法2：图像掩码生成与修复")
        print("=" * 50)
        inpainted_img = inpaint_image_with_bboxes(img_path, detection_result['bboxes'], 'text_removed.jpg')
        print("修复图像已保存为: text_removed.jpg")
        
        print("\n" + "=" * 50)
        print("方法3：SVG文本渲染与合成")
        print("=" * 50)
        svg_path = render_text_to_svg('text_removed.jpg', detection_result['bboxes'], detection_result['texts'])
        print(f"SVG文件已生成: {svg_path}")
        
        print("\n" + "=" * 50)
        print("完整流程完成！")
        print("=" * 50)
        
    except FileNotFoundError as e:
        print(f"错误: {e}")
