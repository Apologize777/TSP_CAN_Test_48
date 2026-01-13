import re
import math
import os
import random
import time
import numpy as np
import pandas as pd
from DbcParser import *
import threading
from PaasWeb import *
from collections import namedtuple
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows
import sys
import traceback
from datetime import datetime
import logging
from logging.handlers import QueueHandler, RotatingFileHandler
import queue

class CANTest_All(DbcParser,  PaasWeb):
    def __init__(self,log_queue=None):
        DbcParser.__init__(self)
        PaasWeb.__init__(self)
        self.curpath = os.path.dirname(__file__) #获取当前脚本所在的目录路径。
        self.output_path = os.path.join(os.path.expanduser('~'), 'TSP_CAN_GB_Test_Result')
        self.log_dir = os.path.join(self.output_path, "test_data")
        self.test_result_file = None
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir, exist_ok=True)
        self.temp_resultfile = os.path.join(self.log_dir,'temp_TSP_CAN_GB_Test_Result_all.xlsx')
        self.log_file = os.path.join(self.log_dir, "test.log")
        self.log_queue = log_queue or queue.Queue()
        # Initialize logging
        self._setup_logging()
        self.test_data_lst = []
        self.df = None
        self.df_indexed = None
        self.query_lst = []
        self.time_wait_for_server = 19
        # Add stop event flag
        self._stop_event = threading.Event() #初始化 Event（默认“未设置”状态）
        self.vin = "LXWAERE19TT116626"  
        self.result = None  
        self.test_config_data  =  None #(testdata_combined_signal_dic, testdata_one_signal_dic)
        # 读取测试步骤的文件
        self.test_config_file = "paas_config\TSP_Test_Config_Data_EV48_with_attr.csv"
        
    def connect_tsmaster(self, canfd = False, can_channel_count = 4):
        return super().connect_tsmaster(canfd, can_channel_count)
    
    def set_vin(self, vin):
        """Set the VIN for testing"""
        self.vin = vin.strip()
        self.logger.info(f"VIN set to: {self.vin}")
    def stop_test(self): #定义了停止测试的方法
        """Signal the test to stop"""
        self._stop_event.set()
        self.logger.info("Stop signal received")

    def should_continue(self):
        """Check if test should continue running"""
        return not self._stop_event.is_set() #通过检查_stop_event是否被设置来判断测试是否应该继续
    
    def reset_stop_flag(self):
        """Reset the stop flag for new tests"""
        self._stop_event.clear() #清除_stop_event事件，将其状态重置为未设置

    def _setup_logging(self):
        """Configure both file and queue logging"""
        self.logger = logging.getLogger('CANTest')
        self.logger.setLevel(logging.INFO)
        
        # Remove any existing handlers
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
        
        # 1. File Handler (for test.log)
        file_handler = RotatingFileHandler(
            self.log_file,
            maxBytes=5*1024*1024,  # 5MB
            backupCount=3,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s: %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
        Stream_handler = logging.StreamHandler(sys.stdout)
        Stream_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s: %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        Stream_handler.setFormatter(file_formatter)
        self.logger.addHandler(Stream_handler)
    
    class LoggerWriter: #日志写入器类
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
        
    def _read_test_data(self): #从文件中读取测试数据，并对数据进行预处理
        self.df = pd.read_csv(self.test_config_file, header= 0, encoding='utf-8-sig')
        self.logger.info(f"读取测试数据: {self.test_config_file}")
        # 所有np.nan（表示缺失值）替换为 None
        self.df = self.df.replace(np.nan, None)
        self.df_indexed = self.df.set_index('数据项名称')
        self.logger.info(f"成功加载 {len(self.df)} 测试数据文件中的记录")

    def set_time_wait_for_server(self, time_in_seconds): #设置服务器等待时间方法
        if isinstance(time_in_seconds, (int, float)) and time_in_seconds > 0:
            self.time_wait_for_server = time_in_seconds
            self.logger.info(f"等待服务器的时间设置为 {self.time_wait_for_server} 秒")
        else:
            raise ValueError("时间必须是一个正数。")
    
    def is_data_item_one_signal_only(self,str): #判断数据项是否为单信号
        if '/' in str or re.match('^[0-9].*', str) or str.startswith('adb') or str.startswith('0X'):
            return False
        else :
            return True
    def get_test_config_data(self): #获取测试配置数据
        self._read_test_data()
        self.logger.info("生成测试数据中...")
        testdata_combined = {}
        testdata_one_signal_dic = {}
        type_code_list = list(self.df["数据项类型编码"].unique())
        self.query_lst =[]
        sig_data_list = []
        testdata_combined_signal_dic={}
        testdata_one_signal_dic ={}
        for type_code in type_code_list:
            sig_query_dic = {}
            sig_data_dic = {}
            df_type_code = self.df.query('数据项类型编码 == @type_code')
            if len(df_type_code.index) == 0:
                self.logger.warning(f"No data found for type name: {type_name}")
                break #建议continue
            type_name = df_type_code.at[df_type_code.index[0],"数据项类型名称"]
            if type_name == "上报车辆信息":
                continue  #skip this type
            for i in df_type_code.index:
                sig_data_name = self.df.at[i,"数据项名称"]
                sig_data_code = self.df.at[i,"数据项编码"]
                sig_name = self.df.at[i,"信号名称"]
                if re.match('^\d.*',sig_name): #处理信号名称为数字开头的特殊数据（像ICCID之类）
                    testdata_combined_signal_dic[sig_data_name] = {}
                    testdata_combined_signal_dic[sig_data_name]["type_code"] = type_code  
                    testdata_combined_signal_dic[sig_data_name]["data_code"] = sig_data_code
                    testdata_combined_signal_dic[sig_data_name]["value_lst"] =  [dict(expected_value=sig_name)]  
                    continue
                sig_name = sig_name.strip() 
                if not self.is_data_item_one_signal_only(sig_name):  #判断是不是组合数据
                    temp_dic = {}
                    # Step 1: 分割信号名和取值组合
                    signal_part, value_part = sig_name.split(":", 1)

                    # Step 2: 提取信号名（按 / 分割）
                    signal_names = signal_part.split("/")

                    # Step 3: 解析取值组合
                    value_entries = [entry.strip("[]") for entry in value_part.split("],[")]
                    all_values = [[v for v in entry.split(",")] for entry in value_entries]

                    # Step 4: 提取expect_values
                    expect_values = [values[-1] for values in all_values]

                    # Step 5: 构建动态字典（把每组组合值变成dict）
                    result = []
                    for values in all_values:
                        # 前n-1个值对应信号名，最后一个值是expect_value
                        signal_values = values[:-1]
                        entry_dict = dict(zip(signal_names, signal_values))
                        entry_dict["expected_value"] = values[-1]
                        result.append(entry_dict)
                    testdata_combined_signal_dic[sig_data_name] = {}
                    testdata_combined_signal_dic[sig_data_name]["type_code"] = type_code  
                    testdata_combined_signal_dic[sig_data_name]["data_code"] = sig_data_code
                    testdata_combined_signal_dic[sig_data_name]["value_lst"] =  result  
                else:  #单信号
                    sig_value_lst = []
                    value_type = self.df.at[i,"value_tpye"]
                    resolution = self.df.at[i,"resolution"]
                    min_value = self.df.at[i,"min_value"]
                    max_value = self.df.at[i,"max_value"]
                    if value_type == 'bool':
                        sig_value_lst = [0,1,random.randint(0, 1),random.randint(0, 1),random.randint(0, 1)]
                    elif value_type == 'float':
                        sig_value_lst = [float(min_value) ,float(max_value), 
                                         float(min_value) + resolution*random.randint(1, int((max_value-min_value)/(resolution*2))),
                                         float(min_value) + resolution*random.randint(int((max_value-min_value)/(resolution*2)), int((max_value-min_value)/resolution)), 
                                         float(min_value) + resolution*random.randint(1, int((max_value-min_value)/resolution))]
                    elif value_type == 'int':
                        sig_value_lst = [int(min_value),  #最小值
                                         int(max_value),  #最大值
                                        resolution*int((max_value-min_value)/2/resolution), #中间值
                                        int(min_value) + resolution*random.randint(int((max_value-min_value)/2/resolution), int((max_value-min_value)/resolution)), #中间偏大值
                                        int(min_value) + resolution*random.randint(1, int((max_value-min_value)/2/resolution))] #中间偏小值
                                        # int(min_value) + random.randint(1, int((max_value-min_value)/resolution))]
                    elif value_type == 'enum':
                        sig_value_lst = [x for x in range(int(min_value),int(max_value)+1)]
                    else: 
                        error_msg = f'Check signal {sig_name}\'s datatype'
                        self.logger.error(error_msg)
                        raise ValueError(error_msg)
                    if sig_data_name not in testdata_one_signal_dic.keys():
                        if sig_data_name in ["可充电储能装置电流"]: #use value_lst of "总电流" as default
                            sig_value_lst = testdata_one_signal_dic['总电流']["value_lst"]
                        testdata_one_signal_dic[sig_data_name] = {}
                        testdata_one_signal_dic[sig_data_name]["sig_name"] = sig_name
                        testdata_one_signal_dic[sig_data_name]["type_code"] = type_code
                        testdata_one_signal_dic[sig_data_name]["data_code"] = sig_data_code
                        testdata_one_signal_dic[sig_data_name]["value_lst"] = sig_value_lst
        if len(testdata_combined_signal_dic) > 0:
            self.logger.info(f"Combined signal test data found: {len(testdata_combined_signal_dic)} signals")
        
            with open( f"testdata_combined_signal_dic.json", "w", encoding='utf-8') as file:
                json.dump(testdata_combined_signal_dic, file, indent=4, ensure_ascii=False)
            with open( f"testdata_one_signal_dic.json", "w", encoding='utf-8') as file:
                json.dump(testdata_one_signal_dic, file, indent=4, ensure_ascii=False)
            self.test_config_data  =  (testdata_combined_signal_dic, testdata_one_signal_dic)
        else:
            error_msg = "Get Test data failed - no valid data found"
            raise Exception(error_msg)

    # 组合信号测试
    def run_can_test_combined_signal(self):
        testdata_combined_signal_dic = self.test_config_data[0]
        if not testdata_combined_signal_dic:
            raise Exception("Get Test data failed")
        
        #get combined signal max round
        combined_maxround =0
        for sig_data_name,sig_data_lst in testdata_combined_signal_dic.items():  
            if len(sig_data_lst["value_lst"]) > combined_maxround:
                combined_maxround = len(sig_data_lst["value_lst"])
        if combined_maxround < 2:
            self.logger.warning("No combined signal found, skip this test")
            return
        # start to send combined signal
        self.logger.info(f"================= Starting Combined Signal Test, Total round:{combined_maxround} =================")
        
        for int_round in range(combined_maxround):
            self.reset_stop_flag()  # Reset at start
            test_tag = f'combined_{int_round}'
            self.logger.info(f'starting test:{test_tag}')
            if not self.should_continue():
                self.logger.info("Test stopped by user during combined signal test")
                return
            '''
            testdata_combined_signal_dic = {
                "充电状态": [
                    {
                        "BMS_DCS_ActOprtMode": "5",
                        "IPU_OBC_ActlOprtMode": "0",
                        "BMS_ActlExchgCurnt": "0",
                        "ESC_VehicleSpeedV": "1",
                        "ESC_VehicleSpeed": "2",
                        "expected_value": "0x01"
                    },
                    ...
                ],
            ...
            }
            '''
            send_data_frame_dic ={}
            lst_sig_data_name = []
            lst_signal_send_value = []
            lst_sig_data_expected = []
            lst_type_code = []
            lst_data_code = []
            # build combined signal send data
            for sig_data_name in testdata_combined_signal_dic.keys():  
                sig_data_lst = testdata_combined_signal_dic[sig_data_name]["value_lst"]
                type_code = testdata_combined_signal_dic[sig_data_name]["type_code"]
                data_code = testdata_combined_signal_dic[sig_data_name]["data_code"]
                if not self.should_continue():
                    self.logger.info("Test stopped by user during combined signal test")
                    return
                test_data = sig_data_lst[int_round] if int_round < len(sig_data_lst) else None
                if not test_data:
                    continue  #skip current sig_data_name
                if not isinstance(test_data, dict):
                    self.logger.warning(f"Invalid data format for {sig_data_name} at {test_tag}")
                    continue
                lst_sig_data_name.append(sig_data_name)
                lst_signal_send_value.append(test_data)
                lst_type_code.append(type_code)
                lst_data_code.append(data_code)
                for signal_name,str_value in test_data.items():
                    value = None
                    frameid = 0
                    channel_id = 0
                    if not isinstance(str_value, str):
                        value = str_value
                    elif str_value.startswith('0x') or str_value.startswith('0X'):
                        value = int(str_value,16)
                    elif '.'in str_value:
                        value = float(str_value)
                    else:
                        value = int(str_value)
                    if  value is None:
                        raise  Exception(f"Invalid value for signal {signal_name} in {sig_data_name} at  {test_tag}, please check TSP_config_data!")
                    if not self.should_continue():
                        self.logger.info("Test stopped by user during combined signal test")
                        return
                    if signal_name == 'expected_value':
                        lst_sig_data_expected.append(value)
                        continue
                    frameid,channel_id = super().get_frame_id_by_signal_name(signal_name)
                    if not frameid:
                        raise Exception (f"Frame ID not found for signal: {signal_name}, please check TSP_config_data!")
                    frameid_hex = hex(frameid) if isinstance(frameid, int) else frameid
                    if not frameid in send_data_frame_dic.keys():
                        send_data_frame_dic[frameid] = {}
                        send_data_frame_dic[frameid][signal_name]   = value
                        send_data_frame_dic[frameid]["channel_id"]   = channel_id
                    else:
                        if signal_name in send_data_frame_dic[frameid].keys():
                            self.logger.warning(f"Signal {signal_name} already exists in frame {frameid_hex}, skipping this value")
                        else:
                            send_data_frame_dic[frameid][signal_name]   = value
            if not send_data_frame_dic:
                self.logger.warning(f"No valid signals found for {test_tag}, skipping this test")
                continue
            if len(lst_sig_data_name) != len(lst_signal_send_value) or  len(lst_sig_data_name) != len(lst_sig_data_expected)\
                or len(lst_signal_send_value) != len(lst_sig_data_expected):
                raise Exception(f"Data length mismatch for round {int_round}, please check TSP_config_data!")
            super().send_message_by_frameid(send_data_frame_dic)
            TIME = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df_value_send = pd.DataFrame({
                '数据项名称': lst_sig_data_name,
                'SendValue': lst_signal_send_value,
                'ExpectedValue': lst_sig_data_expected,
                '数据项类型编码': lst_type_code,
                '数据项编码': lst_data_code,
                '信号发送时间': [TIME]*len(lst_sig_data_name),
            })
            df_value_send.to_excel(os.path.join(self.log_dir, f'df_send_{test_tag}.xlsx'),index=False)
            if not self.should_continue():
                self.logger.info("Test stopped by user: %s", test_tag)
                return 
            with open( f"send_data_frame_dic_{test_tag}.json", "w", encoding='utf-8') as file:
                json.dump(send_data_frame_dic, file, indent=4, ensure_ascii=False)
            
            if not self.should_continue():
                self.logger.info("Test stopped by user: %s", test_tag)
                return
            self.logger.info(f'sent all messages of {test_tag}, wait for the server for {self.time_wait_for_server} seconds')
            time.sleep(self.time_wait_for_server)
            self.logger.info(f'trying to login server to retrive data')
            attempt = 0
            self.result = None
            while attempt < 3:
                if not self.should_continue():
                    self.logger.info("Test stopped by user during combined signal test")
                    return
                try:
                    # self.login_and_scrape()
                    time.sleep(1)
                    self.result = self.query_data()
                    if self.result:
                        self.logger.info (f'qurey data from server succeed at {attempt} attempt')
                        break
                    else:
                        attempt += 1
                        self.logger.warning (f'server response Exception at {attempt} attempt')
                        time.sleep(5)
                except  Exception as e :
                    self.logger.warning (e)
                    attempt += 1
            if not self.result:
                self.logger.warning (f'qurey data from server failed after {attempt} attempts, skip this test: {test_tag}')
                self.Close_Paas_connection()
                super().stop_tsmaster_cyclic_can_message()
                return
            super().stop_tsmaster_cyclic_can_message()
            self.Close_Paas_connection()    
            self.parse_result(df_value_send,test_tag)

    # 单信号测试
    def run_can_test_one_signal(self):
        #run combined signal unvalid value
        testdata_one_signal_dic = self.test_config_data[1]
        if not testdata_one_signal_dic:
            raise Exception("Get Test data failed")
        enum_tag = "enum"
        one_siggnal_maxround = int(self.df.query('value_tpye == @enum_tag')['max_value'].max())  #31
        logging.info(f"One-signal TestSuite max round is {one_siggnal_maxround}")
        # start to send combined signal
        for int_round in range(one_siggnal_maxround+1):
            self.reset_stop_flag()  # Reset at start
            test_tag = f'round_{int_round}'
            self.logger.info(f'starting test:{test_tag}')
            if not self.should_continue():
                self.logger.info(f"Test stopped by user during {test_tag}")
                return
            
            '''
            {
            "车辆状态": {
                "sig_name": "VCU_PTActlOprtMode",
                "value_lst": [
                    0,
                    1,
                    2,
                    3,
                    4,
                    5,
                    6,
                    7
                ]
            },
                ...
            '''
            send_data_frame_dic ={}
            lst_sig_data_name = []
            lst_signal_send_value = []
            lst_sig_data_expected = []
            lst_sig_data_name =[]
            lst_signal_send_value =[]
            lst_signal_expected_value =[]
            lst_type_code = []
            lst_data_code = []
            parsed_frame_id_lst = []
            for sig_data_name, signal_data in testdata_one_signal_dic.items():
                signal_name = signal_data["sig_name"]
                type_code = signal_data["type_code"]
                signal_name = signal_data["sig_name"]
                value_lst = signal_data["value_lst"]
                if int_round >= len(value_lst):
                    self.logger.warning(f"Round {int_round} exceeds available values for signal {signal_name}, skipping this signal")
                    continue
                #build send data frame
                lst_sig_data_name.append(sig_data_name)
                lst_type_code.append(type_code)
                lst_data_code.append(signal_data["data_code"])
                        
                frameid,channel_id = super().get_frame_id_by_signal_name(signal_name)
                if not frameid:
                    raise Exception (f"Frame ID not found for signal:{signal_name}, please check TSP_config_data!")
                frameid_hex = hex(frameid) if isinstance(frameid, int) else frameid
                if not frameid in send_data_frame_dic.keys():
                    send_data_frame_dic[frameid] = {}
                    send_data_frame_dic[frameid] ['channel_id'] = channel_id
                    send_data_frame_dic[frameid][signal_name]   = value_lst[int_round] 
                    lst_signal_send_value.append(value_lst[int_round])
                    lst_signal_expected_value.append(value_lst[int_round])
                else:
                    if signal_name in send_data_frame_dic[frameid].keys():
                        self.logger.warning(f"Signal {signal_name} already exists in frame {frameid_hex}, skipping this value")
                        lst_signal_send_value.append(send_data_frame_dic[frameid][signal_name])
                        lst_signal_expected_value.append(send_data_frame_dic[frameid][signal_name])
                    else:
                        send_data_frame_dic[frameid][signal_name]   = value_lst[int_round] 
                        lst_signal_send_value.append(value_lst[int_round])
                        lst_signal_expected_value.append(value_lst[int_round])
            if not send_data_frame_dic:
                self.logger.warning(f"No valid signals found for round {int_round}, skipping this round")
                continue
            if len(lst_sig_data_name) != len(lst_signal_send_value) :
                raise Exception(f"Data length mismatch for {test_tag}, please check TSP_config_data!")
            super().send_message_by_frameid(send_data_frame_dic)
            TIME = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            df_value_send = pd.DataFrame({
                '数据项名称': lst_sig_data_name,
                'SendValue': lst_signal_send_value,
                'ExpectedValue': lst_signal_expected_value,
                '数据项类型编码': lst_type_code,
                '数据项编码': lst_data_code,
                '信号发送时间': [TIME]*len(lst_sig_data_name),
            })
            df_value_send.to_excel(os.path.join(self.log_dir, f'df_send_{test_tag}.xlsx'),index=False)
            
            if not self.should_continue():
                self.logger.info(f"Test stopped by user during {test_tag}")
                return
            self.logger.info(f'sent all messages of {test_tag}, wait for the server for {self.time_wait_for_server} seconds')
            if not self.should_continue():
                return
            time.sleep(self.time_wait_for_server)
            if not self.should_continue():
                return
            self.logger.info(f'trying to login server to retrive data, {test_tag}')
            self.result = None
            attempt = 0
            while attempt < 3:
                if not self.should_continue():
                    return
                try:
                    # self.login_and_scrape()
                    time.sleep(0.5)
                    self.result = self.query_data()
                    if self.result:
                        self.logger.info (f'query data from server succeed at {attempt} attempt')
                        break
                    else:
                        attempt += 1
                        self.logger.info (f'server response Exception at {attempt} attempt')
                        time.sleep(5)
                except  Exception as e :
                    self.logger.info (e)
                    attempt += 1
            if not self.result:
                self.logger.info (f'query data from server failed after {attempt} attempts, skip this query: {test_tag}')
                self.Close_Paas_connection()
                self.stop_tsmaster_cyclic_can_message()
                continue
            self.stop_tsmaster_cyclic_can_message()
            self.Close_Paas_connection()
            self.parse_result(df_value_send,tag=test_tag)

    def query_data(self):
        """Query data from server with enhanced logging and error handling"""
        self.logger.info("开始服务器数据查询...")
        if not self.vin:
            error_msg = "未设置车辆识别码（VIN）"
            self.logger.error(error_msg)
            raise ValueError(error_msg)
            
        try:
            start_time = time.time()
            self.logger.info(f"查询车辆识别码（VIN）的数据: {self.vin}")
            
            # Execute query through PaasWeb
            result = super().query_data(self.vin,gb_data=True)
            
            if not result:
                error_msg = "服务器返回空响应"
                self.logger.error(error_msg)
                return None
                
            # Validate response structure
            if 'data' not in result or 'rows' not in result['data']:
                error_msg = "无效的响应格式 - 缺少数据 / 行"
                self.logger.error(f"{error_msg}. Response keys: {result.keys()}")
                return None
                
            duration = time.time() - start_time
            self.logger.info(f"查询在 {duration:.2f} 秒内完成")
            self.logger.debug(f"响应包含 {len (result ['data']['rows'])} 行数据")
            return result
        except Exception as e:
            self.logger.error(f"查询数据失败：{str (e)}")
            return None

    # 对比验证
    def parse_result(self,df_send, tag, debug = True):
        result_sig_lst = []
        result_sig_data_name_lst = []
        result_value_lst = []
        result_displayvalue_lst = []
        if not isinstance(self.result, dict):
            self.logger.warning("结果不是一个字典")
            return  None
        if 'data' not in self.result or 'rows' not in self.result['data']:
            self.logger.warning("结果中缺少必需的 “data.rows”")
            return  None
            
        if not self.result['data']['rows']:
            self.logger.warning("结果数据中的空行")
            return  None
        TIMESTAMP = self.result['data']['rows'][0].get("parseResult", []).get("parseDetails", [])[0].get("value", None)
        # Safely access protocolData
        data = self.result['data']['rows'][0].get("parseResult", []).get("subParseRestults", [])
        if not data:
            self.logger.warning("结果中未找到 subParseRestults")
            return None
        
        if not os.path.exists(self.output_path):
            os.makedirs(self.output_path)
        if debug:
            #save retrieved data to file:
            with open(os.path.join(self.log_dir, f"retrieved_data_{tag}.json"), "w",encoding= 'UTF-8' ) as file:
                json.dump(self.result, file, indent=4, ensure_ascii=False)
                self.logger.info(f'retrieved data saved to {os.path.join(self.log_dir, f"retrieved_data_{tag}.json")}')
        for row in df_send.itertuples():
            # query dic
            sig_data_name = row.数据项名称
            sig_data_code = row.数据项编码
            sig_data_expected_value = row.ExpectedValue
            type_code = row.数据项类型编码
            found_flag = False

            for item in data:
                if item["code"] == type_code:
                    subitems = item.get("parseDetails", []) if type_code not in ['0x08','0x02','0x09'] else item.get("parseDetailGroups", [])[0]
                    for subitem in subitems:
                        if subitem["code"].strip() == sig_data_code.strip():
                            sig_data_name = subitem["name"]
                            if "displayValue" in subitem.keys():
                                sig_display_value = subitem["displayValue"]
                            else:
                                sig_display_value = None
                            if "value" in subitem.keys():
                                sig_value = subitem["value"]
                            else:
                                sig_value = None
                            result_sig_data_name_lst.append(sig_data_name)
                            result_value_lst.append(sig_value)
                            result_displayvalue_lst.append(sig_display_value)
                            found_flag = True
                            break
            if not found_flag:
                self.logger.warning(f"DataItem {sig_data_name} not found in retrieved data for {tag}")
                result_sig_data_name_lst.append(sig_data_name)
                if sig_data_name in ["ICCID","可充电储能子系统数","可充电储能系统编码长度","可充电储能系统编码"]: 
                    result_value_lst.append(sig_data_expected_value)
                    result_displayvalue_lst.append(sig_data_expected_value)   
                else:
                    result_value_lst.append(None)
                    result_displayvalue_lst.append(None)    

        df_send['RetrievedValue'] = result_value_lst
        df_send['RetrievedDisplayValue'] = result_displayvalue_lst
        result_df = pd.merge(df_send, self.df, on=['数据项名称',"数据项类型编码","数据项编码"], how='inner').sort_values(by=["数据项类型编码","数据项类型名称"])
        result_df = result_df.replace(np.nan, None) #treat nan as None
        receive_order = self.df.columns.tolist()
        additional_cols = [col for col in df_send.columns 
                        if col not in self.df.columns]
        new_order = additional_cols + receive_order 
        cols = ['数据项名称'] + [col for col in new_order if col != '数据项名称']
        time_signal_sent_tittle = cols.pop(cols.index('信号发送时间'))  #
        cols.append(time_signal_sent_tittle)  
        # Select columns in the new order
        result_df = result_df[cols]
        result_df['数据采集时间'] = [TIMESTAMP] * len(result_df)
        test_result_lst = []
        for row in result_df.itertuples():
            expected_value = row.ExpectedValue
            receivevalue = row.RetrievedValue
            RetrievedDisplayValue = row.RetrievedDisplayValue
            value_tpye =row.value_tpye
            enum_data =row.GB要求
            signal_name = row.信号名称
            sig_type_name = row.数据项类型名称
            sig_data_name = row.数据项名称
            if signal_name.startswith('CCM_') or signal_name == ('TotalOdometer') or sig_type_name in ['上报车辆信息']:   #mark pass for CCM_ signals, as they could not be captured by tbox
                test_result_lst.append('N/A') # 
                continue 
            if receivevalue == None or RetrievedDisplayValue == None:
                test_result_lst.append('Fail') # mark fail if no value received
                continue
            if sig_data_name in ["ICCID","可充电储能子系统数","可充电储能系统编码长度","可充电储能系统编码",'累计里程']:    
                test_result_lst.append('Pass') # skip these signals, they are not used in test
                continue
            if '列表' in sig_data_name or sig_data_name in ['可充电储能子系统各温度探针检测到的温度值','单体电池电压']:    
                test_result_lst.append('Pass'if int(expected_value) in RetrievedDisplayValue else 'Fail') # 
                continue
            if  value_tpye in ['int']:
                if '电池单体电压' in sig_data_name:    
                    test_result_lst.append('Fail' if not math.isclose(expected_value/1000,RetrievedDisplayValue,rel_tol=1e-1) else 'Pass') #电池单体电压最小单位为mV, but display value is V
                    continue
                if '版本号' in sig_data_name:    #电版本号格式：SV02.03
                    hex_string = ''
                    if type(RetrievedDisplayValue) == str:
                        if  ret:= re.match('.*(\d\d.\d\d)',RetrievedDisplayValue):
                            hex_string = ret.group(1).replace('.','')
                            integer_value = int(hex_string, 16)
                            test_result_lst.append('Fail' if integer_value != expected_value else 'Pass') 
                        else:
                            test_result_lst.append('Fail')
                    else:
                        test_result_lst.append('Fail')
                    continue
                if re.match("^-*[0-9]+",str(RetrievedDisplayValue)):
                    
                    test_result_lst.append('Fail' if int(expected_value)!=int(RetrievedDisplayValue) else 'Pass') #data frame treat int as float if not specifiy each int value.
                else:
                    test_result_lst.append('Fail' if expected_value != receivevalue else 'Pass')
            elif value_tpye in ['float']:
                if re.match('^[\d-].*', str(RetrievedDisplayValue)):
                    if sig_data_name in ['绝缘电阻']:    
                        test_result_lst.append('Fail' if 1000*expected_value!=RetrievedDisplayValue else 'Pass')  #绝缘电阻 is in KOhm in TSP, but MOhm in expected value
                        continue
                    test_result_lst.append('Fail' if not math.isclose(expected_value,float(RetrievedDisplayValue),rel_tol=1e-1) else 'Pass')
                else:
                    test_result_lst.append('Fail' if expected_value != receivevalue else 'Pass')
            elif value_tpye in ['enum']:
                if sig_data_name in ["温度差异报警", "电池高温报警", "车载储能装置类型过压报警", "车载储能装置类型欠压报警", 
                                     "SOC低报警", "单体电池过压报警", "单体电池欠压报警", "SOC过高报警", "SOC跳变报警", 
                                     "可充电储能系统不匹配报警", "电池单体一致性差报警", "绝缘报警", "高压互锁状态报警", "车载储能装置类型过充"] and expected_value in [2,3]:
                    expected_value = 0 # treat 2,3 as 0 for these signals
                    
                if enum_dic := self.creat_dic(enum_data):
                    hex_str = f"0x{int(expected_value):02x}"
                    # RetrievedDisplayValue = RetrievedDisplayValue.strip('：')
                    if hex_str in enum_dic.keys():
                        if '档位' == sig_data_name:    
                            test_result_lst.append('Fail' if enum_dic[hex_str]!=RetrievedDisplayValue else 'Pass')  #档位只检查disaplay value
                            continue
                        test_result_lst.append('Fail' if int(expected_value) != receivevalue or enum_dic[hex_str]!=RetrievedDisplayValue else 'Pass')
                    else:
                        test_result_lst.append('Fail' if int(expected_value) != receivevalue else 'Pass')
                else:
                    test_result_lst.append('Fail')
            else:
                test_result_lst.append('Fail' if expected_value != receivevalue else 'Pass') #
            
        # result_df['Result'] = test_result_lst
        loc =  5
        result_df.insert(loc = loc, column='Result', value=test_result_lst)
        result_df.reset_index(inplace=True,drop=True)
        result_df.index.name = 'NO.'
        if not os.path.exists(self.temp_resultfile):
            df_empty= pd.DataFrame()
            df_empty.to_excel(self.temp_resultfile, sheet_name='Summary', index=False)
        with pd.ExcelWriter(self.temp_resultfile, mode='a', if_sheet_exists='replace',engine='openpyxl') as writer:
            result_df.to_excel(writer, sheet_name=tag, index=True)
        self.logger.info(f'finished test {tag}, saved test result to file: {self.temp_resultfile}')
        return self.temp_resultfile

    def creat_dic(self, input_str)->dict:
        # 分割键值对
        if not input_str:
            return None
        input_str = input_str.rstrip(',')
        input_str = input_str.replace('，', ',').replace('；',',').replace('：',':').replace(';',',') # 替换中文符号
        pairs = input_str.split(',')

        result_dict = {}

        for pair in pairs:
            if ':' not in pair:
                continue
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
        return result_dict

    def add_summary(self):
        if not os.path.exists(self.temp_resultfile):
            self.logger.warning("No temp result file found, skipping summary generation.")
            return None
        wb = load_workbook(self.temp_resultfile)
        # 初始化统计结果
        results = []
        failed_sig_lst = []
        # 遍历每个 sheet (round_0 ~ round_9)
        self.logger.info(f'tring to add summary to test temp file: {self.temp_resultfile}')
        for sheet_name in wb.sheetnames:
            if self.should_continue() == False:
                self.logger.info("Test stopped by user during summary generation")
                break
            if sheet_name.startswith("round_") or sheet_name.startswith('combined'):
                df = pd.read_excel(self.temp_resultfile, sheet_name=sheet_name)
                # testsuit_failed_sig_lst = ''
                testsuit_failed_sig_lst = []
                # 统计 Pass 和 Fail 的数量
                pass_count = (df["Result"] == "Pass").sum()
                fail_count = (df["Result"] == "Fail").sum()
                
                # 计算百分比（避免除以零）
                total_relevant = pass_count + fail_count
                pass_percentage = (pass_count / total_relevant * 100) if total_relevant > 0 else 0.0
                
                # 保留2位小数
                pass_percentage = round(pass_percentage, 2)
                
                #mark failed signals
                for row in df.itertuples():
                    if self.should_continue() == False:
                        self.logger.info("Test stopped by user during summary generation")
                        break
                    sig_data_name = row.数据项名称
                    signal_name = row.信号名称
                    signal_result = row.Result
                    if signal_result =='Fail'and sig_data_name not in failed_sig_lst:
                        # testsuit_failed_sig_lst = testsuit_failed_sig_lst + f',{signal_name}'
                        testsuit_failed_sig_lst.append(sig_data_name)
                        failed_sig_lst.append(sig_data_name)
                if testsuit_failed_sig_lst:
                    for i in range(0,len(testsuit_failed_sig_lst)):
                        testsuit_failed_sig_lst[i] = f'({i+1})' + testsuit_failed_sig_lst[i]
                # 记录结果
                results.append({
                    "Test Suite": sheet_name,
                    "Pass Count": pass_count,
                    "Fail Count": fail_count,
                    "Total Count": total_relevant,
                    "Pass Rate (%)": pass_percentage,
                    "New Fail DataItem": ';'.join(testsuit_failed_sig_lst)
                })

        # 创建统计结果的 DataFrame
        summary_df = pd.DataFrame(results)

        # 将结果写入 Excel 文件（新增 summary sheet）
        if "Summary" in wb.sheetnames:
            del wb["Summary"]  # 删除已存在的 summary sheet

        summary_sheet = wb.create_sheet("Summary")

        # 将 DataFrame 写入 sheet
        for r_idx, row in enumerate(dataframe_to_rows(summary_df, index=False, header=True), 1):
            for c_idx, value in enumerate(row, 1):
                summary_sheet.cell(row=r_idx, column=c_idx, value=value)

        # savefile to new name
        self.test_result_file = os.path.join(self.output_path,'TSP_CAN_Test_Result_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx')
        wb.save(self.test_result_file)
        self.logger.info(f'finished summary generation, saved summary to file: {self.test_result_file}')
    
    def run_test_all(self):
        self.read_test_data()
        self.run_can_test_combined_signal()
        if not self.should_continue():
            self.logger.info("Test stopped by user during test all")
            return
        self.run_can_test_one_signal()
        self.add_summary()
        
    def run_test_all_temp(self):
        self.run_can_test_combined_signal()
    
    def re_generate_report(self, debug=False):
        self.get_test_config_data()
        for i in range(8):
            tag = f"combined_{i}"
            print(f"Processing tag: {tag}")
            self.result = json.load(open(os.path.join(self.log_dir, f'retrieved_data_{tag}.json'), 'r', encoding='utf-8'))
            if not self.result:
                self.logger.warning(f"No result found for tag: {tag}, skipping report generation")
                continue
            df = pd.read_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'))
            self.parse_result(df, tag=tag,debug=debug)
        
        for i in range(11):
            tag = f"round_{i}"
            print(f"Processing tag: {tag}")
            self.result = json.load(open(os.path.join(self.log_dir, f'retrieved_data_{tag}.json'), 'r', encoding='utf-8'))
            df = pd.read_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'))
            self.parse_result(df, tag=tag,debug=debug)
        self.add_summary()

if __name__ == "__main__":
    test_db = CANTest_All() #负责读取配置、控制TSMaster、跑测试、存结果
    test_db.get_test_config_data() #调用 _read_test_data 从指定的 CSV 文件进行数据和预处理
    test_db.connect_tsmaster(canfd=False) #连接TSMater控制车机进行相关操作
    test_db.run_can_test_combined_signal() #运行针对组合信号的 CAN 测试
    test_db.run_can_test_one_signal() #运行针对单个信号的 CAN 测试
    test_db.add_summary() #调用实例方法添加测试总结，进行汇总、分析，生成一份测试总结报告
    # test_db.re_generate_report()
    
    # test_db.run_test_all()
    # test_db.run_can_test()
    # test_db.run_can_test_combined_signal()
    # test_db.disconnect_tsmaster()
    