// 全局变量
let currentFilename = null;
let currentTexts = [];
let currentBboxes = [];
let inpaintedBboxes = []; // 已修复的文本框（从图片中删除的）
let selectedIndex = -1;
let originalImage = new Image();
let canvas, ctx, svg, canvasContainer;

// DOM 元素
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const uploadSection = document.getElementById('uploadSection');
const workspace = document.getElementById('workspace');
const progressBar = document.getElementById('progressBar');
const progressFill = document.getElementById('progressFill');
const actionPanel = document.getElementById('actionPanel');
const overlay = document.getElementById('overlay');
const editText = document.getElementById('editText');
const textList = document.getElementById('textList');
const toast = document.getElementById('toast');
const resetBtn = document.getElementById('resetBtn');
const inpaintAllBtn = document.getElementById('inpaintAllBtn');
const downloadImageBtn = document.getElementById('downloadImageBtn');
const downloadSvgBtn = document.getElementById('downloadSvgBtn');
const closePanel = document.getElementById('closePanel');
const editBtn = document.getElementById('editBtn');
const inpaintBtn = document.getElementById('inpaintBtn');
const showLogBtn = document.getElementById('showLogBtn');
const logPanel = document.getElementById('logPanel');
const closeLogPanel = document.getElementById('closeLogPanel');
const refreshLogBtn = document.getElementById('refreshLogBtn');
const downloadLogBtn = document.getElementById('downloadLogBtn');
const logList = document.getElementById('logList');
const deleteBtn = document.getElementById('deleteBtn');
const showCacheBtn = document.getElementById('showCacheBtn');
const cachePanel = document.getElementById('cachePanel');
const closeCachePanel = document.getElementById('closeCachePanel');
const clearCacheBtn = document.getElementById('clearCacheBtn');
const refreshCacheBtn = document.getElementById('refreshCacheBtn');
const cacheEntries = document.getElementById('cacheEntries');
const cacheSize = document.getElementById('cacheSize');

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    canvas = document.getElementById('imageCanvas');
    ctx = canvas.getContext('2d');
    svg = document.getElementById('bboxSvg');
    canvasContainer = document.getElementById('canvasContainer');
    initEventListeners();
});

// 事件监听器初始化
function initEventListeners() {
    uploadArea.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelect);
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });
    
    resetBtn.addEventListener('click', resetApp);
    inpaintAllBtn.addEventListener('click', inpaintAll);
    downloadImageBtn.addEventListener('click', downloadCurrentImage);
    downloadSvgBtn.addEventListener('click', downloadSvg);
    closePanel.addEventListener('click', hidePanel);
    overlay.addEventListener('click', hidePanel);
    editBtn.addEventListener('click', editTextContent);
    inpaintBtn.addEventListener('click', inpaintSelected);
    deleteBtn.addEventListener('click', deleteSelectedBbox);
    
    showLogBtn.addEventListener('click', showLogPanel);
    closeLogPanel.addEventListener('click', hideLogPanel);
    refreshLogBtn.addEventListener('click', refreshLogs);
    downloadLogBtn.addEventListener('click', downloadLogs);
    
    showCacheBtn.addEventListener('click', showCachePanel);
    closeCachePanel.addEventListener('click', hideCachePanel);
    clearCacheBtn.addEventListener('click', clearCache);
    refreshCacheBtn.addEventListener('click', loadCacheStats);
}

// 文件选择处理
function handleFileSelect(e) {
    if (e.target.files.length > 0) {
        handleFile(e.target.files[0]);
    }
}

// 处理文件上传
async function handleFile(file) {
    const allowedTypes = ['image/jpeg', 'image/png', 'image/webp'];
    if (!allowedTypes.includes(file.type)) {
        showToast('请上传 JPG、PNG 或 WEBP 格式的图片', 'error');
        return;
    }
    
    showProgress();
    simulateProgress();
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (result.success) {
            currentFilename = result.filename;
            currentTexts = [...result.texts];
            currentBboxes = [...result.bboxes];
            inpaintedBboxes = [];
            
            await loadImage(result.preview);
            showWorkspace();
            renderTextList();
            
            if (currentTexts.length > 0) {
                inpaintAllBtn.style.display = 'inline-flex';
            }
            
            showToast('文本检测成功！', 'success');
        } else {
            showToast(result.error || '上传失败', 'error');
        }
    } catch (error) {
        showToast('上传失败: ' + error.message, 'error');
    } finally {
        hideProgress();
    }
}

