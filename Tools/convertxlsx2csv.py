import pandas as pd
import os

def xlsx_to_csv(xlsx_file, csv_file=None):
    if csv_file is None:
        csv_file = os.path.splitext(xlsx_file)[0] + '.csv'
    
    # 读取 Excel 文件
    df = pd.read_excel(xlsx_file)
    
    # 保存为 CSV
    df.to_csv(csv_file, index=False, encoding='utf-8-sig')
    print(f"转换完成: {xlsx_file} -> {csv_file}")

for file in os.listdir('paas_config'):
    if file.endswith('.xlsx'):
        xlsx_to_csv(os.path.join('paas_config', file))