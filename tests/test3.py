import re
import json
from dataclasses import dataclass, field
from typing import List

# ------------------- 数据结构定义 -------------------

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
    invoice_code: str = None      # 发票代码
    invoice_number: str = None    # 发票号码
    issue_date: str = None        # 开票日期
    verify_code: str = None       # 校验码

    # === 左上角区域 ===
    machine_number: str = None    # 机器编号

    # === 参与方信息 ===
    buyer: PartyInfo = field(default_factory=PartyInfo)      # 购买方信息
    seller: PartyInfo = field(default_factory=PartyInfo)     # 销售方信息
    
    # === 表格核心内容 ===
    line_items: List[LineItem] = field(default_factory=list) # 货物或服务行项目列表

    # === 合计金额区域 ===
    total_amount_in_words: str = None # 价税合计 (大写)
    total_amount_in_figures: str = None # 价税合计 (小写)

    # === 底部人员信息 ===
    payee: str = None             # 收款人
    reviewer: str = None          # 复核
    drawer: str = None            # 开票人

# ------------------- 解析函数 -------------------

def parse_invoice_data(parsing_res_list: list) -> VatInvoiceData:
    """
    从OCR工具生成的JSON结果中解析出发票信息，支持多行项目并修正了提取错误。
    """
    invoice = VatInvoiceData()

    for block in parsing_res_list:
        content = block.get("block_content", "")
        
        # --- 解析右上角和左上角信息 ---
        if "发票代码" in content:
            if match := re.search(r'发票代码：(\S+)', content): invoice.invoice_code = match.group(1)
            if match := re.search(r'发票号码：(\S+)', content): invoice.invoice_number = match.group(1)
            if match := re.search(r'开票日期：(\d{4}年\d{2}月\d{2}日)', content): invoice.issue_date = match.group(1)
            if match := re.search(r'校验码：(\S+)', content): invoice.verify_code = match.group(1)
        elif "机器编号" in content:
            if match := re.search(r'机器编号：(\S+)', content): invoice.machine_number = match.group(1)
            
        # --- 解析底部人员信息 ---
        elif "收款人" in content:
            # 同样可以解析复核和开票人，如果它们存在的话
            if match := re.search(r'收款人：(\S+)', content): invoice.payee = match.group(1)
            if match := re.search(r'复核：(\S+)', content): invoice.reviewer = match.group(1)
            if match := re.search(r'开票人：(\S+)', content): invoice.drawer = match.group(1)

        # --- 解析核心表格内容 ---
        elif block.get("block_label") == "table":
            html_content = block.get("block_content", "")
            
            # 购买方信息
            if buyer_match := re.search(r'名\s*称：(.*?)\s*纳税人识别号：(.*?)\s*地址电话', html_content, re.DOTALL):
                invoice.buyer.name = buyer_match.group(1).strip()
                invoice.buyer.tax_id = buyer_match.group(2).strip()

            # 销售方信息
            if seller_match := re.search(r'销售方.*?名\s*称：(.*?)\s*纳税人识别号：(.*?)\s*地址、电话：(.*?)\s*开户行及账号：(.*?)(?:備|</td>)', html_content, re.DOTALL):
                invoice.seller.name = seller_match.group(1).strip()
                invoice.seller.tax_id = seller_match.group(2).strip()
                invoice.seller.address_phone = seller_match.group(3).strip()
                invoice.seller.bank_account = seller_match.group(4).strip()
            
            # 价税合计
            if total_match := re.search(r'价税合计（大写）</td><td[^>]*>(.*?)（小写）.*?￥([\d.]+)', html_content, re.DOTALL):
                invoice.total_amount_in_words = total_match.group(1).strip()
                invoice.total_amount_in_figures = total_match.group(2).strip()

            # 表格行项目
            rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html_content, re.DOTALL)
            for row_html in rows:
                # 通过关键字判断是否为商品行
                if "货物或应税劳务、服务名称" in row_html and "数量" in row_html:
                    
                    # 1. 一次性提取出所有以空格分隔的原始数据字符串
                    names_str_match = re.search(r'服务名称(.*?)合\s*计', row_html, re.DOTALL)
                    models_str_match = re.search(r'规格型号\s*([^<]*)', row_html)
                    units_str_match = re.search(r'单位\s*([^<]*)', row_html)
                    quantities_str_match = re.search(r'数量\s*([\d\s.]+)', row_html)
                    unit_prices_str_match = re.search(r'单价\s*([\d\s.]+)', row_html)
                    amounts_str_match = re.search(r'金额\s*([\d\s.]+)', row_html)
                    tax_rates_str_match = re.search(r'税率\s*([^<]+)', row_html)
                    tax_amounts_str_match = re.search(r'税额\s*([^<]+)', row_html)

                    # 2. 检查所有必须字段是否都成功匹配，如果任一失败则跳过
                    if not all([names_str_match, quantities_str_match, unit_prices_str_match, 
                                amounts_str_match, tax_rates_str_match, tax_amounts_str_match]):
                        continue

                    # 3. 将原始数据字符串通过空格分割成列表
                    names = names_str_match.group(1).strip().split()

                    # 对规格型号和单位进行处理，如果无数据则为空列表
                    models_content = models_str_match.group(1).strip() if models_str_match else ""
                    models = models_content.split() if models_content else []

                    units_content = units_str_match.group(1).strip() if units_str_match else ""
                    units = units_content.split() if units_content else []

                    quantities = quantities_str_match.group(1).strip().split()
                    unit_prices = unit_prices_str_match.group(1).strip().split()
                    amounts = amounts_str_match.group(1).strip().split()
                    tax_rates = tax_rates_str_match.group(1).strip().split()
                    tax_amounts = tax_amounts_str_match.group(1).strip().split()

                    # 4. 以名称列表的长度为基准，遍历并创建多个LineItem对象
                    for i in range(len(names)):
                        item = LineItem()
                        item.name = names[i]
                        # 为了防止列表长度不一致导致程序崩溃，我们进行索引检查
                        item.model = models[i] if i < len(models) else None
                        item.unit = units[i] if i < len(units) else None
                        item.quantity = quantities[i] if i < len(quantities) else None
                        item.unit_price = unit_prices[i] if i < len(unit_prices) else None
                        item.amount = amounts[i] if i < len(amounts) else None
                        item.tax_rate = tax_rates[i] if i < len(tax_rates) else None
                        item.tax_amount = tax_amounts[i] if i < len(tax_amounts) else None
                        
                        invoice.line_items.append(item)
            
    return invoice

# ------------------- 主程序 -------------------

if __name__ == '__main__':
    # 假设您的JSON数据保存在名为 "invoice_data.json" 的文件中
    file_path = './tests/invoice_data.json'

    # 从文件中读取数据并进行解析
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            parsing_res_list = json.load(f)["parsing_res_list"]
        
        structured_invoice_data = parse_invoice_data(parsing_res_list)

        # 打印最终的结构化结果
        def dataclass_to_dict(obj):
            if isinstance(obj, (VatInvoiceData, PartyInfo, LineItem)):
                return {k: dataclass_to_dict(v) for k, v in obj.__dict__.items()}
            elif isinstance(obj, list):
                return [dataclass_to_dict(i) for i in obj]
            else:
                return obj

        print(json.dumps(dataclass_to_dict(structured_invoice_data), indent=4, ensure_ascii=False))

    except FileNotFoundError:
        print(f"错误: JSON文件未找到，请确保 '{file_path}' 文件存在于同一目录下。")
    except json.JSONDecodeError:
        print(f"错误: '{file_path}' 文件内容不是有效的JSON格式。")