// 全局变量：原始图片尺寸
let originalImageWidth = 0;
let originalImageHeight = 0;

// 加载图片
function loadImage(base64Data) {
    return new Promise((resolve, reject) => {
        originalImage = new Image();
        originalImage.onload = () => {
            originalImageWidth = originalImage.width;
            originalImageHeight = originalImage.height;
            canvas.width = originalImageWidth;
            canvas.height = originalImageHeight;
            ctx.drawImage(originalImage, 0, 0);
            
            // 设置SVG尺寸与canvas一致
            svg.setAttribute('width', originalImageWidth);
            svg.setAttribute('height', originalImageHeight);
            svg.setAttribute('viewBox', `0 0 ${originalImageWidth} ${originalImageHeight}`);
            
            renderBboxes();
            
            // 监听窗口大小变化，重新调整
            window.addEventListener('resize', renderBboxes);
            
            resolve();
        };
        originalImage.onerror = reject;
        originalImage.src = 'data:image/png;base64,' + base64Data;
    });
}

// 渲染文本框
function renderBboxes() {
    svg.innerHTML = '';
    
    currentBboxes.forEach((bbox, index) => {
        const [x1, y1, x2, y2] = bbox;
        const boxWidth = x2 - x1;
        const boxHeight = y2 - y1;
        
        // 创建更大的不可见点击区域（向外扩展15px）
        const clickPadding = 15;
        const clickRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        clickRect.setAttribute('x', x1 - clickPadding);
        clickRect.setAttribute('y', y1 - clickPadding);
        clickRect.setAttribute('width', boxWidth + clickPadding * 2);
        clickRect.setAttribute('height', boxHeight + clickPadding * 2);
        clickRect.setAttribute('fill', 'transparent');
        clickRect.setAttribute('stroke', 'none');
        clickRect.setAttribute('data-index', index);
        clickRect.style.cursor = 'pointer';
        clickRect.addEventListener('click', () => selectBbox(index));
        svg.appendChild(clickRect);
        
        // 创建实际显示的文本框
        const displayRect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        displayRect.setAttribute('x', x1);
        displayRect.setAttribute('y', y1);
        displayRect.setAttribute('width', boxWidth);
        displayRect.setAttribute('height', boxHeight);
        displayRect.setAttribute('fill', 'none');
        displayRect.setAttribute('stroke', index === selectedIndex ? '#FF5722' : '#00E676');
        displayRect.setAttribute('stroke-width', '3');
        displayRect.setAttribute('data-index', index);
        displayRect.style.pointerEvents = 'none'; // 让点击事件穿透到不可见层
        svg.appendChild(displayRect);
    });
    
    // 确保 SVG 和 Canvas 尺寸一致
    svg.style.width = canvas.offsetWidth + 'px';
    svg.style.height = canvas.offsetHeight + 'px';
}

// 选择文本框
function selectBbox(index) {
    selectedIndex = index;
    renderBboxes();
    updateTextListSelection();
    showPanel();
    editText.value = currentTexts[index];
}

// 渲染文本列表
function renderTextList() {
    textList.innerHTML = '';
    
    currentTexts.forEach((text, index) => {
        const item = document.createElement('div');
        item.className = 'text-item' + (index === selectedIndex ? ' selected' : '');
        item.innerHTML = `
            <div class="text-item-content">
                <span class="text-item-label">#${index + 1}</span>
                <span class="text-item-text">${escapeHtml(text)}</span>
            </div>
            <div class="text-item-actions">
                <button class="btn btn-edit" onclick="selectBbox(${index})">编辑</button>
                <button class="btn btn-inpaint" onclick="singleInpaint(${index})">修复</button>
                <button class="btn btn-delete" onclick="deleteBbox(${index})">删除</button>
            </div>
        `;
        item.addEventListener('click', (e) => {
            if (!e.target.closest('button')) {
                selectBbox(index);
            }
        });
        textList.appendChild(item);
    });
}

