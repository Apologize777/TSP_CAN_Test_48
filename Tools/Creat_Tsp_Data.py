import os
import re
import cantools
import numpy as np
import pandas as pd 
import logging
from logging.handlers import QueueHandler
import queue

class Creat_Tsp_Data:
    def __init__(self, log_queue=None):
        self.database = None
        self.dbc_file = './dbc/ME11.dbc'
        self.company_xlsx = './paas_config/ME11企标数据协议对照表 - v1.1 - 20250427.xlsx'
        # self.gb_xlsx = 'D:\ME11\TBOX_web\ME11国标数据协议对照表V1.8_20250226.xlsx'
        self.interface_xlsx = './paas_config/协议配置项导出文档.xls'
        self.gb_xlsx = './paas_config/TSP_Test_GB_Config_Data_full.xlsx'
        self.tsp_data = './TSP_Test_Config_Data.xlsx'
        self.tsp_gb_data = './paas_config/TSP_Test_GB_Config_Data.xlsx'

        #add for logging
        self.log_queue = log_queue or queue.Queue()
        self._setup_logging()
    
    def _setup_logging(self):
        """配置日志系统"""
        self.logger = logging.getLogger('Creat_Tsp_Data')
        self.logger.setLevel(logging.DEBUG)
        
        # 清除现有处理器
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # 添加队列处理器
        if self.log_queue:
            queue_handler = QueueHandler(self.log_queue)
            queue_handler.setLevel(logging.DEBUG)
            self.logger.addHandler(queue_handler)
        
        # 重定向self.logger.info
        import sys
        sys.stdout = self.LoggerWriter(self.logger.info)
        sys.stderr = self.logger.error

    class LoggerWriter:
        def __init__(self, log_func):
            self.log_func = log_func
            self.buffer = ''
        
        def write(self, message):
            if message.strip():
                self.buffer += message
                if '\n' in self.buffer:
                    parts = self.buffer.split('\n')
                    for part in parts[:-1]:
                        if part.strip():
                            self.log_func(part.strip())
                    self.buffer = parts[-1]
        
        def flush(self):
            if self.buffer.strip():
                self.log_func(self.buffer.strip())
                self.buffer = ''
    # 加载DBC文件
    def load_dbc(self, dbc_file):
        """
        加载DBC文件
        
        :param dbc_file: 待加载的DBC文件的完整路径
        """
        self.database = cantools.db.load_file(dbc_file, encoding='gbk')

    def generate_can_message_boundary_value(self, msg_id:int, *args):
        """
      
        """
        msg_data = {}
        message = None
        self.logger.info(os.path.curdir)
        # 遍历所有报文，查找包含该信号的报文
        message = self.database.get_message_by_frame_id(msg_id)
        lst = []
        with open(f'./libraries/paas_config/signalsof {str(msg_id)}.txt','w', encoding = 'utf-8') as f:
            for signal in message.signals:
                self.logger.info(dir(signal))
                # f.write(f'{key}:signal.key' for key in signal.keys())
                dic ={
                    f'signal name: {signal.name},\
                         signal minimum: {signal.minimum}, signal maximum: {signal.maximum}, signal initial: {signal.initial},\
                             signal invalid: {signal.invalid},signal is_float: {signal.is_float}, signal choices: {signal.choices}, \
                                signal choice_to_number:{signal.choice_to_number}, signal conversion: {signal.conversion}'
                }
                lst.append(dic)
            
                f.write(f'{{[signal name: {signal.name},\
                         signal minimum: {signal.minimum}, signal maximum: {signal.maximum}, signal initial: {signal.initial},\
                             signal invalid: {signal.invalid},signal is_float: {signal.is_float}, signal choices: {signal.choices}, \
                                signal choice_to_number:{signal.choice_to_number}, signal conversion: {signal.conversion}]}}\n')
           
    def generate_can_signal_attr(self, tsp_config_file):
        """
        "D:\git_src\Gecko\AutomationTest\ME11_Full\libraries\paas_config\paas_config.xlsx"
        generate service msg test data as excel file
        """
        msg_data = {}
        message = None
        self.logger.info(f'current work folder:{os.path.curdir}')
        #get all message of dbc
        # message = self.database.get_message_by_frame_id(msg_id)
        '''signal name FCM_ABALevel, signal conversion: NamedSignalConversion(scale=1, offset=0, choices={7: 'reversed', 6: 'reversed', 5: 'reversed', 4: 'reversed', 3: 'level 3', 2: 'level 2', 1: 'level 1', 0: 'level 0'}, is_float=False), \
            signal minimum: 0, signal maximum: 7, signal is_float: False, signal choices: OrderedDict([(7, 'reversed'), (6, 'reversed'), (5, 'reversed'), (4, 'reversed'), (3, 'level 3'), (2, 'level 2'), (1, 'level 1'), (0, 'level 0')]), \
                signal choice_to_number:<bound method Signal.choice_to_number of signal('FCM_ABALevel', 311, 3, 'big_endian', False, 0, 1, 0, 0, 7, 'None', False, None, {7: 'reversed', 6: 'reversed', 5: 'reversed', 4: 'reversed', 3: 'level 3', 2: 'level 2', 1: 'level 1', 0: 'level 0'}, 0, {None: 'ABA level to the ESP HBA'})>, signal is_signed:False
        '''
        sig_data_not_fufilled = []
        sig_value_tpye_map = []
        sig_value_resolution_map = []
        min_value_map = []	
        max_value_map = []	
        unit_lst = []
        typical_value_map = []
        invalid_value_map = []
        #creat df of each signal
        # usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID"]		
        df = pd.read_excel(tsp_config_file,sheet_name='Sheet1', header= 0)
        # def gen_msg(message):
        #     for msg in message:
        #         yield msg
        # messages = gen_msg(self.database.messages)
        pattern = r"'big_endian', False, (.*?), False"  #'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
        for i in df.index:
            flag = False
            sig_name = df.at[i,"信号名称"]
            if not (type(df.at[i,"信号名称"]) is str):
                unit_lst.append(None)
                sig_value_tpye_map.append(None)
                sig_value_resolution_map.append(None)
                min_value_map.append(None)
                max_value_map.append(None)
                sig_data_not_fufilled.append(i)
                continue
            sig_name = sig_name.strip() 
            if not self.is_data_item_one_signal_only(sig_name):  #组合数据项置空
                unit_lst.append(None)
                sig_value_tpye_map.append(None)
                sig_value_resolution_map.append(None)
                min_value_map.append(None)
                max_value_map.append(None)
                sig_data_not_fufilled.append(i)
                continue
            # sig_company_needs = df.at[i,"企标要求"].strip() 
            # sig_company_needs = sig_company_needs.replace("，",",").replace("：",":").replace("；",",").replace("\n","")
            # df.at[i,"企标要求"] = sig_company_needs
            # sig_frame_id = int(df.at[i,"CAN_ID"],16) # STR'0xAB' to INT 0xAB
            # message = self.database.get_message_by_frame_id(sig_frame_id)
            # message = self.database.get_node_by_name(sig_name)
            for msg in self.database.messages:
                if sig_name in msg.signal_tree:
                    message = msg
                    break
            if not message:
                # self.logger.info(f"信号名{signal_name}未找到")
                raise Exception("信号名未找到")
            for signal in message.signals:
                if not signal.name == sig_name:
                    continue
                unit_lst.append(signal.unit)
                # self.logger.info(signal.name)
                if signal.choice_to_number:
                    resolution = re.search(pattern,str(signal.choice_to_number)).group(0).split(",")[3].strip()#'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
                    minimum = re.search(pattern,str(signal.choice_to_number)).group(0).split(",")[5].strip()#'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
                    maximum = re.search(pattern,str(signal.choice_to_number)).group(0).split(",")[6].strip()#'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
                    # value_type = 'bool','float','other', 'enum'  
                    if '.' in resolution:
                        value_type = 'float'    
                    elif resolution == '1' and maximum == '1':
                        value_type = 'bool'    
                    elif resolution == '1' and int(maximum) > 1 and int(maximum) < 32:
                        value_type = 'enum'    
                    else:
                        value_type = 'int'    
                    sig_value_tpye_map.append(value_type)
                    sig_value_resolution_map.append(resolution)
                    min_value_map.append(minimum)
                    max_value_map.append(maximum)
                else:
                    sig_value_tpye_map.append('NULL')
                    sig_value_resolution_map.append('NULL')
                    min_value_map.append('NULL')
                    max_value_map.append('NULL')
                    raise Warning(f'NO signal.choice_to_number attribute in signal {sig_name}, please check!')
                flag = True
            if not flag:
                unit_lst.append(None)
                sig_value_tpye_map.append(None)
                sig_value_resolution_map.append(None)
                min_value_map.append(None)
                max_value_map.append(None)
                sig_data_not_fufilled.append(i)
        if len(sig_data_not_fufilled) > 0:
            with open('./signals_not_fufilled.txt','w', encoding = 'utf-8') as f:
                for k in sig_data_not_fufilled:
                    # self.logger.info (f'信号名称:{df.at[k,"信号名称"]}, not fullfilled, please check manually')
                    f.write(f'信号名称:{df.at[k,"信号名称"]}, not fullfilled please check manually\n')
            self.logger.warning(f'signals that not fullfilled have been saved to file: signals_not_fufilled.txt, please check manually!')
        #creat new df 
        new_df = pd.DataFrame(index=df.index)
        new_df['value_tpye'] = sig_value_tpye_map
        new_df['resolution'] = sig_value_resolution_map
        new_df['min_value'] = min_value_map
        new_df['max_value'] = max_value_map
        new_df['unit'] = unit_lst
        temp_df = pd.concat([df, new_df], axis=1)
        temp_df.to_excel(self.tsp_gb_data, index=False)  # index=False 表示不写入行索引
        
    def add_unit (self):
        """add unit tittle
        """
        df = pd.read_excel("../paas_config/paas_config_data_enmu_prased.xlsx",header= 0)
        df = df.replace(np.nan, None) #treat nan as None

        prased_lst = []
        unit_lst = []
        for row in df.itertuples():
            flag = False
            enum_data = row.企标要求
            sig_name = row.信号名称
            value_tpye = row.value_tpye
            value_code = row.数据项编码
            CAN_ID = row.CAN_ID
            sig_frame_id = int(CAN_ID,16) # STR'0xAB' to INT 0xAB
            message = self.database.get_message_by_frame_id(sig_frame_id)
            for signal in message.signals:
                if signal.name == sig_name:
                    unit_lst.append(signal.unit)
                    flag = True
                else:
                    continue
            if not flag:
                unit_lst.append(None)
        loc =  10
        df.insert(loc = loc, column='unit', value=unit_lst)
        df.to_excel("../paas_config/paas_config_data_all.xlsx", index=False)  # index=False 表示不写入行索引
        
    def prase_excel_company_data(self):
        """prase 企标数据
        """
        company_usecols = ["企标名称", "CAN_ID","信号名称","企标要求"]
        interface_usecols = ["数据项名称","数据项编码","数据项类型名称","数据项类型编码"]
        interface_usecols_ = ["数据项编码","数据项类型名称","数据项类型编码"]
        tsp_data_usecols = ["企标名称","数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID","value_tpye","resolution","min_value","max_value","unit","企标要求"]
        df = pd.read_excel(self.company_xlsx,sheet_name="企标上报",usecols= company_usecols, header= 1)
        # 1. 拆分列（按 '/' 分割，并展开为多行）
        df['信号名称'] = df['信号名称'].str.split('/')
        # 2. 使用 explode() 将列表拆分为多行（保留其他列）
        df = df.explode('信号名称').reset_index(drop=True)
        df['信号名称'] = df['信号名称'].str.strip()
        df["CAN_ID"] = df["CAN_ID"].ffill()
        df = df.dropna(how='any', subset='信号名称')
        df = df.replace(np.nan, None) #treat nan as None
        df_interface = pd.read_excel(self.interface_xlsx,sheet_name="Sheet1",usecols= interface_usecols, header = 0)
        df_interface = df_interface.replace(np.nan, None) #treat nan as None
        new_df = pd.merge(df, df_interface, left_on='企标名称', right_on='数据项名称',  how='left')
        new_df = new_df[(company_usecols + interface_usecols_)]
        new_df.to_excel(self.tsp_data, index=False)  # index=False 表示不写入行索引
        
         
    def prase_excel_gb_data(self):
        """prase 国标数据
        """
        gb_usecols = ["数据项名称", "CANID","信号名称","GB要求"]
        interface_usecols = ["数据项名称","数据项编码","数据项类型名称","数据项类型编码"]
        # interface_usecols_ = ["数据项编码","数据项类型名称","数据项类型编码"]
        tsp_data_usecols = ["企标名称","数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID","value_tpye","resolution","min_value","max_value","unit","企标要求"]
        df = pd.read_excel(self.gb_xlsx,sheet_name="国标数据协议对照表（CAN信号类）2",usecols= gb_usecols, header= 0)
        # 1. 拆分列（按 '/' 分割，并展开为多行）
        # df['信号名称'] = df['信号名称'].str.split('/')
        # 2. 使用 explode() 将列表拆分为多行（保留其他列）
        # df = df.explode('信号名称').reset_index(drop=True)
        # df['信号名称'] = df['信号名称'].str.strip()
        # df["CAN_ID"] = df["CAN_ID"].ffill()
        df = df.dropna(how='any', subset='数据项名称')
        df = df.replace(np.nan, None) #treat nan as None
        df_interface = pd.read_excel(self.interface_xlsx,sheet_name="Sheet1",usecols= interface_usecols, header = 0)
        df_interface = df_interface.replace(np.nan, None) #treat nan as None
        new_df = pd.merge(df, df_interface, left_on='数据项名称', right_on='数据项名称',  how='left')
        # new_df = new_df[(gb_usecols + interface_usecols_)]
        new_df.to_excel(self.tsp_gb_data, index=False)  # index=False 表示不写入行索引
        
    def update_table2_from_table1(self,table1_path, table2_path, output_path):
        # 读取两个表格
        df1 = pd.read_excel(table1_path)  # 表1：B,C两列
        df2 = pd.read_excel(table2_path)  # 表2：B,C,D,E...多列
        
        # 创建B列到C列的映射字典（从表1）
        b_to_c_map = dict(zip(df1['数据项名称'], df1['数据项编码']))
        
        # 更新表2的C列
        df2['数据项编码'] = df2['数据项名称'].map(b_to_c_map).fillna(df2['数据项编码'])
        
        # 保存更新后的表2
        df2.to_excel(output_path, index=False)
        print(f"更新后的表格已保存到: {output_path}")

    
     
    
    def is_data_item_one_signal_only(self,str):
        if '\/' in str or '\\' in str or re.match('^[0-9].*', str):
            return False
        else :
            return True
    def main(self):
        self.load_dbc(self.dbc_file)
        # self.prase_excel_gb_data()
        self.generate_can_signal_attr(self.gb_xlsx)
if __name__ == "__main__":
    d = Creat_Tsp_Data() 
    # 替换为你的实际文件路径
    table1_path = "D:\ME11\TBOX_web\协议解析数据项汇总表.xlsx"
    table2_path = "D:\git_src\TSP_CAN_Test\paas_config\TSP_Test_GB_Config_Data_full.xlsx"
    output_path = "D:\git_src\TSP_CAN_Test\paas_config\TSP_Test_GB_Config_Data_full_renew.xlsx"
    d.update_table2_from_table1(table1_path, table2_path, output_path)
    # 使用示例
      
    
    


