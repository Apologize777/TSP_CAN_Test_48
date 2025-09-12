import json
import subprocess
import numpy as np
import pandas as pd
import uiautomator2 as u2
import os
root_dir = os.path.join(os.path.dirname(__file__), '../')
from difflib import Differ 

def get_uniq():
    usecols = ["一级功能点","是否为功能点","Automation Test Covered","Set as SMOKE Automation Test"]		
    df = pd.read_excel("D:\ME11\ME11_Auto-Test_Dev_Plan.xlsx", sheet_name="Sheet1", usecols= usecols, header= 1)
    df = df.drop(df[df['是否为功能点'] != "功能点"].index)
    unique_values = df['一级功能点'].unique()
    print (unique_values)

def prase_excel_company_data(fileA):
    """prase 企标数据
    """
    df = pd.read_excel("fileA",sheet_name="企标上报",usecols= 'C,D,E,F,G,H', header= 1)
    # 1. 拆分列（按 '/' 分割，并展开为多行）
    df['信号名称'] = df['信号名称'].str.split('/')
    # 2. 使用 explode() 将列表拆分为多行（保留其他列）
    df = df.explode('信号名称').reset_index(drop=True)
    df['信号名称'] = df['信号名称'].str.strip()
    df["CAN_ID"] = df["CAN_ID"].ffill()
    df=df.dropna(how='any', subset='信号名称')
    df.to_excel("../libraries/paas_config/company_standard_output_enmu.xlsx", index=False)  # index=False 表示不写入行索引

def creat_enmu_dictionary ():
    """prase 企标数据
    """
    df = pd.read_excel("../libraries/paas_config/paas_config_data_enmu_prased.xlsx",header= 0)
    df = df.replace(np.nan, None) #treat nan as None

    prased_lst = []
    not_prased_lst = []
    for row in df.itertuples():
        enum_data = row.企标要求
        sig_name = row.信号名称
        value_tpye = row.value_tpye
        value_code = row.数据项编码
        # 
        if value_tpye in ['enum','bool']:
            dic = creat_dic(enum_data)
            prased_lst.append(dic)
    with open("prased_dic.txt",'w') as f:
        for item  in prased_lst:
            js=json.dumps(item,ensure_ascii = False)
            f.write(js)
    # pass_df = pd.read_excel("../libraries/paas_config/paas_config_data.xlsx",header= 0)
    # df = df[["信号名称","企标要求"]]
    # new_df = pd.merge(pass_df, df,  on='信号名称', how='left')
    # new_df = new_df.drop_duplicates()
    # new_df.to_excel("../libraries/paas_config/paas_config_data_enmu_prased.xlsx", index=False)  # index=False 表示不写入行索引

def creat_dic(input_str)->dict:
    # 分割键值对
    if not input_str:
        return None
    input_str = input_str.rstrip(',')
    pairs = input_str.split(',')

    result_dict = {}

    for pair in pairs:
        key_part, value = pair.split(':')
        value = value.strip(',').strip()
        # 处理范围键（如 0x5~0x7）
        if '~' in key_part:
            start_hex, end_hex = key_part.split('~')
            start = int(start_hex, 16)
            end = int(end_hex, 16)
            
            for num in range(start, end + 1):
                hex_key = f"0x{num:X}"
                result_dict[hex_key] = value
        else:
            result_dict[key_part] = value

    print("生成的字典:")
    print(result_dict)
    return result_dict
    
def cat_sig_data():
    usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称"]		
    df = pd.read_excel("D:\git_src\Gecko\AutomationTest\ME11_Full\libraries\paas_config\paas_config_data_all.xlsx",header= 0)
    df2 = pd.read_excel("D:\git_src\Gecko\AutomationTest\ME11_Full\libraries\paas_config\company_standard_output_enum.xlsx",usecols= ["信号名称"], header= 0)
    df2.dropna(axis=0, how='any', subset='信号名称', inplace=True)
    df2.drop_duplicates(subset='信号名称', inplace=True)

    # # 将df2的"信号名称"设为索引
    # df2_indexed = df2.set_index('信号名称')

    # # 将df1按照df2的顺序重新索引
    # result = df.set_index('信号名称').reindex(df2['信号名称']).reset_index
    new_df = pd.merge(df, df2, how='right')
    new_df.to_excel("../libraries/paas_config/paas_config_data_all_squenced.xlsx", index=False)  # index=False 表示不写入行索引


def diff_columns():
    usecols = ["信号名称"]		
    df1 = pd.read_excel("./libraries/paas_config/company_standard_output.xlsx",usecols= usecols, header= 0)
    df2 = pd.read_excel("./libraries/paas_config/paas_config.xlsx",usecols= usecols, header= 0)
    diff1 = set(df1["信号名称"]) -set(df2["信号名称"])
    diff2 = set(df2["信号名称"]) -set(df1["信号名称"])
    print (f'company uniq: {diff1}')                                    
    print (f'config uniq: {diff2}')                                    

def  reset_index():
    df = pd.read_excel('../libraries/can/test_result/paas_CAN_Test_result_all.xlsx',header= 0,sheet_name='combined')
    df.reset_index(inplace=True,drop=True)
    df.to_excel('../libraries/can/test_result/paas_CAN_Test_result_all_reindex.xlsx', index=False)  # index=False 表示不写入行索引

def compare_two_strings(str1, str2):
    # d = Differ()
    if str1 == str2:
        return True
    # diff = list(d.compare(str1, str2))
    return False
def main():
    # get_uniq()
    prase_excel_company_data("./paas_config/ME11企标数据协议对照表 - v1.1 - 20250427.xlsx")
    # creat_enmu_dictionary()
    # cat_sig_data()
    # diff_columns()
    # reset_index()
    pass
if  __name__ == "__main__":
    print(compare_two_strings("无警告（初始值）", "无警告（初始值 ）"))