
import pandas as pd
# df = pd.read_excel("D:\TEMP_TASK\EV48_整车测试问题统计_V1.2_07021752.xlsx",sheet_name="Bug",header=0)

# type_code_list = list(df["所属产品"].unique())
# for item in type_code_list:
#     newitem = item.lstrip('EV48_').rstrip('_Bug')
#     print(item)
    
def get_excel_uniq(tittle):
    df = pd.read_excel("D:\TEMP_TASK\EV48_整车测试问题统计_V1.2_07021752.xlsx",sheet_name="Bug",header=0)
    type_code_list = list(df[tittle].unique())
    for item in type_code_list:
        # newitem = item.lstrip('EV48_').rstrip('_Bug')
        print(item)
if __name__ == "__main__":
    get_excel_uniq("责任部门")
    # get_excel_uniq("问题类型")
    # get_excel_uniq("问题状态")
    # get_excel_uniq("问题级别")
    # get_excel_uniq("问题来源")
    # get_excel_uniq("问题处理人")
    # get_excel_uniq("问题提出人")
    # get_excel_uniq("问题解决人")