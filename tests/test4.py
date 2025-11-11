from pathlib import Path
from paddleocr import PPStructureV3

# --- 配置输入和输出文件夹 ---
# 请将 "your_pdf_folder" 替换为存放 PDF 文件的实际文件夹路径
input_folder = Path(r"D:\User\Pictures\invoices_data")
# 请将 "markdown_output_folder" 替换为您希望保存 Markdown 文件的目标文件夹路径
output_folder = Path(r"D:\User\Pictures\invoices_markdown_output")

# 确保输出文件夹存在
output_folder.mkdir(parents=True, exist_ok=True)

# --- 初始化模型 (只需一次) ---
# 请确保 PP-StructureV3.yaml 配置文件路径正确
pipeline = PPStructureV3(paddlex_config="./PP-StructureV3.yaml")

# --- 遍历输入文件夹中的所有 PDF 文件 ---
for pdf_path in input_folder.glob("*.pdf"):
    print(f"--- 正在处理文件: {pdf_path.name} ---")
    
    # 对单个 PDF 文件进行预测
    output = pipeline.predict(input=str(pdf_path))

    markdown_list = []
    markdown_images = []

    # 收集每一页的 Markdown 结果和图片
    for res in output:
        md_info = res.markdown
        markdown_list.append(md_info)
        markdown_images.append(md_info.get("markdown_images", {}))

    # 将所有页面的 Markdown 内容合并
    markdown_texts = pipeline.concatenate_markdown_pages(markdown_list)

    # --- 保存 Markdown 文件 ---
    # 使用原始 PDF 文件名来命名 .md 文件，并保存在输出文件夹中
    mkd_file_path = output_folder / f"{pdf_path.stem}.md"
    with open(mkd_file_path, "w", encoding="utf-8") as f:
        f.write(markdown_texts)
    print(f"Markdown 文件已保存至: {mkd_file_path}")

    # --- 保存从 Markdown 中提取的图片 ---
    # 图片会保存在输出文件夹内的一个与 Markdown 文件同名的子文件夹中
    for item in markdown_images:
        if item:
            for img_path, image in item.items():
                # 构建图片的完整保存路径
                full_img_path = output_folder / img_path
                full_img_path.parent.mkdir(parents=True, exist_ok=True)
                image.save(full_img_path)
    
    print(f"--- 文件 {pdf_path.name} 处理完成 ---\n")

print("所有 PDF 文件处理完毕。")