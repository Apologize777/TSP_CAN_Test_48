
import os
import re
import pandas as pd
# df = pd.read_excel("D:\TEMP_TASK\EV48_整车测试问题统计_V1.2_07021752.xlsx",sheet_name="Bug",header=0)

# type_code_list = list(df["所属产品"].unique())
# for item in type_code_list:
#     newitem = item.lstrip('EV48_').rstrip('_Bug')
#     print(item)
class Get_Dataitem:   
    def __init__(self):
        self.file_path = "C:\\Users\\zjiam\\TSP_CAN_GB_Test_Result\\TSP_CAN_Test_Result_2025_11_12_1341 - 副本.xlsx"
        
    def get_excel_uniq(self,tittle):
        df = pd.read_excel("D:\TEMP_TASK\EV48_整车测试问题统计_V1.2_07021752.xlsx",sheet_name="Bug",header=0)
        type_code_list = list(df[tittle].unique())
        for item in type_code_list:
            # newitem = item.lstrip('EV48_').rstrip('_Bug')
            print(item)
    import pandas as pd
    import re
    from openpyxl import load_workbook

    def process_failed_dataitems(self):
        """
        处理失败数据项并生成汇总报告
        
        Parameters:
        self.file_path (str): Excel文件路径
        """
        
        try:
            # 读取Excel文件，获取所有sheet名称
            excel_file = pd.ExcelFile(self.file_path)
            all_sheet_names = excel_file.sheet_names
            print(f"找到以下sheet: {all_sheet_names}")
            
            # 1. 读取Summary sheet中的New Fail DataItem字段（所有行）
            print("\n1. 读取Summary sheet中的失败数据项...")
            summary_df = pd.read_excel(self.file_path, sheet_name='Summary')
            
            if 'New Fail DataItem' not in summary_df.columns:
                print("❌ Summary sheet中未找到'New Fail DataItem'字段")
                return None
            
            # 获取所有行的New Fail DataItem内容
            fail_dataitems_list = []
            for idx, row in summary_df.iterrows():
                fail_dataitem = row['New Fail DataItem']
                if not pd.isna(fail_dataitem) and str(fail_dataitem).strip():
                    fail_dataitems_list.append(str(fail_dataitem).strip())
                    print(f"  第{idx+1}行: {fail_dataitem}")
            
            if not fail_dataitems_list:
                print("❌ New Fail DataItem字段所有行都为空")
                return None
            
            print(f"共找到 {len(fail_dataitems_list)} 行包含失败数据项")
            
            # 2. 从所有行中分割数据项，提取(1)、(2)等编号的内容
            print("\n2. 分割所有行的失败数据项...")
            target_dataitems = set()  # 使用set去重
            
            for i, dataitem_str in enumerate(fail_dataitems_list):
                # 改进的正则表达式，专门匹配你的格式：(数字)内容;
                pattern = r'\((\d+)\)([^;]+)[;]?'
                matches = re.findall(pattern, dataitem_str)
                
                if matches:
                    print(f"  第{i+1}行提取到 {len(matches)} 个数据项:")
                    for match in matches:
                        item_number = match[0]
                        item_content = match[1].strip(' ;，,.')
                        target_dataitems.add(item_content)
                        print(f"    - ({item_number}){item_content}")
                else:
                    print(f"  第{i+1}行未找到(数字)格式的数据项")
            
            if not target_dataitems:
                print("❌ 未成功提取到任何数据项")
                return None
            
            target_dataitems = list(target_dataitems)
            print(f"共提取到 {len(target_dataitems)} 个唯一的目标数据项")
            print(f"目标数据项列表:")
            for i, item in enumerate(target_dataitems, 1):
                print(f"  {i}. {item}")
            
            # 3. 筛选目标sheet (round_X 和 combined_Y)
            print("\n3. 筛选目标sheet...")
            target_sheets = []
            round_pattern = r'^round_(\d+)$'
            combined_pattern = r'^combined_(\d+)$'
            
            for sheet_name in all_sheet_names:
                if re.match(round_pattern, sheet_name) or re.match(combined_pattern, sheet_name):
                    target_sheets.append(sheet_name)
            
            print(f"找到目标sheet: {target_sheets}")
            
            if not target_sheets:
                print("❌ 未找到任何round_X或combined_Y格式的sheet")
                return None
            
            # 4. 获取round_1的header作为模板
            print("\n4. 获取round_1的header模板...")
            round_1_header = None
            round_1_df_sample = None
            if 'round_1' in all_sheet_names:
                round_1_df = pd.read_excel(self.file_path, sheet_name='round_1')
                round_1_header = round_1_df.columns.tolist()
                round_1_df_sample = round_1_df.head(1)  # 获取一行样本数据用于显示结构
                print(f"round_1的header: {round_1_header}")
                print(f"round_1的数据结构示例:")
                print(round_1_df_sample.iloc[0].to_dict())
            else:
                # 如果没有round_1，使用第一个round_X或combined_Y的header
                for sheet_name in target_sheets:
                    if sheet_name.startswith('round_') or sheet_name.startswith('combined_'):
                        template_df = pd.read_excel(self.file_path, sheet_name=sheet_name)
                        round_1_header = template_df.columns.tolist()
                        round_1_df_sample = template_df.head(1)
                        print(f"使用{sheet_name}的header: {round_1_header}")
                        print(f"{sheet_name}的数据结构示例:")
                        print(round_1_df_sample.iloc[0].to_dict())
                        break
            
            if round_1_header is None:
                print("❌ 无法获取header模板")
                return None
            
            # 5. 遍历目标sheet，查找匹配的数据项的所有行内容
            print("\n5. 在目标sheet中查找匹配的数据项的所有行内容...")
            all_matching_rows = []
            
            for sheet_name in target_sheets:
                print(f"  处理sheet: {sheet_name}")
                
                try:
                    df = pd.read_excel(self.file_path, sheet_name=sheet_name)
                    
                    if '数据项名称' not in df.columns:
                        print(f"    ⚠️  {sheet_name}中未找到'数据项名称'字段，跳过")
                        continue
                    
                    # 查找严格匹配的数据项 - 获取所有匹配的完整行
                    matching_rows = df[df['数据项名称'].isin(target_dataitems)].copy()
                    
                    if not matching_rows.empty:
                        print(f"    ✅ 找到 {len(matching_rows)} 条匹配记录")
                        
                        # 显示匹配的详细信息
                        matched_items = matching_rows['数据项名称'].unique()
                        print(f"    匹配的数据项: {list(matched_items)}")
                        
                        # 显示匹配行的示例内容
                        print(f"    匹配行示例（第一行）:")
                        sample_row = matching_rows.iloc[0]
                        for col in sample_row.index:
                            print(f"      {col}: {sample_row[col]}")
                        
                        # 添加来源sheet信息
                        matching_rows['来源Sheet'] = sheet_name
                        all_matching_rows.append(matching_rows)
                    else:
                        print(f"    ❌ 未找到匹配记录")
                        
                except Exception as e:
                    print(f"    ⚠️  处理{sheet_name}时出错: {str(e)}")
                    continue
            
            # 6. 合并所有匹配的行
            print("\n6. 合并匹配的记录...")
            if all_matching_rows:
                combined_df = pd.concat(all_matching_rows, ignore_index=True)
                
                print(f"合并前总记录数: {len(combined_df)}")
                
                # 确保使用round_1的header顺序
                current_columns = combined_df.columns.tolist()
                
                # 处理列顺序：先按round_1_header排序，然后添加其他列，最后是来源Sheet
                if '来源Sheet' in current_columns:
                    current_columns.remove('来源Sheet')
                
                # 重新排列列的顺序
                final_columns = []
                # 首先添加round_1_header中存在的列
                for col in round_1_header:
                    if col in current_columns:
                        final_columns.append(col)
                        current_columns.remove(col)
                
                # 然后添加其他不在round_1_header中的列（除了来源Sheet）
                final_columns.extend(current_columns)
                
                # 确保来源Sheet在最后
                if '来源Sheet' in combined_df.columns:
                    final_columns.append('来源Sheet')
                
                combined_df = combined_df[final_columns].sort_values(by=["数据项名称","来源Sheet"])
                
                print(f"共合并 {len(combined_df)} 条完整记录")
                print(f"最终输出的列: {final_columns}")
                
                # 7. 写入新的sheet
                print("\n7. 写入新sheet 'failed_summary'...")
                # 先读取现有文件
                # book = load_workbook(self.file_path)
                with pd.ExcelWriter(self.file_path, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                    # writer.book = book
                    # 如果failed_summary已存在，删除它
                    # if 'failed_summary' in writer.book.sheetnames:
                    #     del writer.book['failed_summary']
                    combined_df.to_excel(writer, sheet_name='failed_summary', index=False)
                
                print("✅ 完成！结果已保存到 'failed_summary' sheet")
                
                # 显示统计信息
                print(f"\n📊 统计信息:")
                print(f"   处理的Summary行数: {len(fail_dataitems_list)}")
                print(f"   提取的唯一数据项数量: {len(target_dataitems)}")
                print(f"   处理的sheet数量: {len(target_sheets)}")
                print(f"   找到的匹配记录总数: {len(combined_df)}")
                print(f"   来源sheet分布:")
                source_counts = combined_df['来源Sheet'].value_counts()
                for source, count in source_counts.items():
                    print(f"     - {source}: {count} 条记录")
                
                # 显示数据项匹配统计
                print(f"   数据项匹配统计:")
                item_counts = combined_df['数据项名称'].value_counts()
                for item, count in item_counts.items():
                    print(f"     - {item}: {count} 条记录")
                
                # 显示未找到的数据项
                found_items = set(combined_df['数据项名称'].unique())
                not_found_items = set(target_dataitems) - found_items
                if not_found_items:
                    print(f"   未找到的数据项 ({len(not_found_items)} 个):")
                    for item in not_found_items:
                        print(f"     - {item}")
                
                # 显示结果预览
                print(f"\n🔍 结果预览 (前5行):")
                preview_columns = ['数据项名称', '来源Sheet'] + [col for col in combined_df.columns if col not in ['数据项名称', '来源Sheet']][:3]
                print(combined_df[preview_columns].head())
                
                return combined_df
            else:
                print("❌ 在所有目标sheet中均未找到匹配的记录")
                return None
                
        except Exception as e:
            print(f"❌ 处理文件时出错: {str(e)}")
            import traceback
            print(f"详细错误信息: {traceback.format_exc()}")
            return None

    def simple_filter_excel(self, target_dataitem):
        """
        简单筛选Excel文件中特定数据项的行
        
        Parameters:
        self.file_path (str): Excel文件路径
        target_dataitem (str): 目标数据项名称
        """
        
        
        excel_file = pd.ExcelFile(self.file_path)
        all_sheet_names = excel_file.sheet_names
        # 3. 筛选目标sheet (round_X 和 combined_Y)
        print("\n3. 筛选目标sheet...")
        target_sheets = []
        round_pattern = r'^round_(\d+)$'
        combined_pattern = r'^combined_(\d+)$'
        
        for sheet_name in all_sheet_names:
            if re.match(round_pattern, sheet_name) or re.match(combined_pattern, sheet_name):
                target_sheets.append(sheet_name)
        
        print(f"找到目标sheet: {target_sheets}")
        
        if not target_sheets:
            print("❌ 未找到任何round_X或combined_Y格式的sheet")
            return None
        
        # 4. 获取round_1的header作为模板
        print("\n4. 获取round_1的header模板...")
        round_1_header = None
        round_1_df_sample = None
        if 'round_1' in all_sheet_names:
            round_1_df = pd.read_excel(self.file_path, sheet_name='round_1')
            round_1_header = round_1_df.columns.tolist()
            round_1_df_sample = round_1_df.head(1)  # 获取一行样本数据用于显示结构
            print(f"round_1的header: {round_1_header}")
            print(f"round_1的数据结构示例:")
            print(round_1_df_sample.iloc[0].to_dict())
        
        
        if round_1_header is None:
            print("❌ 无法获取header模板")
            return None
        
        # 5. 遍历目标sheet，查找匹配的数据项的所有行内容
        print("\n5. 在目标sheet中查找匹配的数据项的所有行内容...")
        all_matching_rows = []
        
        for sheet_name in target_sheets:
            print(f"  处理sheet: {sheet_name}")
            try:
                df = pd.read_excel(self.file_path, sheet_name=sheet_name)
                
                if '数据项名称' not in df.columns:
                    print(f"    ⚠️  {sheet_name}中未找到'数据项名称'字段，跳过")
                    continue
                
                # 查找严格匹配的数据项 - 获取所有匹配的完整行
                matching_rows = df[df['数据项名称'].isin(target_dataitem)].copy()
                
                if not matching_rows.empty:
                    print(f"    ✅ 找到 {len(matching_rows)} 条匹配记录")
                    
                    # 显示匹配的详细信息
                    matched_items = matching_rows['数据项名称'].unique()
                    print(f"    匹配的数据项: {list(matched_items)}")
                    
                    # 显示匹配行的示例内容
                    print(f"    匹配行示例（第一行）:")
                    sample_row = matching_rows.iloc[0]
                    for col in sample_row.index:
                        print(f"      {col}: {sample_row[col]}")
                    
                    # 添加来源sheet信息
                    matching_rows['来源Sheet'] = sheet_name
                    all_matching_rows.append(matching_rows)
                else:
                    print(f"    ❌ 未找到匹配记录")
                    
            except Exception as e:
                print(f"    ⚠️  处理{sheet_name}时出错: {str(e)}")
                continue
        
        # 6. 合并所有匹配的行
        print("\n6. 合并匹配的记录...")
        if all_matching_rows:
            combined_df = pd.concat(all_matching_rows, ignore_index=True)
            
            print(f"合并前总记录数: {len(combined_df)}")
            
            # 确保使用round_1的header顺序
            current_columns = combined_df.columns.tolist()
            
            # 处理列顺序：先按round_1_header排序，然后添加其他列，最后是来源Sheet
            if '来源Sheet' in current_columns:
                current_columns.remove('来源Sheet')
            
            # 重新排列列的顺序
            final_columns = []
            # 首先添加round_1_header中存在的列
            for col in round_1_header:
                if col in current_columns:
                    final_columns.append(col)
                    current_columns.remove(col)
            
            # 然后添加其他不在round_1_header中的列（除了来源Sheet）
            final_columns.extend(current_columns)
            for _ in ["value_tpye", "resolution", "min_value", "max_value", "unit","数据项编码","数据项类型编码"]:
                if _ in final_columns:
                    final_columns.remove(_)
            # 确保来源Sheet在最后
            if '来源Sheet' in combined_df.columns:
                final_columns.append('来源Sheet')
            
            combined_df = combined_df[final_columns].sort_values(by=["数据项名称","来源Sheet"])
            
            print(f"共合并 {len(combined_df)} 条完整记录")
            print(f"最终输出的列: {final_columns}")
            
            # 7. 写入新的workfile
            print("\n7. 写入新sheet 'failed_summary'...")
            # 先读取现有文件
            # book = load_workbook(self.file_path)
            tempfile = self.file_path.replace(".xlsx","_temp.xlsx")
            if not os.path.exists(tempfile):
                df_empty= pd.DataFrame()
                df_empty.to_excel(tempfile, index=False)
                
            with pd.ExcelWriter(tempfile, mode='a', engine='openpyxl', if_sheet_exists='replace') as writer:
                # writer.book = book
                # 如果failed_summary已存在，删除它
                # if 'failed_summary' in writer.book.sheetnames:
                #     del writer.book['failed_summary']
                combined_df.to_excel(writer, sheet_name=f'filtered_', index=False)
            
            print(f"✅ 完成！结果已保存到 filtered_{target_dataitem} sheet")
            os.startfile(tempfile)
            
           
        else:
            print("❌ 在所有目标sheet中均未找到匹配的记录")
            return None  


# 使用示例
if __name__ == "__main__":
    processor = Get_Dataitem()
    # result = processor.process_failed_dataitems()
    result = processor.simple_filter_excel(["充电状态"])
    
    
# # 使用示例
# # simple_filter_excel("data.xlsx", "目标数据项名称")
# if __name__ == "__main__":
#     simple_filter_excel("责任部门")
#     # get_excel_uniq("问题类型")
#     # get_excel_uniq("问题状态")
#     # get_excel_uniq("问题级别")
#     # get_excel_uniq("问题来源")
#     # get_excel_uniq("问题处理人")
#     # get_excel_uniq("问题提出人")
#     # get_excel_uniq("问题解决人")