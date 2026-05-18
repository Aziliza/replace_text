# 图像文本替换工具

## 项目概述

图像文本替换工具是一个强大的 Web 应用程序，使用先进的 AI 技术实现图像中文本的检测、移除和替换功能。该工具支持多种图像修复算法，包括经典的 OpenCV 方法和最新的 LAMA AI 模型，提供直观的用户界面和强大的编辑功能。

## 核心功能

### 🔍 智能文本检测
- 使用 EasyOCR 进行多语言文本识别
- 自动检测并定位图像中的文本边界框
- 支持中文、英文等多种语言

### 🎨 多种修复算法
- **LAMA (LaMa inpainting)**：先进的 AI 图像修复算法
- **Telea**：快速的 Marching 方法
- **NS (Navier-Stokes)**：基于流体动力学的方法
- **高斯模糊**：平滑填充
- **中值滤波**：去除噪点
- **双边滤波**：保持边缘的平滑

### 🖌️ 可视化 Mask 编辑
- 基于文本框自动生成初始 Mask
- 交互式绘制和擦除工具
- 可调节画笔大小
- 叠加显示和仅 Mask 显示两种模式

### 📄 SVG 输出
- 支持将文本重新渲染为 SVG 格式
- 保持原始图像质量
- 支持自定义字体、字号和颜色

### 💾 智能缓存
- 缓存文本检测结果
- 避免重复解析相同图片
- 提高处理效率

### 📋 操作日志
- 记录所有关键操作
- 支持日志查看和下载
- 便于问题追踪

## 安装说明

### 前置要求
- Python 3.13 或更高版本
- uv 包管理器（推荐）
- 支持 CUDA 的 GPU（可选，用于加速 LAMA）

### 快速安装

```bash
# 克隆或下载项目
cd replace-text

# 使用 uv 安装依赖
uv sync

# 或使用 pip 安装
pip install -r requirements.txt
```

### 依赖说明

```toml
dependencies = [
    "torch",           # 深度学习框架
    "easyocr",         # 文本识别库
    "matplotlib>=3.10.9",
    "flask>=3.1.3",    # Web 框架
    "tokenizers>=0.23.0",
    "pillow>=10.0.0",  # 图像处理
    "simple-lama-inpainting>=0.1.0",  # LAMA 修复
]
```

## 使用指南

### 启动应用

```bash
# 使用 Python 直接运行
python app.py

# 或使用 uv 运行
uv run python app.py
```

应用将在 `http://127.0.0.1:5000` 启动。

### 基本使用流程

1. **上传图像**
   - 点击上传区域或拖拽图片
   - 支持 JPG、PNG、WEBP 格式

2. **查看检测结果**
   - 系统自动检测并标记文本框
   - 在文本列表中查看识别的文本

3. **编辑文本**
   - 点击文本框进行编辑
   - 修改文本内容
   - 删除不需要的文本框

4. **修复图像**
   - 选择修复算法
   - 单个或批量修复
   - 或使用 Mask 编辑模式（推荐 LAMA）

5. **下载结果**
   - 下载修复后的图片
   - 下载 SVG 文件（带文本替换）

### Mask 编辑模式

```javascript
// 在 Mask 编辑面板中
1. 点击"创建 Mask"按钮
2. 使用画笔工具调整 Mask 区域
3. 调节画笔大小
4. 切换显示模式（叠加/仅 Mask）
5. 点击"应用修复"使用 LAMA 算法修复
```

## 配置选项

### 后端配置

在 `app.py` 中可以配置：
- 上传文件大小限制
- 日志路径
- 缓存配置
- 端口号

### 前端配置

在 `static/app.js` 中可以调整：
- UI 显示选项
- 默认算法
- 画笔大小范围

## API 接口

### 上传图像
```http
POST /upload
Content-Type: multipart/form-data

Response:
{
  "success": true,
  "filename": "uuid.png",
  "texts": ["文本1", "文本2"],
  "bboxes": [[x1, y1, x2, y2], ...],
  "preview": "base64..."
}
```

### 生成 Mask
```http
POST /generate-mask
Content-Type: application/json
{
  "filename": "uuid.png",
  "bboxes": [[x1, y1, x2, y2], ...]
}

Response:
{
  "success": true,
  "mask_filename": "mask_uuid.png",
  "mask_preview": "base64..."
}
```

### 应用修复
```http
POST /inpaint-with-mask
Content-Type: application/json
{
  "filename": "uuid.png",
  "mask": "base64...",
  "algorithm": "lama"
}
```

### 批量修复
```http
POST /inpaint-multiple
Content-Type: application/json
{
  "filename": "uuid.png",
  "bboxes": [[x1, y1, x2, y2], ...],
  "algorithm": "telea"
}
```

## 贡献标准

我们欢迎社区贡献！请遵循以下指导原则：

### 代码规范
- 使用 Black 格式化代码
- 遵循 PEP 8 标准
- 添加类型提示
- 编写有意义的提交信息

### 提交流程

1. Fork 项目仓库
2. 创建功能分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 开启 Pull Request

### 测试要求
- 修复 Bug 时添加相应的测试
- 新增功能时添加测试用例
- 确保所有现有测试通过

## 项目架构

```
replace-text/
├── app.py                 # Flask 应用后端
├── main.py               # 核心功能模块
│   ├── detect_text_and_bboxes()    # 文本检测
│   ├── inpaint_image_with_bboxes()  # 图像修复
│   └── render_text_to_svg()        # SVG 渲染
├── inpaint.py            # LAMA 使用示例
├── static/
│   ├── app.js           # 前端逻辑
│   └── style.css        # 样式文件
├── templates/
│   └── index.html       # 主页面
├── cache/               # 检测结果缓存
├── uploads/            # 上传文件目录（自动创建）
└── processed/          # 处理结果目录（自动创建）
```

## 许可证信息

本项目采用 MIT 许可证。详见 LICENSE 文件。

```
MIT License

Copyright (c) 2026 replace-text contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 致谢

- **EasyOCR**：强大的 OCR 引擎
- **LAMA**：先进的图像修复算法
- **Flask**：轻量级 Web 框架
- **Pillow**：图像处理库

## 常见问题

### Q: LAMA 算法无法加载怎么办？
A: 确保已安装 `simple-lama-inpainting`，并检查 GPU 支持。首次运行会自动下载模型。

### Q: 文本检测不准确？
A: 可以使用 Mask 编辑模式手动调整区域，再使用 LAMA 修复。

### Q: 支持哪些图像格式？
A: JPG、PNG、WEBP 格式均支持。

## 联系方式

- **项目地址**：d:\learning\project\replace_text
- **问题反馈**：通过 Issue 报告问题
- **功能建议**：欢迎提出改进建议

## 更新日志

### v0.1.0 (2026-05-08)
- ✨ 初始版本发布
- 🎯 支持多种修复算法
- 🖼️ 实现 Mask 编辑功能
- 💾 添加智能缓存
- 📄 支持 SVG 输出
- 📋 添加操作日志

---

**Made with ❤️**
