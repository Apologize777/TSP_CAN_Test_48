
import math
import os
import random
import time
import cantools
import numpy as np
import pandas as pd
from DbcParser import *
from TSMasterController import *
from PaasWeb import *
from collections import namedtuple
import xlsxwriter
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows
import sys
import traceback
from datetime import datetime
import logging
from logging.handlers import QueueHandler, RotatingFileHandler
import queue

class CANTest_All(DbcParser, TSMasterController, PaasWeb):
    def __init__(self,log_queue=None):
        DbcParser.__init__(self)
        TSMasterController.__init__(self)
        PaasWeb.__init__(self)
        # Initialize logging
        self.curpath = os.path.dirname(__file__)
        # self.output_path = os.path.join(self.curpath, 'TSP_CAN_GB_Test_Result')
        self.output_path = os.path.join(os.path.expanduser('~'), 'TSP_CAN_GB_Test_Result')
        self.log_dir = os.path.join(self.output_path, "test_data")
        self.test_result_file = None
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir, exist_ok=True)
        # self.temp_resultfile = None
        self.temp_resultfile = os.path.join(self.log_dir,'temp_TSP_CAN_GB_Test_Result_all.xlsx')
        self.log_file = os.path.join(self.log_dir, "test.log")
        self.log_queue = log_queue or queue.Queue()
        self._setup_logging()
        self.test_data_lst = []
        self.df = None
        self.df_indexed = None
        self.query_lst = []
        self.time_wait_for_server = 19
        # Add stop event flag
        self._stop_event = threading.Event()
        self.vin = "LXWAERE19TT116607"  
        # self.user_defined_data_request_url = "https://paas-devop.jenhoo.cn/dst-apis/services/platformtenant/api/data/raw"
        self.result = None  
        # # Redirect stdout and stderr to our logger
        # sys.stdout = self.LoggerWriter(self.log_queue, logging.INFO)
        # sys.stderr = self.LoggerWriter(self.log_queue, logging.ERROR)
        # self.logger.info("Logging system initialized")
        self.gb_data_type_code_list = ["0x01","0x02","0x05","0x06","0x07","flag","0x08","0x09"]
    def set_vin(self, vin):
        """Set the VIN for testing"""
        self.vin = vin.strip()
        self.logger.info(f"VIN set to: {self.vin}")
    def stop_test(self):
        """Signal the test to stop"""
        self._stop_event.set()
        self.logger.info("Stop signal received")
        
        # # Add cleanup operations here
        # self.stop_tsmaster_cyclic_can_message()
        # self.disconnect_tsmaster()
        # self.Close_Paas_connection()
    
    def should_continue(self):
        """Check if test should continue running"""
        return not self._stop_event.is_set()
    
    def reset_stop_flag(self):
        """Reset the stop flag for new tests"""
        self._stop_event.clear()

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
        
        # 2. Queue Handler (for GUI)
        if self.log_queue:
            queue_handler = QueueHandler(self.log_queue)
            queue_handler.setLevel(logging.INFO)
            self.logger.addHandler(queue_handler)
        
        # Redirect stdout/stderr
        # sys.stdout = self.LoggerWriter(self.logger.info)
        # sys.stderr = self.LoggerWriter(self.logger.error)
        
        self.logger.info("Logging system initialized")
        self.logger.info(f"Log file: {self.log_file}")
        
        # 3. Stream Handler (for Console output)
        Stream_handler = logging.StreamHandler(sys.stdout)
        Stream_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s: %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        Stream_handler.setFormatter(file_formatter)
        self.logger.addHandler(Stream_handler)
    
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
        
    def read_test_data(self,file):
        self.logger.info(f"Reading test data from: {file}")
        self.df = pd.read_excel(file, header= 0)
        # self.df = pd.read_excel(os.path.join(self.curpath,"../paas_config/paas_config_data_all_squenced.xlsx"), header= 0)
        self.df = self.df.replace(np.nan, None) #treat nan as None
        self.df_indexed = self.df.set_index('数据项名称')
        self.logger.info(f"Successfully loaded {len(self.df)} records from test data file")
    
        
    def set_time_wait_for_server(self, time_in_seconds):
        """
        Allows the user to set the time to wait for the server.
        :param time_in_seconds: int, time in seconds
        """
        if isinstance(time_in_seconds, (int, float)) and time_in_seconds > 0:
            self.time_wait_for_server = time_in_seconds
            self.logger.info(f"Time to wait for server set to {self.time_wait_for_server} seconds.")
        else:
            raise ValueError("Time must be a positive number.")
    
    def is_data_item_one_signal_only(self,str):
        if '/' in str or re.match('^[0-9].*', str) or str.startswith('adb') or str.startswith('0X'):
            return False
        else :
            return True
    def get_test_data(self):
        '''
        argument:None, 
        return: testdata_combined_signal_dic, testdata_one_signal_dic
        '''
        #read test data
        # usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID","value_tpye","resolution","min_value","max_value"]        
        self.logger.info("Generating test data...")
        testdata_combined = {}
        testdata_one_signal_dic = {}
        # testdata_combined  = {
        #     #"制动踏板状态": "BCM_BrakePedalSta/EHB_BrkPedlValPercVld/EHB_BrkPedlValPerc:[1,1,0,0],[1,1,29,29],[1,1,77,77],[1,1,100,100]",
        #     "制动踏板状态": 
        #         [
        #         {"BCM_BrakePedalSta":1,
        #          "EHB_BrkPedlValPercVld":1,
        #          "EHB_BrkPedlValPerc":0,
        #          "expected_value":0,
        #          "expected_display_value":0,
        #          },
                    # ...
        #     ],
        #     "ICCID": [
        #         {
        #          "expected_value":12345678,
        #          "expected_display_value": "12345678",
        #         }
        #     ]
        # }
        # testdata_one_signal_dic  = {
        #     "制动踏板状态": "BCM_BrakePedalSta/EHB_BrkPedlValPercVld/EHB_BrkPedlValPerc:[1,1,0,0],[1,1,29,29],[1,1,77,77],[1,1,100,100]",
        #     "ICCID": "12345678",
        # }
        type_code_list = list(self.df["数据项类型编码"].unique())
        '''
        query_lst = [
            dict = {
                "type_code":type_code,
                "type_name":type_name,
                "child":[
                    {
                        "sig_code":sig_name,
                        "sig_name":sig_name
                    }
                ]
            }
        ]
        '''
        self.query_lst =[]
        sig_data_list = []
        testdata_combined_signal_dic={} #combined signal (valid,falt,fbsignal,etc.)
        testdata_one_signal_dic ={}
        for type_code in type_code_list:
            sig_query_dic = {}
            sig_data_dic = {}
            df_type_code = self.df.query('数据项类型编码 == @type_code')
            if len(df_type_code.index) == 0:
                self.logger.warning(f"No data found for type name: {type_name}")
                break
            type_name = df_type_code.at[df_type_code.index[0],"数据项类型名称"]
            # sig_query_dic ["type_code"] = type_code
            # sig_query_dic ["type_name"] = type_name
            # sig_query_dic ["child"] = []
            
            # interface_usecols = ["数据项名称","数据项编码","数据项类型名称","数据项类型编码"]
            for i in df_type_code.index:
                sig_data_name = self.df.at[i,"数据项名称"]
                sig_data_code = self.df.at[i,"数据项编码"]
                sig_name = self.df.at[i,"信号名称"]
                # child_dic = {
                #     "sig_code":sig_data_code,
                #     "sig_name":sig_data_name
                # }
                # sig_query_dic ["child"].append(child_dic)
                
                if not (type(sig_name) is str) or sig_data_name == "ICCID":
                    testdata_combined_signal_dic[sig_data_name] = {}
                    testdata_combined_signal_dic[sig_data_name]["type_code"] = type_code  
                    testdata_combined_signal_dic[sig_data_name]["data_code"] = sig_data_code
                    testdata_combined_signal_dic[sig_data_name]["value_lst"] =  [dict(expected_value=sig_name)]  
                    continue
                sig_name = sig_name.strip() 
                if not self.is_data_item_one_signal_only(sig_name):  #组合数据
                    temp_dic = {}
                    #"BCM_BrakePedalSta/EHB_BrkPedlValPercVld/EHB_BrkPedlValPerc:[1,1,0,0],[1,1,29,29],[1,1,77,77],[1,1,100,100]"
                    # signame_lst = sig_name.split(':')[0].split('/')
                    # value_lst = sig_name.split(':')[1].split('/')
                    # Step 1: 分割信号名和取值组合
                    signal_part, value_part = sig_name.split(":", 1)

                    # Step 2: 提取信号名（按 / 分割）
                    signal_names = signal_part.split("/")

                    # Step 3: 解析取值组合
                    value_entries = [entry.strip("[]") for entry in value_part.split("],[")]
                    all_values = [[v for v in entry.split(",")] for entry in value_entries]

                    # Step 4: 提取expect_values
                    expect_values = [values[-1] for values in all_values]

                    # Step 5: 构建动态字典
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
                        sig_value_lst = [float(min_value) ,float(max_value), float(min_value) + resolution*random.randint(1, int((max_value-min_value)/(resolution*2)))\
                                            , float(min_value) + resolution*random.randint(int((max_value-min_value)/(resolution*2)), int((max_value-min_value)/resolution))\
                                            , float(min_value) + resolution*random.randint(1, int((max_value-min_value)/resolution))]
                    elif value_type == 'int':
                        sig_value_lst = [int(min_value),int(max_value), int(min_value) + random.randint(1, int((max_value-min_value)/2))\
                                            , int(min_value) + resolution*random.randint(int((max_value-min_value)/2), int((max_value-min_value)))\
                                            , int(min_value) + random.randint(1, int((max_value-min_value)/resolution))]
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
                        
            # self.query_lst.append(sig_query_dic)  

        if len(testdata_combined_signal_dic) > 0:
            self.logger.info(f"Combined signal test data found: {len(testdata_combined_signal_dic)} signals")
        
            with open( f"testdata_combined_signal_dic.json", "w", encoding='utf-8') as file:
                json.dump(testdata_combined_signal_dic, file, indent=4, ensure_ascii=False)
            with open( f"testdata_one_signal_dic.json", "w", encoding='utf-8') as file:
                json.dump(testdata_one_signal_dic, file, indent=4, ensure_ascii=False)
                
            # with open( f"querydata.json", "w", encoding='utf-8') as file:
            #     json.dump(self.query_lst, file, indent=4, ensure_ascii=False)
            return testdata_combined_signal_dic, testdata_one_signal_dic
        else:
            error_msg = "Get Test data failed - no valid data found"
            self.logger.error(error_msg)
            return None
    
    def run_can_test_combined_signal(self):
        #run combined signal unvalid value
        testdata_combined_signal_dic = self.get_test_data()[0]
        if not testdata_combined_signal_dic or not self.query_lst: #dic :frameid: [(signalname, valuelist)]
            raise Exception("Get Test data failed")
        
        #get combined signal max round
        combined_maxround =0
        for sig_data_name,sig_data_lst in testdata_combined_signal_dic.items():  
            if len(sig_data_lst["value_lst"]) > combined_maxround:
                combined_maxround = len(sig_data_lst["value_lst"])
        if combined_maxround < 2:
            self.logger.warning("No combined signal found, skip this test")
            return
        # combined_maxround =1
        # start to send combined signal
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
            send_data_frame_dic ={} ##  init round send data {frameid:{signalname1:value1,signalname2:value2,...},...}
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
                # sig_name = sig_data_name.split(':')[0]
                # value_lst = sig_data_name.split(':')[1].split('/')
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
                #get frameid of each signal first item of testdata_combined_signal_dic
                for signal_name,str_value in test_data.items():
                    value = None
                    if not isinstance(str_value, str):
                        value = str_value  # if value is not str, use it directly
                    elif str_value.startswith('0x') or str_value.startswith('0X'):
                        value = int(str_value,16) # STR'0xAB' to INT 0xAB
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
                    frameid = super().get_frame_id_by_signal_name(signal_name)
                    if not frameid:
                        raise Exception (f"Frame ID not found for signal: {signal_name}, please check TSP_config_data!")
                    if not frameid in send_data_frame_dic.keys():
                        
                        send_data_frame_dic[frameid] = {}
                        send_data_frame_dic[frameid][signal_name]   = value
                    else:
                        if signal_name in send_data_frame_dic[frameid].keys():
                            self.logger.warning(f"Signal {signal_name} already exists in frame {frameid}, overwriting value")
                        send_data_frame_dic[frameid][signal_name]   = value
            if not send_data_frame_dic:
                self.logger.warning(f"No valid signals found for {test_tag}, skipping this test")
                continue
            if len(lst_sig_data_name) != len(lst_signal_send_value) or  len(lst_sig_data_name) != len(lst_sig_data_expected)\
                or len(lst_signal_send_value) != len(lst_sig_data_expected):
                raise Exception(f"Data length mismatch for round {int_round}, please check TSP_config_data!")
            df_value_send = pd.DataFrame({
                '数据项名称': lst_sig_data_name,
                'SendValue': lst_signal_send_value,
                'ExpectedValue': lst_sig_data_expected,
                '数据项类型编码': lst_type_code,
                '数据项编码': lst_data_code,
            })
            df_value_send.to_excel(os.path.join(self.log_dir, f'df_send_{test_tag}.xlsx'),index=False)
            if not self.should_continue():
                self.logger.info("Test stopped by user: %s", test_tag)
                return 
            with open( f"send_data_frame_dic_{test_tag}.json", "w", encoding='utf-8') as file:
                json.dump(send_data_frame_dic, file, indent=4, ensure_ascii=False)
            #send combined signal
            self.send_message_by_frameid(send_data_frame_dic)
        
            if not self.should_continue():
                self.logger.info("Test stopped by user: %s", test_tag)
                return 
        
            #wait for 180s after send all msgs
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
                    self.result = self.query_data(self.query_lst)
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
                self.stop_tsmaster_cyclic_can_message()
                return
            self.stop_tsmaster_cyclic_can_message()
            self.Close_Paas_connection()    
            self.parse_result(df_value_send,test_tag)
        
    def run_can_test_one_signal(self):
        #run combined signal unvalid value
        testdata_one_signal_dic = self.get_test_data()[1]
        if not testdata_one_signal_dic or not self.query_lst: #dic :frameid: [(signalname, valuelist)]
            raise Exception("Get Test data failed")
        
        #get combined signal max round
        enum_tag = "enum"
        one_siggnal_maxround = int(self.df.query('value_tpye == @enum_tag')['max_value'].max())  #31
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
            send_data_frame_dic ={} ##  init round send data {frameid:{signalname1:value1,signalname2:value2,...},...}
            lst_sig_data_name = []
            lst_signal_send_value = []
            lst_sig_data_expected = []
            # int_lst = [0,1,2]
            # enmu_lst = [x for x in range(3,max_round+1)]
            # for int_round in range(3):
            # for int_round in range(2,3):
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
                frameid = super().get_frame_id_by_signal_name(signal_name)
                if not frameid:
                    raise Exception (f"Frame ID not found for signal: {signal_name}, please check TSP_config_data!")
                if not frameid in send_data_frame_dic.keys():
                    send_data_frame_dic[frameid] = {}
                else:
                    if signal_name in send_data_frame_dic[frameid].keys():
                        self.logger.warning(f"Signal {signal_name} already exists in frame {frameid}, overwriting value")
                    # send_data_frame_dic[frameid][signal_name]   = value_lst[int_round] 
                    # lst_signal_send_value.append(value_lst[int_round])
                send_data_frame_dic[frameid][signal_name]   = value_lst[int_round] 
                lst_signal_send_value.append(value_lst[int_round])
                if sig_data_name == "车辆状态":  # handle "车辆状态"
                    if value_lst[int_round] in [1,2,3,4]:
                        lst_signal_expected_value.append(1)
                    elif value_lst[int_round] in [0]:
                        lst_signal_expected_value.append(2)
                    elif value_lst[int_round] in [5]:
                        lst_signal_expected_value.append(3)
                elif sig_data_name in ["DC-DC状态"]:   
                    if value_lst[int_round] in [1,6]:
                        lst_signal_expected_value.append(2)
                    elif value_lst[int_round] in [3]:
                        lst_signal_expected_value.append(1)
                    elif value_lst[int_round] in [5]:
                        lst_signal_expected_value.append(254) 
                    elif value_lst[int_round] in [0,2,4,7]:
                        lst_signal_expected_value.append(255) 
                elif sig_data_name in ["DC-DC状态报警"]:   
                    if value_lst[int_round] in [1,2,3,4]:
                        lst_signal_expected_value.append(1)
                    else:
                        lst_signal_expected_value.append(0) 
                elif sig_data_name in ["绝缘报警"]:   
                    if value_lst[int_round] in [1,2]:
                        lst_signal_expected_value.append(1)
                    else:
                        lst_signal_expected_value.append(0) 
                        
                else:
                    lst_signal_expected_value.append(value_lst[int_round])
            if not send_data_frame_dic:
                self.logger.warning(f"No valid signals found for round {int_round}, skipping this round")
                continue
            if len(lst_sig_data_name) != len(lst_signal_send_value) :
                raise Exception(f"Data length mismatch for {test_tag}, please check TSP_config_data!")
            df_value_send = pd.DataFrame({
                '数据项名称': lst_sig_data_name,
                'SendValue': lst_signal_send_value,
                'ExpectedValue': lst_signal_expected_value,
                '数据项类型编码': lst_type_code,
                '数据项编码': lst_data_code,
            })
            df_value_send.to_excel(os.path.join(self.log_dir, f'df_send_{test_tag}.xlsx'),index=False)
            if not self.should_continue():
                self.logger.info("Test stopped by user: %s", test_tag)
                return 
            self.send_message_by_frameid(send_data_frame_dic)
            if not self.should_continue():
                self.logger.info("Test stopped by user during round %d", int_round)
                return
            # #debug start        
            # for item in lst_signal_name:
            #     if item not in list(self.df['信号名称']):
            #         self.logger.info (item)
            # #debug end 
            #wait for 180s after send all msgs
            self.logger.info(f'sent all messages of round:{int_round}, wait for the server for {self.time_wait_for_server} seconds')
            if not self.should_continue():
                return
            time.sleep(self.time_wait_for_server)
            if not self.should_continue():
                return
            self.logger.info(f'trying to login server to retrive data, round:{int_round}')
            self.result = None
            attempt = 0
            while attempt < 3:
                if not self.should_continue():
                    return
                try:
                    # self.login_and_scrape()
                    time.sleep(0.5)
                    self.result = self.query_data(self.query_lst)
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

    def query_data(self, query_lst):
        """Query data from server with enhanced logging and error handling"""
        self.logger.info("Starting server data query...")
        self.logger.debug(f"Query list contains {len(query_lst)} items")
        
        if not self.vin:
            error_msg = "VIN not set - cannot query server"
            self.logger.error(error_msg)
            raise ValueError(error_msg)
            
        try:
            start_time = time.time()
            self.logger.info(f"Querying data for VIN: {self.vin}")
            
            # Execute query through PaasWeb
            result = super().query_data(self.vin,query_lst,gb_data=True)
            
            if not result:
                error_msg = "Empty response from server"
                self.logger.error(error_msg)
                return None
                
            # Validate response structure
            if 'data' not in result or 'rows' not in result['data']:
                error_msg = "Invalid response format - missing data/rows"
                self.logger.error(f"{error_msg}. Response keys: {result.keys()}")
                return None
                
            duration = time.time() - start_time
            self.logger.info(f"Query completed in {duration:.2f} seconds")
            self.logger.debug(f"Response contains {len(result['data']['rows'])} rows")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Query data failed: {str(e)}")
            self.logger.debug("Traceback:", exc_info=True)
            return None
        
    def send_message_by_frameid(self,send_data_frame_dic):
        #send can message by frameid:sig_name_value_dic {frameid:{signalname1:value1,signalname2:value2,...}}
        for frameid, sig_name_value_dic in send_data_frame_dic.items():
            if not self.should_continue():
                self.logger.info("Test stopped by user during send message")
                return
            if not sig_name_value_dic: # skip frameid that has no value to send
                continue
            # msgid = int(frameid, 16)
            msgid = frameid
            self.message = self.database.get_message_by_frame_id(msgid)
            data = self.generate_can_message_by_dic(sig_name_value_dic)
            self.logger.info (f'trying to send msg id:{frameid},value:{data}, send type: {self.message.send_type}')
            if self.message.send_type in ['Cycle','CA','CE'] :
                try:
                    self.send_tsmaster_can_message_cyclic(msgid=self.message.frame_id,data=data,period=self.message.cycle_time)
                    time.sleep(1)
                except:
                    self.logger.warning (f'send msg: {msgid} failed! message send type: {self.message.send_type}')
                    continue
            else:
                try:
                    self.send_tsmaster_can_message(msgid=self.message.frame_id,data=data)
                    time.sleep(1)
                except:
                    self.logger.warning (f'send msg: {frameid} failed! message send type: {self.message.send_type}')
                    continue

    def generate_can_message_by_dic(self, signal_value_dic):
        msg_data={}
        # 设置信号值
        for signal in self.message.signals:
            if signal.name in signal_value_dic.keys():
                raw_value = signal_value_dic[signal.name]
                if "." in str(raw_value):
                    value = float(raw_value)
                else:
                    value = int(raw_value)
            else:
                value = 0
            msg_data[signal.name] = value

        # if self.message.frame_id == 416: # 0x1A0，ME11电源模式
        #     if not "BCM_SysPwrMode" in signal_value_dic.keys(): 
        #         msg_data["BCM_SysPwrMode"] = 2
        #     msg_data["BCM_SysPwrModeV"] = 1

        # if self.message.frame_id == 491: # 0x1EB
        #     if not "HU_vSetDis" in signal_value_dic.keys():
        #         msg_data["HU_vSetDis"] = 30 # 该信号的最小值为30

        # 编码报文
        encoded_data = self.message.encode(msg_data)
        return encoded_data
    
    def parse_result(self,df_send, tag):
        # result
        result_sig_lst = []
        result_sig_data_name_lst = []
        result_value_lst = []
        result_displayvalue_lst = []
        # Validate result structure
        if not isinstance(self.result, dict):
            self.logger.warning("Result is not a dictionary")
            return  None
        if 'data' not in self.result or 'rows' not in self.result['data']:
            self.logger.warning("Missing required 'data.rows' in result")
            return  None
            
        if not self.result['data']['rows']:
            self.logger.warning("Empty rows in result data")
            return  None
        TIMESTAMP = self.result['data']['rows'][0].get("parseResult", []).get("parseDetails", [])[0].get("value", None)
        # Safely access protocolData
        data = self.result['data']['rows'][0].get("parseResult", []).get("subParseRestults", [])
        if not data:
            self.logger.warning("No subParseRestults found in result")
            return None
        
        if not os.path.exists(self.output_path):
            os.makedirs(self.output_path)
        #save retrieved data to file:
        with open(os.path.join(self.log_dir, f"retrieved_data_{tag}.json"), "w") as file:
            json.dump(self.result, file, indent=4, ensure_ascii=False)
            self.logger.info(f'retrieved data saved to {os.path.join(self.log_dir, f"retrieved_data_{tag}.json")}')

        # data = self.result['data']['rows'][0]["protocolData"]
        for row in df_send.itertuples():
            # query dic
            sig_data_name = row.数据项名称
            sig_data_code = row.数据项编码
            sig_data_expected_value = row.ExpectedValue
            type_code = row.数据项类型编码
            found_flag = False
            # if not sig_data_name in DataItem_lst:
            #     self.logger.info(f"DataItem {sig_data_name} not in this test: {tag}, skip it")
            #     continue
            for item in data:
                # 在json_list中查找匹配的JSON对象
                #{'hex': None, 'code': '0x01', 'name': '整车数据', 'name_i18n': None, 'bitLength': None, 'header': None, 'parseDetails': [{...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}, {...}], 'parseDetailGroups': None, 'subParseRestults': None, 'exceptionFlag': False, 'maySkip': True, 'headerDetails': None, 'arrayFlag': False}
                if item["code"] == type_code:
                    
                    # if type_code == '0x08':  # skip type_code 0x08, which is for combined signal
                    #     print('skip 0x08')
                    subitems = item.get("parseDetails", []) if type_code not in ['0x08','0x02','0x09'] else item.get("parseDetailGroups", [])[0]
                    for subitem in subitems:
                        if subitem["code"].strip() == sig_data_code.strip():
                            # print (f"found {sig_data_name} in {tag}")
                            # result_sig_lst.append(subitem)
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
            
        # df_value_result = pd.DataFrame({
        #     '数据项名称': result_sig_data_name_lst,
        #     'RetrievedValue': result_value_lst,
        #     'RetrievedDisplayValue': result_displayvalue_lst
        # }) 
        df_send['RetrievedValue'] = result_value_lst
        df_send['RetrievedDisplayValue'] = result_displayvalue_lst
        # df_send.to_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'),index=False)
        # new_df = pd.merge(df_send, df_value_result, on='数据项名称', how='left')
        # new_df.to_excel(os.path.join(self.log_dir, f'new_df_{tag}.xlsx'),index=False)
        # new_df.to_excel(f'newdf_{tag}.xlsx')
        result_df = pd.merge(df_send, self.df, on=['数据项名称',"数据项类型编码","数据项编码"], how='inner').sort_values(by=["数据项类型编码","数据项类型名称"])
        result_df = result_df.replace(np.nan, None) #treat nan as None
        
        # keep the original order of df_Receive columns and append additional columns from df_send
        # Get the original column order from df_Receive
        receive_order = self.df.columns.tolist()

        # Get additional columns from df_send that aren't in df_Receive
        additional_cols = [col for col in df_send.columns 
                        if col not in self.df.columns]
        
        # Reorder the merged DataFrame:
        new_order = additional_cols + receive_order 
        cols = ['数据项名称'] + [col for col in new_order if col != '数据项名称']
        # Select columns in the new order
        result_df = result_df[cols]
        result_df['数据采集时间'] = [TIMESTAMP] * len(result_df)  # Add timestamp column
        # result_df.to_excel(os.path.join(test_data_path, f'temp_result_df_{tag}.xlsx'))
        # append test result State
        test_result_lst = []
        for row in result_df.itertuples():
            expected_value = row.ExpectedValue
            receivevalue = row.RetrievedValue
            RetrievedDisplayValue = row.RetrievedDisplayValue
            value_tpye =row.value_tpye
            enum_data =row.GB要求
            # RetrievedDisplayValue = RetrievedDisplayValue.strip() if RetrievedDisplayValue else RetrievedDisplayValue
            signal_name = row.信号名称
            sig_type_name = row.数据项类型名称
            sig_data_name = row.数据项名称
            # print (sig_data_name)
            if receivevalue == None or RetrievedDisplayValue == None:
                test_result_lst.append('Fail') # mark fail if no value received
                continue
            if sig_data_name in ["ICCID","可充电储能子系统数","可充电储能系统编码长度","可充电储能系统编码",'累积里程']:    
                test_result_lst.append('Pass') # skip these signals, they are not used in test
                continue
            if '列表' in sig_data_name or sig_data_name in ['可充电储能子系统各温度探针检测到的温度值','单体电池电压']:    
                test_result_lst.append('Pass'if int(expected_value) in RetrievedDisplayValue else 'Fail') # 
                continue
            # if "combined" in tag:  #skip combined signal
            #     sendvalue = row.ExpectedValue
            # else:
            #     sendvalue = row.SendValue
            if  value_tpye in ['int']:
                if '电池单体电压' in sig_data_name:    
                    test_result_lst.append('Fail' if not math.isclose(expected_value/1000,RetrievedDisplayValue,rel_tol=1e-1) else 'Pass') #电池单体电压最小单位为mV, but display value is V
                    continue
                if re.match("^-*[0-9]+",str(RetrievedDisplayValue)):
                    test_result_lst.append('Fail' if int(expected_value)!=int(RetrievedDisplayValue) else 'Pass') #data frame treat int as float if not specifiy each int value.
                else:
                    test_result_lst.append('Fail')
            elif value_tpye in ['float']:
                if re.match('^[\d-].*', str(RetrievedDisplayValue)):
                    if sig_data_name in ['绝缘电阻']:    
                        test_result_lst.append('Fail' if 1000*expected_value!=RetrievedDisplayValue else 'Pass')  #绝缘电阻 is in KOhm in TSP, but MOhm in expected value
                        continue
                    test_result_lst.append('Fail' if not math.isclose(expected_value,float(RetrievedDisplayValue),rel_tol=1e-1) else 'Pass')
                else:
                    test_result_lst.append('Fail')
            elif value_tpye in ['enum']:
                if enum_dic := self.creat_dic(enum_data):
                    hex_str = f"0x{int(expected_value):X}"
                    RetrievedDisplayValue = RetrievedDisplayValue.strip('：')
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
        # self.temp_resultfile = os.path.join(path,'paas_CAN_Test_result_all_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx')
        if not os.path.exists(self.temp_resultfile):
            df_empty= pd.DataFrame()
            df_empty.to_excel(self.temp_resultfile, sheet_name='Summary', index=False)
        # else:
        # excelfilename = f'paas_CAN_Test_result_{tag}_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx'
        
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
        # file = file.replace('.xlsx','_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx')
        self.test_result_file = os.path.join(self.output_path,'TSP_CAN_GB_Test_Result_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx')
        wb.save(self.test_result_file)
        self.logger.info(f'finished summary generation, saved summary to file: {self.test_result_file}')
    
    def run_test_all(self):
        self.run_can_test()
        if not self.should_continue():
            self.logger.info("Test stopped by user during test all")
            return
        self.run_can_test_combined_signal()
        self.add_summary()
    def run_test_all_temp(self):
        self.run_can_test_combined_signal()
    
    def re_generate_report(self):
        
        for i in range(10):
            tag = f"combined_{i}"
            print(f"Processing tag: {tag}")
            self.result = json.load(open(os.path.join(self.log_dir, f'retrieved_data_{tag}.json'), 'r', encoding='gbk'))
            if not self.result:
                self.logger.warning(f"No result found for tag: {tag}, skipping report generation")
                continue
            df = pd.read_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'))
            self.parse_result(df, tag=tag)
        
        for i in range(8):
            tag = f"round_{i}"
            print(f"Processing tag: {tag}")
            self.result = json.load(open(os.path.join(self.log_dir, f'retrieved_data_{tag}.json'), 'r', encoding='gbk'))
            df = pd.read_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'))
            self.parse_result(df, tag=tag)
        self.add_summary()

if __name__ == "__main__":
    DbcFilePath = "./dbc/ME11.dbc"
    test_db = CANTest_All()
    DbcFilePath1 = 'dbc\E99项目整车网络通信协议-V6.7-EVCAN_CCM.dbc'
    DbcFilePath2 = 'dbc\E99项目整车网络通信协议-V6.7-BodyCAN_CCM.dbc'
    # DbcFilePath3 = 'dbc\E99项目整车网络通信协议-V6.7-EVCAN_CCM.dbc'
    test_db.load_dbc(DbcFilePath1,DbcFilePath2)
    test_db.connect_tsmaster()
    test_db.read_test_data("paas_config\TSP_Test_Config_Data_EV48_with_attr.xlsx")
    # test_db.get_test_data()
    test_db.run_can_test_combined_signal()
    # test_db.run_can_test_one_signal()
    # test_db.add_summary()
    
    # test_db.run_test_all()
    # test_db.re_generate_report()
    # test_db.run_can_test()
    # test_db.run_can_test_combined_signal()
    # test_db.disconnect_tsmaster()
    