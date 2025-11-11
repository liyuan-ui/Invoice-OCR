import cv2
import re
from paddleocr import PPStructureV3
from paddleocr import PaddleOCR
from dataclasses import dataclass, asdict, field
from typing import Dict, Any, List
import os
from lxml import etree # 用于解析HTML

# ==============================================================================
# 步骤 1: 最终的数据结构定义
# ==============================================================================

@dataclass
class LineItem:
    """定义表格中的一行项目"""
    name: str = None          # 货物或应税劳务、服务名称
    model: str = None         # 规格型号
    unit: str = None          # 单位
    quantity: str = None      # 数量
    unit_price: str = None    # 单价
    amount: str = None        # 金额
    tax_rate: str = None      # 税率
    tax_amount: str = None    # 税额

@dataclass
class PartyInfo:
    """定义参与方（购买方或销售方）的结构化信息"""
    name: str = None              # 名称 (例如：公司全称)
    tax_id: str = None            # 纳税人识别号
    address_phone: str = None     # 地址、电话
    bank_account: str = None      # 开户行及账号

@dataclass
class VatInvoiceData:
    """存储增值税电子普通发票的完整数据结构"""
     # === 右上角区域 ===
    invoice_code: str = None      # 发票代码: 通常位于发票右上角，是一串数字。
    invoice_number: str = None    # 发票号码: 紧跟在发票代码下方，是一串数字。
    issue_date: str = None        # 开票日期: 格式通常为 YYYY年MM月DD日。
    verify_code: str = None       # 校 验 码: 用于验证发票真伪的一串数字。

    # === 左上角区域 ===
    machine_number: str = None    # 机器编号: 打印发票的税控设备编号。

    # === 参与方信息 ===
    buyer: PartyInfo = field(default_factory=PartyInfo)      # 购买方信息: 包含名称、税号等。
    seller: PartyInfo = field(default_factory=PartyInfo)     # 销售方信息: 包含名称、税号、地址电话、银行账号。
    
    # === 表格核心内容 ===
    line_items: List[LineItem] = field(default_factory=list) # 货物或服务行项目列表: 这是一个列表，可以包含多行商品/服务信息。

    # === 合计金额区域 ===
    total_amount_in_words: str = None # 价税合计 (大写): 用中文大写数字表示的总金额。
    total_amount_in_figures: str = None # 价税合计 (小写): 用阿拉伯数字表示的总金额。

    # === 底部人员信息 ===
    payee: str = None             # 收款人: 负责收款的人员姓名。
    reviewer: str = None          # 复核: 负责复核发票信息的人员姓名。
    drawer: str = None            # 开票人: 负责开具发票的人员姓名。


# 步骤 2: 更新坐标模板，增加表格区域
INVOICE_TEMPLATE_ROIS = {
    # ... (之前的字段坐标保持不变)
    "invoice_code":           [62, 82, 915, 1055],
    "invoice_number":         [88, 108, 915, 1000],
    "issue_date":             [112, 132, 915, 1070],
    "verify_code":            [138, 158, 915, 1140],
    "machine_number":         [168, 188, 125, 290],
    "buyer.name":             [225, 245, 230, 650],
    "buyer.tax_id":           [250, 270, 230, 650],
    "total_amount_in_words":  [728, 752, 330, 650],
    "total_amount_in_figures":[728, 752, 850, 960],
    "seller.name":            [775, 795, 230, 650],
    "seller.tax_id":          [800, 820, 230, 650],
    "seller.address_phone":   [825, 845, 230, 750],
    "seller.bank_account":    [850, 870, 230, 750],
    "payee":                  [898, 918, 140, 240],
    "reviewer":               [898, 918, 430, 530],
    "drawer":                 [898, 918, 620, 720],

    # 新增: 表格的整体区域坐标，用于表格识别
    "table_area":             [350, 680, 40, 1120]
}

# ==============================================================================
# OCR 初始化：一个用于普通识别，一个用于表格结构识别
# ==============================================================================
print("正在初始化 PaddleOCR 引擎...")
try:
    # 通用 OCR 引擎
    ocr_engine = PaddleOCR(paddlex_config="PaddleOCR.yaml")
    # 表格识别引擎
    table_engine = PPStructureV3(paddlex_config="PP-StructureV3.yaml")
except Exception as e:
    print(f"初始化 PaddleOCR 引擎失败: {e}")
    ocr_engine = None
    table_engine = None

# ==============================================================================
# 核心功能函数
# ==============================================================================

def preprocess_image(image_path: str):
    if not os.path.exists(image_path): raise FileNotFoundError(f"无法找到图片文件: {image_path}")
    img = cv2.imread(image_path)
    if img is None: raise IOError(f"无法读取图片: {image_path}")
    return img

def parse_ocr_result(ocr_result) -> str:
    if not ocr_result or not ocr_result[0]: return ""
    text_lines = [line[1][0] for line in ocr_result[0]]
    return re.sub(r'\s+', '', "".join(text_lines))