// 删除选中的文本框（从操作面板）
function deleteSelectedBbox() {
    if (selectedIndex < 0) return;
    
    deleteBbox(selectedIndex);
}

// 删除文本框
function deleteBbox(index) {
    currentTexts.splice(index, 1);
    currentBboxes.splice(index, 1);
    
    if (selectedIndex === index) {
        selectedIndex = -1;
        hidePanel();
    } else if (selectedIndex > index) {
        selectedIndex--;
    }
    
    renderTextList();
    renderBboxes();
    showToast('文本框已删除', 'success');
}

// 更新列表选中状态
function updateTextListSelection() {
    const items = document.querySelectorAll('.text-item');
    items.forEach((item, index) => {
        item.classList.toggle('selected', index === selectedIndex);
    });
}

// 显示面板
function showPanel() {
    actionPanel.style.display = 'flex';
    overlay.style.display = 'block';
}

// 隐藏面板
function hidePanel() {
    actionPanel.style.display = 'none';
    overlay.style.display = 'none';
    selectedIndex = -1;
    renderBboxes();
    updateTextListSelection();
}

// 编辑文本内容
function editTextContent() {
    if (selectedIndex >= 0 && editText.value.trim()) {
        currentTexts[selectedIndex] = editText.value.trim();
        renderTextList();
        showToast('文本已更新！', 'success');
        hidePanel();
    }
}

// 修复选中的文本框
async function inpaintSelected() {
    if (selectedIndex < 0) return;
    
    showToast('正在修复...', 'info');
    
    try {
        const response = await fetch('/inpaint', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                filename: currentFilename,
                bbox: currentBboxes[selectedIndex]
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            // 只更新图片，不删除文本框（保留用于SVG渲染）
            await loadImage(result.preview);
            currentFilename = result.filename;
            
            showToast('图片修复成功！', 'success');
            hidePanel();
        } else {
            showToast(result.error || '修复失败', 'error');
        }
    } catch (error) {
        showToast('修复失败: ' + error.message, 'error');
    }
}

// 单个修复（从列表按钮调用）
async function singleInpaint(index) {
    selectedIndex = index;
    await inpaintSelected();
}

// 修复所有文本
async function inpaintAll() {
    if (currentBboxes.length === 0) return;
    
    showToast('正在修复所有文本...', 'info');
    
    try {
        const response = await fetch('/inpaint-multiple', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                filename: currentFilename,
                bboxes: currentBboxes
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            // 只更新图片，不删除文本框（保留用于SVG渲染）
            await loadImage(result.preview);
            currentFilename = result.filename;
            
            showToast('所有文本已从图片移除！', 'success');
        } else {
            showToast(result.error || '修复失败', 'error');
        }
    } catch (error) {
        showToast('修复失败: ' + error.message, 'error');
    }
}

// 显示工作区
function showWorkspace() {
    uploadSection.style.display = 'none';
    workspace.style.display = 'block';
}

// 重置应用
function resetApp() {
    currentFilename = null;
    currentTexts = [];
    currentBboxes = [];
    inpaintedBboxes = [];
    selectedIndex = -1;
    
    workspace.style.display = 'none';
    uploadSection.style.display = 'block';
    inpaintAllBtn.style.display = 'inline-flex';
    textList.innerHTML = '';
    svg.innerHTML = '';
    fileInput.value = '';
}

// 显示进度条
function showProgress() {
    progressBar.style.display = 'block';
    progressFill.style.width = '0%';
}

// 隐藏进度条
function hideProgress() {
    progressBar.style.display = 'none';
}

// 模拟进度
function simulateProgress() {
    let progress = 0;
    const interval = setInterval(() => {
        progress += Math.random() * 15;
        if (progress > 90) progress = 90;
        progressFill.style.width = progress + '%';
        if (progressBar.style.display === 'none') {
            clearInterval(interval);
        }
    }, 200);
}

