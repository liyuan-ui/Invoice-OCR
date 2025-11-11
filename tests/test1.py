from paddleocr import PaddleOCR

pipeline = PaddleOCR(paddlex_config="./PaddleOCR.yaml")

result = pipeline.predict(input="./uploads/imgs/20250924_131323_air_tickets.png")

for res in result:
    print(res)  # 打印识别结果