def parse_table_result(table_result) -> List[LineItem]:
    """
    解析 PP-Structure 返回的 HTML 表格，并转换为 LineItem 列表
    """
    line_items = []
    html_str = table_result[0]['res']['html']
    # 替换 <thead> 和 <tbody> 标签以便 lxml 正确解析
    html_str = html_str.replace('<thead>', '').replace('</thead>', '').replace('<tbody>', '').replace('</tbody>', '')
    html = etree.HTML(html_str)
    
    # 查找所有表格行 <tr>，跳过表头
    rows = html.xpath('.//tr')[1:] 
    
    for row in rows:
        cells = [cell.text for cell in row.xpath('.//td')]
        if len(cells) < 8: continue # 确保行数据完整

        item = LineItem(
            name=cells[0],
            model=cells[1],
            unit=cells[2],
            quantity=cells[3],
            unit_price=cells[4],
            amount=cells[5],
            tax_rate=cells[6],
            tax_amount=cells[7]
        )
        line_items.append(item)
    return line_items


def recognize_invoice_data(image_path: str, template_rois: Dict) -> VatInvoiceData:
    """主处理函数：集成了字段识别和表格识别"""
    if not ocr_engine or not table_engine:
        print("OCR 引擎未初始化，无法进行识别。")
        return VatInvoiceData()

    try:
        original_image = preprocess_image(image_path)
    except (FileNotFoundError, IOError) as e:
        print(e); return VatInvoiceData()

    extracted_data = VatInvoiceData()
    print(f"--- 开始处理发票: {image_path} ---")
    
    # 1. 识别固定位置的字段
    print("\n--- 正在识别固定字段... ---")
    for field_key, coords in template_rois.items():
        if field_key == "table_area": continue # 跳过表格区域

        y1, y2, x1, x2 = coords
        cropped_image = original_image[y1:y2, x1:x2]
        result = ocr_engine.ocr(cropped_image, cls=True)
        text = parse_ocr_result(result)
        text = re.sub(r'.*[:：]', '', text)

        if '.' in field_key:
            parent_key, child_key = field_key.split('.')
            parent_obj = getattr(extracted_data, parent_key)
            setattr(parent_obj, child_key, text)
        else:
            setattr(extracted_data, field_key, text)
        print(f"字段 [{field_key.ljust(25)}] 识别结果: {text}")

    # 2. 识别表格区域
    print("\n--- 正在识别表格行项目... ---")
    if "table_area" in template_rois:
        y1, y2, x1, x2 = template_rois["table_area"]
        table_image = original_image[y1:y2, x1:x2]
        
        # 使用表格引擎进行识别
        table_result = table_engine(table_image)
        
        try:
            extracted_data.line_items = parse_table_result(table_result)
            for i, item in enumerate(extracted_data.line_items):
                print(f"  [行 {i+1}] {asdict(item)}")
        except Exception as e:
            print(f"表格解析失败: {e}")

    return extracted_data

# ==============================================================================
# 数据验证 (已更新)
# ==============================================================================
def validate_invoice_data(data: VatInvoiceData) -> Dict[str, Any]:
    # ... (之前的 PartyInfo 验证和顶层字段验证代码保持不变) ...
    validation_results = {"is_valid": True, "errors": []}
    # ...
    
    # 新增: 验证每个行项目
    for i, item in enumerate(data.line_items):
        try:
            # 尝试将数字和金额字段转换为浮点数
            float(item.quantity)
            float(item.unit_price)
            float(item.amount)
            float(item.tax_amount)
        except (ValueError, TypeError):
            validation_results["is_valid"] = False
            validation_results["errors"].append(f"行项目 {i+1} 包含无效的数字或金额格式。")

    # ... (返回 validation_results)
    return validation_results

# ==============================================================================
# 主执行流程
# ==============================================================================
if __name__ == "__main__":
    invoice_image_path = "invoice_example.png" 

    if not os.path.exists(invoice_image_path):
        print(f"错误：请确保发票图片 '{invoice_image_path}' 与脚本在同一目录下。")
    else:
        invoice_info = recognize_invoice_data(invoice_image_path, INVOICE_TEMPLATE_ROIS)
        
        print("\n\n==============================================")
        print("          最终结构化识别结果")
        print("==============================================")
        
        # 使用自定义方式打印，让结果更美观
        invoice_dict = asdict(invoice_info)
        line_items = invoice_dict.pop("line_items", [])
        
        for key, value in invoice_dict.items():
            print(f"{key}: {value}")
        
        print("line_items:")
        if line_items:
            for i, item in enumerate(line_items):
                print(f"  - item_{i+1}: {item}")
        else:
            print("  (未识别到行项目)")
        
        print("==============================================")

        # 数据验证部分可以根据需要取消注释
        # validation = validate_invoice_data(invoice_info)
        # print("\n--- 数据验证结果 ---")
        # if validation["is_valid"]:
        #     print("✅ 所有关键数据项均通过格式验证！")
        # else:
        #     print("❌ 数据验证失败或存在格式问题，错误如下:")
        #     for error in validation["errors"]:
        #         print(f"  - {error}")