// ---------- 文件类型切换 ----------
let fileType = 'image';
document.querySelectorAll('input[name="fileType"]').forEach(radio => {
    radio.onchange = function () {
        fileType = this.value;
        if (fileType === 'image') {
            fileInput.accept = 'image/*';
        } else {
            fileInput.accept = 'application/pdf';
        }
        clearPreview();
    }
});

// ---------- DOM 元素引用 ----------
const fileUploader = document.getElementById('fileUploader');
const fileInput = document.getElementById('fileInput');
const uploadBtn = document.getElementById('uploadBtn');
const previewArea = document.getElementById('previewArea');
const processBtn = document.getElementById('processBtn');
let uploadedFile = null;

// ---------- 选择/拖拽文件 ----------
uploadBtn.onclick = () => fileInput.click();

fileUploader.addEventListener('dragover', e => {
    e.preventDefault();
    fileUploader.classList.add('dragover');
});
fileUploader.addEventListener('dragleave', e => {
    e.preventDefault();
    fileUploader.classList.remove('dragover');
});
fileUploader.addEventListener('drop', e => {
    e.preventDefault();
    fileUploader.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    handleFile(file);
});
fileInput.onchange = e => {
    if (e.target.files.length > 0) {
        handleFile(e.target.files[0]);
    }
};

function handleFile(file) {
    // 客户端类型校验
    if (fileType === 'image' && !file.type.startsWith('image/')) {
        alert('请选择图片文件');
        return;
    }
    if (fileType === 'pdf' && file.type !== 'application/pdf') {
        alert('请选择PDF文件');
        return;
    }
    // 生成缩略图网格（替代全尺寸预览）
    uploadedFile = file;
    previewArea.innerHTML = '';

    // 新增：缩略图容器样式（网格）
    previewArea.style.display = 'grid';
    previewArea.style.gridTemplateColumns = 'repeat(auto-fill, 120px)';
    previewArea.style.gap = '12px';

    // 创建缩略图卡片
    const thumb = document.createElement('div');
    thumb.className = 'preview-thumb';
    thumb.title = '点击预览';
    thumb.tabIndex = 0;

    if (fileType === 'image') {
        const img = document.createElement('img');
        img.src = URL.createObjectURL(file);
        thumb.appendChild(img);
    } else {
        // PDF 缩略图占位
        const box = document.createElement('div');
        box.className = 'preview-thumb-pdf';
        const label = document.createElement('div');
        label.className = 'preview-thumb-pdf-label';
        label.textContent = 'PDF';
        const name = document.createElement('div');
        name.className = 'preview-thumb-pdf-name';
        name.textContent = file.name || '未命名.pdf';
        box.appendChild(label);
        box.appendChild(name);
        thumb.appendChild(box);
    }

    // 点击/键盘选中触发大尺寸预览
    const open = () => openFilePreview();
    thumb.addEventListener('click', open);
    thumb.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            open();
        }
    });

    previewArea.appendChild(thumb);
    processBtn.disabled = false;
}

function clearPreview() {
    // 清空预览并重置按钮状态
    previewArea.innerHTML = '';
    // 移除网格布局样式
    previewArea.style.display = '';
    previewArea.style.gridTemplateColumns = '';
    previewArea.style.gap = '';
    uploadedFile = null;
    processBtn.disabled = true;
}

// 新增：统一设置大尺寸模态布局（响应式）
function applyLargeModalLayout() {
    modalBg.style.display = 'flex';
    modalContent.className = 'modal';
}

// 新增：上传文件的全屏/大尺寸预览（图片或 PDF）
function openFilePreview() {
    if (!uploadedFile) return;
    applyLargeModalLayout();
    const url = URL.createObjectURL(uploadedFile);
    const isImg = uploadedFile.type.startsWith('image/');
    modalContent.innerHTML = `
        <button class="close-modal-btn" onclick="closeModal()">×</button>
        ${isImg
            ? `<div class="modal-preview-img">
                   <img src="${url}" alt="${uploadedFile.name || ''}"/>
               </div>`
            : `<iframe src="${url}" class="modal-preview-pdf"></iframe>`
        }
    `;
}

// ---------- 触发后端 OCR ----------
processBtn.onclick = function () {
    if (!uploadedFile) return;
    processBtn.disabled = true;
    const formData = new FormData();
    formData.append('file', uploadedFile);
    fetch('/upload', { method: 'POST', body: formData })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                alert('处理成功！');
                clearPreview();
                loadTasks();
            } else {
                alert('处理失败：' + (data.error || '未知错误'));
            }
        })
        .catch(() => alert('网络错误'));
};

// ---------- 结果表格渲染 ----------
const resultTableBody = document.querySelector('#resultTable tbody');
const selectAll = document.getElementById('selectAll');
let tasks = [];
let selectedIds = [];