// 显示提示消息
function showToast(message, type = 'info') {
    toast.textContent = message;
    toast.className = 'toast ' + type;
    toast.classList.add('show');
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// HTML 转义
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 下载当前图片
function downloadCurrentImage() {
    if (!currentFilename) {
        showToast('请先上传图片', 'error');
        return;
    }
    
    try {
        canvas.toBlob((blob) => {
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `text_replaced_${Date.now()}.png`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            showToast('图片下载成功！', 'success');
        }, 'image/png');
    } catch (error) {
        showToast('下载失败: ' + error.message, 'error');
    }
}

// 下载SVG
async function downloadSvg() {
    if (!currentFilename) {
        showToast('请先上传图片', 'error');
        return;
    }
    
    showToast('正在生成SVG...', 'info');
    
    try {
        const response = await fetch('/generate-svg', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                filename: currentFilename,
                bboxes: currentBboxes,
                texts: currentTexts
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            const svgUrl = `/processed/${result.filename}`;
            const a = document.createElement('a');
            a.href = svgUrl;
            a.download = `text_replaced_${Date.now()}.svg`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            showToast('SVG下载成功！', 'success');
        } else {
            showToast(result.error || 'SVG生成失败', 'error');
        }
    } catch (error) {
        showToast('下载失败: ' + error.message, 'error');
    }
}

// 显示日志面板
async function showLogPanel() {
    logPanel.style.display = 'flex';
    overlay.style.display = 'block';
    await refreshLogs();
}

// 隐藏日志面板
function hideLogPanel() {
    logPanel.style.display = 'none';
    overlay.style.display = 'none';
}

// 刷新日志
async function refreshLogs() {
    try {
        const response = await fetch('/logs');
        const result = await response.json();
        
        if (result.success) {
            renderLogs(result.logs);
        } else {
            showToast('获取日志失败', 'error');
        }
    } catch (error) {
        showToast('获取日志失败: ' + error.message, 'error');
    }
}

// 渲染日志列表
function renderLogs(logs) {
    logList.innerHTML = '';
    
    logs.reverse().forEach(log => {
        const item = document.createElement('div');
        item.className = `log-item ${log.level.toLowerCase()}`;
        item.innerHTML = `
            <div class="log-timestamp">${log.timestamp}</div>
            <div class="log-action">${escapeHtml(log.action)}</div>
            <div class="log-message">${escapeHtml(log.message)}</div>
        `;
        logList.appendChild(item);
    });
}

// 下载日志文件
async function downloadLogs() {
    try {
        const a = document.createElement('a');
        a.href = '/logs/download';
        a.download = `text_replacer_logs_${Date.now()}.log`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        showToast('日志下载成功！', 'success');
    } catch (error) {
        showToast('下载日志失败: ' + error.message, 'error');
    }
}

// 显示缓存面板
function showCachePanel() {
    cachePanel.style.display = 'block';
    overlay.style.display = 'block';
    loadCacheStats();
}

// 隐藏缓存面板
function hideCachePanel() {
    cachePanel.style.display = 'none';
    overlay.style.display = 'none';
}

// 加载缓存统计信息
async function loadCacheStats() {
    try {
        const response = await fetch('/cache/stats');
        const result = await response.json();
        
        if (result.success) {
            cacheEntries.textContent = result.cache_entries;
            cacheSize.textContent = result.cache_file_size;
        }
    } catch (error) {
        showToast('加载缓存统计失败: ' + error.message, 'error');
    }
}

// 清空缓存
async function clearCache() {
    if (!confirm('确定要清空所有缓存吗？这将导致已上传的图片需要重新解析。')) {
        return;
    }
    
    try {
        const response = await fetch('/cache/clear', {
            method: 'POST'
        });
        
        const result = await response.json();
        
        if (result.success) {
            showToast('缓存已清空', 'success');
            loadCacheStats();
        } else {
            showToast(result.error || '清空缓存失败', 'error');
        }
    } catch (error) {
        showToast('清空缓存失败: ' + error.message, 'error');
    }
}
