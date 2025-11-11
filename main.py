from paddleocr import PaddleOCR
from flask import (
    Flask,
    request,
    render_template,
    jsonify,
    send_file,
    send_from_directory,
    abort,
)
import os
import json
from werkzeug.utils import secure_filename
from datetime import datetime
import shutil

# 应用初始化与配置
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB max file size
app.config["UPLOAD_FOLDER"] = "./uploads"
app.config["IMG_FOLDER"] = "./uploads/imgs"
app.config["PDF_FOLDER"] = "./uploads/pdfs"
app.config["OUTPUT_FOLDER"] = "./output"

# 确保上传与输出目录存在
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["IMG_FOLDER"], exist_ok=True)
os.makedirs(app.config["PDF_FOLDER"], exist_ok=True)
os.makedirs(app.config["OUTPUT_FOLDER"], exist_ok=True)

# 全局初始化 OCR 引擎，避免重复创建
ocr = PaddleOCR(paddlex_config="PaddleOCR.yaml")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "bmp", "pdf"}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "bmp"}
PDF_EXTENSIONS = {"pdf"}


def allowed_file(filename):
    """检查文件扩展名是否在允许列表"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def is_image_file(filename):
    """判断是否为图片文件"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in IMAGE_EXTENSIONS


def is_pdf_file(filename):
    """判断是否为 PDF 文件"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in PDF_EXTENSIONS


def process_file(file_path):
    """调用 PaddleOCR 对文件执行文字识别"""
    try:
        # PaddleOCR can handle both images and PDFs directly
        result = ocr.predict(input=file_path)
        return result
    except Exception as e:
        print(f"Error processing file: {e}")
        return None


def get_tasks():
    """扫描输出目录，汇总任务概览信息"""
    tasks = []
    for dir_name in os.listdir(app.config["OUTPUT_FOLDER"]):
        dir_path = os.path.join(app.config["OUTPUT_FOLDER"], dir_name)
        if os.path.isdir(dir_path):
            # 解析时间戳
            timestamp_str = ""
            parts = dir_name.split("_")
            if (
                len(parts) >= 2
                and parts[0].isdigit()
                and len(parts[0]) == 8
                and len(parts[1]) == 6
            ):
                timestamp_str = f"{parts[0]}_{parts[1]}"
                try:
                    dt = datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S")
                    timestamp_fmt = dt.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    timestamp_fmt = ""
            else:
                timestamp_fmt = ""

            # 查找 _res.json
            total_pages = 0
            result_json = None
            original_filename = dir_name  # 默认值
            for f in os.listdir(dir_path):
                if f.endswith("_res.json"):
                    result_json = os.path.join(dir_path, f)
                    if os.path.exists(result_json) and os.path.getsize(result_json) > 0:
                        total_pages += 1
            if (
                result_json
                and os.path.exists(result_json)
                and os.path.getsize(result_json) > 0
            ):
                # 提取原始文件名
                with open(result_json, "r", encoding="utf-8") as jf:
                    data = json.load(jf)
                    input_path = data.get("input_path", "")
                    # 获取文件名部分并去掉开头的时间戳
                    original_filename = os.path.basename(input_path).split("_", 2)[-1]
                    # parts = original_filename.split('_', 2)
                    # if len(parts) >= 3 and parts[0].isdigit() and len(parts[0]) == 8 and parts[1].isdigit() and len(parts[1]) == 6:
                    #     original_filename = parts[2]

            if total_pages > 0:
                tasks.append(
                    {
                        "id": dir_name,
                        "filename": original_filename,
                        "timestamp": timestamp_fmt,
                        "total_pages": total_pages,
                        "status": "处理成功",
                    }
                )
            else:
                tasks.append(
                    {
                        "id": dir_name,
                        "filename": original_filename,
                        "timestamp": timestamp_fmt,
                        "total_pages": 1,
                        "status": "待处理",
                    }
                )
    return tasks


@app.route("/")
def index():
    """渲染前端单页应用"""
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_file():
    """处理文件上传请求并触发 OCR 识别"""
    # 校验上传内容是否存在
    if "file" not in request.files:
        return jsonify({"error": "没有选择文件"}), 400

    file = request.files["file"]
    # 校验文件名有效性
    if file.filename == "":
        return jsonify({"error": "没有选择文件"}), 400

    if file and allowed_file(file.filename):
        # filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{file.filename}"

        # 根据文件类型选择存储目录
        if is_image_file(file.filename):
            upload_folder = app.config["IMG_FOLDER"]
        elif is_pdf_file(file.filename):
            upload_folder = app.config["PDF_FOLDER"]
        else:
            return jsonify({"error": "不支持的文件格式"}), 400

        filepath = os.path.join(upload_folder, filename)
        file.save(filepath)

        # 执行 OCR 识别
        results = process_file(filepath)

        if results:
            # 保存识别结果文件
            filename_without_extension = os.path.splitext(filename)[0]
            output_path = os.path.join(
                app.config["OUTPUT_FOLDER"], filename_without_extension
            ).replace("\\", "/")
            for result in results:
                result.save_to_img(output_path)
                result.save_to_json(output_path)

            # 返回前端所需数据
            return jsonify({"success": True})
        else:
            return jsonify({"error": "OCR处理失败"}), 500

    return jsonify({"error": "不支持的文件格式"}), 400


@app.route("/api/tasks", methods=["GET"])
def api_tasks():
    """返回所有任务概览列表"""
    return jsonify(get_tasks())


@app.route("/api/task/<task_id>/image/<img_name>", methods=["GET"])
def api_task_image(task_id, img_name):
    """返回单张结果图片"""
    dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
    return send_from_directory(dir_path, img_name)


@app.route("/api/task/<task_id>/result", methods=["GET"])
def api_task_result(task_id):
    """返回指定任务的图片预览地址与识别文本"""
    dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
    # 查找图片和json
    img_files = [
        f
        for f in os.listdir(dir_path)
        if f.endswith("_ocr_res_img.jpg") or f.endswith("_ocr_res_img.png")
    ]
    json_files = [f for f in os.listdir(dir_path) if f.endswith(".json")]
    text_content = ""
    for jf in json_files:
        with open(os.path.join(dir_path, jf), "r", encoding="utf-8") as f:
            data = json.load(f)
            if "rec_texts" in data:
                text_content += "\n".join(data["rec_texts"]) + "\n"
    return jsonify(
        {
            "images": [f"/api/task/{task_id}/image/{img}" for img in img_files],
            "text": text_content,
        }
    )


@app.route("/api/task/<task_id>", methods=["DELETE"])
def api_task_delete(task_id):
    """删除指定任务的输出目录"""
    dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
    if os.path.exists(dir_path):
        shutil.rmtree(dir_path)
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "任务不存在"}), 404


@app.route("/api/tasks/batch_delete", methods=["POST"])
def api_tasks_batch_delete():
    """批量删除选中任务的输出目录"""
    ids = request.json.get("ids", [])
    for task_id in ids:
        dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
        if os.path.exists(dir_path):
            shutil.rmtree(dir_path)
    return jsonify({"success": True})


@app.route("/api/task/<task_id>/download_img", methods=["GET"])
def api_task_download_img(task_id):
    """打包并下载指定任务的全部结果图片"""
    dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
    # 打包所有图片
    imgs = [
        f
        for f in os.listdir(dir_path)
        if f.endswith("_ocr_res_img.jpg") or f.endswith("_ocr_res_img.png")
    ]
    if not imgs:
        abort(404)
    zip_path = os.path.join(dir_path, f"{task_id}_images.zip")
    import zipfile

    with zipfile.ZipFile(zip_path, "w") as zf:
        for img in imgs:
            zf.write(os.path.join(dir_path, img), img)
    return send_file(
        zip_path, as_attachment=True, download_name=f"{task_id}_images.zip"
    )


@app.route("/api/tasks/batch_download_img", methods=["POST"])
def api_tasks_batch_download_img():
    """批量打包下载选中任务的全部结果图片"""
    ids = request.json.get("ids", [])
    zip_path = os.path.join(app.config["OUTPUT_FOLDER"], "batch_images.zip")
    import zipfile

    with zipfile.ZipFile(zip_path, "w") as zf:
        for task_id in ids:
            dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
            for f in os.listdir(dir_path):
                if f.endswith("_ocr_res_img.jpg") or f.endswith("_ocr_res_img.png"):
                    zf.write(os.path.join(dir_path, f), f"{task_id}/{f}")
    return send_file(zip_path, as_attachment=True, download_name="batch_images.zip")


@app.route("/api/task/<task_id>/download", methods=["GET"])
def api_task_download(task_id):
    """下载指定任务的 JSON 结果文件"""
    dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
    # 默认下载json结果
    for f in os.listdir(dir_path):
        if f.endswith(".json"):
            return send_from_directory(dir_path, f, as_attachment=True)
    abort(404)


@app.route("/api/tasks/batch_download", methods=["POST"])
def api_tasks_batch_download():
    """批量打包下载选中任务的 JSON 结果"""
    ids = request.json.get("ids", [])
    zip_path = os.path.join(app.config["OUTPUT_FOLDER"], "batch_results.zip")
    import zipfile

    with zipfile.ZipFile(zip_path, "w") as zf:
        for task_id in ids:
            dir_path = os.path.join(app.config["OUTPUT_FOLDER"], task_id)
            for f in os.listdir(dir_path):
                if f.endswith(".json"):
                    zf.write(os.path.join(dir_path, f), f"{task_id}/{f}")
    return send_file(zip_path, as_attachment=True, download_name="batch_results.zip")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