function loadTasks() {
    // 拉取最新任务列表
    fetch('/api/tasks')
        .then(res => res.json())
        .then(data => {
            tasks = data;
            renderTable();
        });
}
loadTasks();

function renderTable() {
    resultTableBody.innerHTML = '';
    selectedIds = [];
    tasks.forEach(task => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><input type="checkbox" class="row-checkbox" data-id="${task.id}"></td>
            <td>${task.filename}</td>
            <td>${task.timestamp}</td>
            <td>${task.total_pages || '-'}</td>
            <td>${task.status}</td>
            <td>
                <button class="actions-btn view-btn" onclick="viewResult('${task.id}')">查看结果</button>
                <button class="actions-btn save-img-btn" onclick="saveImg('${task.id}')">保存图片</button>
                <button class="actions-btn download-btn" onclick="downloadResult('${task.id}')">下载结果</button>
                <button class="actions-btn delete-btn" onclick="deleteTask('${task.id}')">删除</button>
            </td>
        `;
        resultTableBody.appendChild(tr);
    });
    updateBatchToolbar();
    document.querySelectorAll('.row-checkbox').forEach(cb => {
        cb.onchange = function () {
            const id = this.getAttribute('data-id');
            if (this.checked) {
                if (!selectedIds.includes(id)) selectedIds.push(id);
            } else {
                selectedIds = selectedIds.filter(x => x !== id);
            }
            updateBatchToolbar();
        }
    });
    selectAll.checked = false;
    selectAll.onchange = function () {
        document.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.checked = selectAll.checked;
            const id = cb.getAttribute('data-id');
            if (selectAll.checked) {
                if (!selectedIds.includes(id)) selectedIds.push(id);
            } else {
                selectedIds = [];
            }
        });
        updateBatchToolbar();
    };
}

function updateBatchToolbar() {
    // 根据选中数量控制批量按钮状态
    batchDownloadBtn.disabled = selectedIds.length === 0;
    batchSaveImgBtn.disabled = selectedIds.length === 0;
    batchDeleteBtn.disabled = selectedIds.length === 0;
}

// ---------- 行级操作 ----------
function viewResult(id) {
    fetch(`/api/task/${id}/result`)
        .then(res => res.json())
        .then(data => {
            showModal(data.images, data.text);
        });
}
function saveImg(id) {
    window.open(`/api/task/${id}/download_img`, '_blank');
}
function downloadResult(id) {
    window.open(`/api/task/${id}/download`, '_blank');
}
function deleteTask(id) {
    if (!confirm('确定要删除该任务吗？')) return;
    fetch(`/api/task/${id}`, { method: 'DELETE' })
        .then(res => res.json())
        .then(data => {
            if (data.success) loadTasks();
            else alert('删除失败');
        });
}

// ---------- 批量操作 ----------
const batchDownloadBtn = document.getElementById('batchDownloadBtn');
const batchSaveImgBtn = document.getElementById('batchSaveImgBtn');
const batchDeleteBtn = document.getElementById('batchDeleteBtn');

batchDownloadBtn.onclick = function () {
    if (selectedIds.length === 0) return;
    fetch('/api/tasks/batch_download', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: selectedIds })
    }).then(res => res.blob())
        .then(blob => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'batch_results.zip';
            a.click();
        });
};
batchSaveImgBtn.onclick = function () {
    if (selectedIds.length === 0) return;
    fetch('/api/tasks/batch_download_img', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: selectedIds })
    }).then(res => res.blob())
        .then(blob => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'batch_images.zip';
            a.click();
        });
};
batchDeleteBtn.onclick = function () {
    if (selectedIds.length === 0) return;
    if (!confirm('确定要批量删除选中的任务吗？')) return;
    fetch('/api/tasks/batch_delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: selectedIds })
    }).then(res => res.json())
        .then(data => {
            if (data.success) loadTasks();
            else alert('批量删除失败');
        });
};

// ---------- 模态框展示 ----------
function showModal(imgs, text) {
    // 放大模态框，提升图片与文本可读性
    applyLargeModalLayout();
    modalContent.innerHTML = `
        <button class="close-modal-btn" onclick="closeModal()">×</button>
        <div class="modal-imgs">
            ${imgs.map(src => `<img src="${src}">`).join('')}
        </div>
        <div class="modal-text">${text || ''}</div>
    `;
}

function closeModal() {
    // 隐藏模态框并清空内容
    modalBg.style.display = 'none';
    modalContent.innerHTML = '';
    modalContent.className = ''; // 移除 .modal class
}
const modalBg = document.getElementById('modalBg');
const modalContent = document.getElementById('modalContent');