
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

class CANTest(DbcParser, TSMasterController, PaasWeb):
    def __init__(self,log_queue=None):
        DbcParser.__init__(self)
        TSMasterController.__init__(self)
        PaasWeb.__init__(self)
        # Initialize logging
        self.curpath = os.path.dirname(__file__)
        # self.output_path = os.path.join(self.curpath, 'TSP_CAN_Test_Result')
        self.output_path = os.path.join(os.path.expanduser('~'), 'TSP_CAN_Test_Result')
        self.log_dir = os.path.join(self.output_path, "test_data")
        self.test_result_file = None
        if not os.path.exists(self.log_dir):
            os.makedirs(self.log_dir, exist_ok=True)
        # self.temp_resultfile = None
        self.temp_resultfile = os.path.join(self.log_dir,'temp_TSP_CAN_Test_result_all.xlsx')
        self.log_file = os.path.join(self.log_dir, "test.log")
        self.log_queue = log_queue or queue.Queue()
        self._setup_logging()
        self.test_data_lst = []
        self.df = None
        self.combined_sig_dic={}
        self.query_lst = []
        self.time_wait_for_server = 19
        # Add stop event flag
        self._stop_event = threading.Event()
        self.vin = "ME11ERE19ST011731"  
        # # Redirect stdout and stderr to our logger
        # sys.stdout = self.LoggerWriter(self.log_queue, logging.INFO)
        # sys.stderr = self.LoggerWriter(self.log_queue, logging.ERROR)
        # self.logger.info("Logging system initialized")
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
        sys.stdout = self.LoggerWriter(self.logger.info)
        sys.stderr = self.LoggerWriter(self.logger.error)
        
        self.logger.info("Logging system initialized")
        self.logger.info(f"Log file: {self.log_file}")
    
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

    def get_test_data(self):
        '''
        argument:company_data_type, str , A0 -AB
        generate service msg test data and start to test
        '''
        #read test data
        # usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID","value_tpye","resolution","min_value","max_value"]        
        self.logger.info("Generating test data...")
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
        query_list =[]
        sig_data_list = []
        self.combined_sig_dic={} #combined signal (valid,falt,fbsignal,etc.)
        self.signal_value_type_dic ={}
        for type_code in type_code_list:
            sig_query_dic = {}
            sig_data_dic = {}
            df_type_code = self.df.query('数据项类型编码 == @type_code')
            if len(df_type_code.index) == 0:
                self.logger.warning(f"No data found for type code: {type_code}")
                break
            type_name = df_type_code.at[df_type_code.index[0],"数据项类型名称"]
            sig_data_dic ["type_code"] = type_code
            sig_data_dic ["type_name"] = type_name
            sig_query_dic ["type_code"] = type_code
            sig_query_dic ["type_name"] = type_name
            sig_query_dic ["child"] = []
            frame_id_list = list(df_type_code["CAN_ID"].unique())
            sig_data_dic["frame"] = {}
            for frameid in frame_id_list:
                sig_data_dic["frame"][frameid] = {}
                df_type_code_frame = df_type_code.query('CAN_ID == @frameid')
                df_type_code_frame.reindex()
                for row in df_type_code_frame.itertuples():
                    # query dic
                    signal_name_values_dic = {}  # value dic {sianalname:valuelist}
                    sig_name = row.信号名称
                    value_type =  row.value_tpye
                    resolution = row.resolution
                    min_value = row.min_value
                    max_value = row.max_value
                    sig_data_code = row.数据项编码
                    sig_data_name = row.企标名称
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
                    sig_data_dic["frame"][frameid][sig_name] = sig_value_lst #used for test group all 
                    
                    #handle combinedsignal
                    if not sig_data_code: 
                        continue
                    if 'combined:' in sig_data_code:
                        # temp  = sig_data_code.strip('combined:').split(',')
                        temp = re.match('^combined:(.*)$', sig_data_code).group(1)
                        combined_sig_lst  = temp.split(',')
                        self.combined_sig_dic[sig_name]= combined_sig_lst  #used for combined signal test only
                    else:
                        child_dic = {
                            "sig" : sig_name,
                            "sig_code":sig_data_code,
                            "sig_name":sig_data_name
                        }
                        sig_query_dic ["child"].append(child_dic)
                    # signal_name_values_dic[sig_name] = sig_value_lst
                    # self.signal_value_type_dic[sig_name] =  value_type #used for test group enmu 
            sig_data_list.append(sig_data_dic)  #{frameid:[signalname ,sig_value_lst]}
            query_list.append(sig_query_dic)  # {}
        if query_list and sig_data_list:
            # with open("testdata.txt",'w') as f:
            #     for item in sig_data_list:
            #         f.write(str(item))
            # with open("querydata.txt",'w') as f:
            #     f.write(str(query_list))
            return sig_data_list, query_list
        else:
            error_msg = "Get Test data failed - no valid data found"
            self.logger.error(error_msg)
            return None

        
    def run_can_test(self):
        self.reset_stop_flag()  # Reset at start
        self.logger.info("Starting Normal Signal test...")
        self.test_data_lst,self.query_lst = self.get_test_data()
        # with open(os.path.join(self.output_path, "test_data",'query_lst.txt'),'w',encoding="utf-8") as f:
        #     for item in self.query_lst:
        #         f.write(str(item))
        #         f.writelines('\n')
        if not self.test_data_lst or not self.query_lst: #dic :frameid: [(signalname, valuelist)]
            raise Exception("Get Test data failed")
        enum_tag = 'enum'
        max_round = int(self.df.query('value_tpye == @enum_tag')['max_value'].max())  #31
        # int_lst = [0,1,2]
        # enmu_lst = [x for x in range(3,max_round+1)]
        # for int_round in range(3):
        # for int_round in range(2,3):
        for int_round in range(max_round+1):
            # self.set_system_power_on()
            if not self.should_continue():
                self.logger.info("Test stopped by user during round %d", int_round)
                return
            test_tag = f'round_{int_round}'
            self.logger.info(f'starting test:{test_tag}')
            lst_signal_name =[]
            lst_signal_send_value =[]
            send_data_frame_dic ={} ##   {frameid:{signalname1:value1,signalname2:value2,...},...}
            parsed_frame_id_lst = []
            for test_data in self.test_data_lst:  
                '''
                #'0x174': [{
                'FCM_ABALevel': [1.0, 0.0, 7.0]
                }, {
                    'FCM_ABAReq': [0, 1]
                }, {
                    'FCM_ABPReq': [0, 1]
                }...]
                '''
                
                type_code =  test_data ["type_code"]
                type_name =  test_data["type_name"]
                for frameid, signal_value_dic in test_data["frame"].items():
                    #incase frameid appeared in perior type 
                    if not frameid in parsed_frame_id_lst:
                        send_data_frame_dic[frameid] = {}
                    # sig_name_value_dic = {}
                    # msg_signal_value_pairs = []
                    for sig_name,value_lst in signal_value_dic.items():
                        # make sure combined signal is vaild
                        if sig_name in self.combined_sig_dic.keys():
                            lst = self.combined_sig_dic[sig_name]
                            '''
                            lst: [0xFF, signal_name]
                            '''
                            index = 0
                            while index <len(lst): #max value  of combined signal is 3
                                if not lst[index].startswith('0x'):  #lst :[0xFF,signalname[,0xFF]], found the combined signal valid value
                                    break
                                index+=1
                            sendvalue = index 
                            send_data_frame_dic[frameid][sig_name] = sendvalue
                            lst_signal_name.append(sig_name)  # record combined signal value, don't mark them in reuslt.
                            lst_signal_send_value.append(sendvalue)    
                        elif len(value_lst) <  int_round + 1:  #skip value_lst length < round +1
                            continue
                        else:
                            sendvalue = value_lst[int_round] if  sig_name not in ['AC_EnvirTempV'] else 1  #make sure AC_EnvirTempV is valid.
                            send_data_frame_dic[frameid][sig_name] = sendvalue
                            lst_signal_name.append(sig_name)
                            lst_signal_send_value.append(sendvalue)
                            # msg_signal_value_pairs.append(sig_name_value_dic)
                            # test_result.append([type_code,type_name,frameid,sig_name,value_lst[j]])
                    parsed_frame_id_lst.append(frameid)
            
            df_value_send = pd.DataFrame({
                '信号名称': lst_signal_name,
                'SendValue': lst_signal_send_value
            })        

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
                    self.login_and_scrape()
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
            self.parse_result(df_value_send,tag=test_tag)
            self.stop_tsmaster_cyclic_can_message()
            self.Close_Paas_connection()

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
            result = super().query_data(self.vin,query_lst)
            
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
            msgid = int(frameid, 16)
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

    def run_can_test_combined_signal(self):
        
        test_tag = 'combined'
        self.logger.info(f'starting test:{test_tag}')
        #run combined signal unvalid value
        self.test_data_lst,self.query_lst = self.get_test_data()
        if not self.test_data_lst or not self.query_lst: #dic :frameid: [(signalname, valuelist)]
            raise Exception("Get Test data failed")
        lst_signal_name =[]
        lst_combined_name =[]
        lst_signal_send_value =[]
        send_data_frame_dic ={} ##   {frameid:{signalname1:value1,signalname2:value2,...},...}
        # self.set_system_power_on()
        for test_data in self.test_data_lst:  
            if not self.should_continue():
                self.logger.info("Test stopped by user during combined signal test")
                return
            '''
            #'0x174': [{
            'FCM_ABALevel': [1.0, 0.0, 7.0]
            }, {
                'FCM_ABAReq': [0, 1]
            }, {
                'FCM_ABPReq': [0, 1]
            }...]
            '''
            type_code =  test_data ["type_code"]
            type_name =  test_data["type_name"]
            for frameid, signal_value_dic in test_data["frame"].items():
                if not self.should_continue():
                    self.logger.info("Test stopped by user during combined signal test")
                    return
                # msgid = int(frameid, 16)
                # self.message = self.database.get_message_by_frame_id(msgid)
                sig_name_value_dic = {}
                send_data_frame_dic[frameid]={}
                # msg_signal_value_pairs = []
                for sig_name,value_lst in signal_value_dic.items():
                    if not self.should_continue():
                        self.logger.info("Test stopped by user during combined signal test")
                        return
                    if not sig_name in self.combined_sig_dic.keys():
                        continue
                    lst = self.combined_sig_dic[sig_name]
                    '''
                    lst: [0xFF, signal_name]
                    '''

                    #choose unvalid value
                    index = 0
                    index_sig_name = 0
                    invalid_value, combinedsignalname = None,None
                    while index <len(lst): #max value  of combined signal is 2
                        if lst[index].startswith('0x'):  #lst :[0xFF,signalname[,0xFF]]
                            invalid_value = lst[index]
                            break
                        index+=1
                    while index_sig_name <len(lst): #max value  of combined signal is 2
                        if '_' in lst[index_sig_name]:  #get combined signal
                            combinedsignalname = lst[index_sig_name]
                            break
                        index_sig_name+=1
                    if not invalid_value:  #combined:BCM_LowBeamSta,BCM_LowBeamSta
                        self.logger.warning (f'skipped signal:{sig_name}')
                        continue
                    if not combinedsignalname:
                        self.logger.warning (f'combined signal:{sig_name} data error, please check TSP_config_data !')
                        continue
                    send_data_frame_dic[frameid][sig_name] = index #used for send index as invalid value 
                    lst_signal_name.append(combinedsignalname) #used for prase value 
                    lst_signal_send_value.append(int(invalid_value,16))#used for prase value
                    lst_combined_name.append(f'{sig_name}:0x{index}') #used for prase value 
                    # msg_signal_value_pairs.append(sig_name_value_dic)
                    # test_result.append([type_code,type_name,frameid,sig_name,value_lst[j]])
        if not self.should_continue():
            self.logger.info("Test stopped by user: %s", test_tag)
            return 
        self.send_message_by_frameid(send_data_frame_dic)
        
        if not self.should_continue():
            self.logger.info("Test stopped by user: %s", test_tag)
            return 
        df_value_send = pd.DataFrame({
            '信号名称': lst_signal_name,
            'SendValue': lst_signal_send_value,
            'CombinedSignal:value': lst_combined_name,
        })
        # self.logger.warning(f'filtered combined signal:{self.combined_sig_dic.keys()}')
        # self.logger.warning(f'filtered combined target signal:{lst_signal_name}')

        #wait for 180s after send all msgs
        self.logger.info(f'sent all messages of combined signal, wait for the server for {self.time_wait_for_server} seconds')
        time.sleep(self.time_wait_for_server)
        self.logger.info(f'trying to login server to retrive data')
        attempt = 0
        self.result = None
        while attempt < 3:
            if not self.should_continue():
                self.logger.info("Test stopped by user during combined signal test")
                return
            try:
                self.login_and_scrape()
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
        self.parse_result(df_value_send,test_tag)
        self.stop_tsmaster_cyclic_can_message()
        self.Close_Paas_connection()
    
    def set_system_power_on(self):
        self.message = self.database.get_message_by_frame_id(416)
        sig_data = {}
        sig_data["BCM_SysPwrMode"] = 2
        sig_data["BCM_SysPwrModeV"] = 1
        data = self.generate_can_message_by_dic(sig_data)
        self.send_tsmaster_can_message_cyclic(msgid=416,data=data,period=self.message.cycle_time)
        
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

        if self.message.frame_id == 491: # 0x1EB
            if not "HU_vSetDis" in signal_value_dic.keys():
                msg_data["HU_vSetDis"] = 30 # 该信号的最小值为30

        # 编码报文
        encoded_data = self.message.encode(msg_data)
        return encoded_data
    
    def parse_result(self,df_send, tag):
        # result
        result_sig_lst = []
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
            
        # Safely access protocolData
        data = self.result['data']['rows'][0].get("protocolData", [])
        if not data:
            self.logger.warning("No protocolData found in result")
            return None
        
        if not os.path.exists(self.output_path):
            os.makedirs(self.output_path)
        #save retrieved data to file:
        with open(os.path.join(self.log_dir, f"retrieved_data_{tag}.json"), "w") as file:
            json.dump(self.result, file, indent=4, ensure_ascii=False)

        # data = self.result['data']['rows'][0]["protocolData"]
        for row in self.df.itertuples():
            # query dic
            sig_name = row.信号名称
            sig_data_code = row.数据项编码
            sig_data_name = row.企标名称
            sig_value_type = row.value_tpye
            if sig_name not in list(df_send['信号名称']): 
                continue
            for item in data:
                # 在json_list中查找匹配的JSON对象
                # {
                #         "value": 0,
                #         "displayValue": "无效",
                #         "code": "actualVehicleDrivingMode1",
                #         "name": "车辆实际驾驶模式1",
                #     }
                if item["code"] == sig_data_code:
                # if item["code"] == sig_data_code and item["name"] == sig_data_name:
                    result_sig_lst.append(sig_name)
                    result_value_lst.append(item["value"])
                    result_displayvalue_lst.append(item["displayValue"])
                    break
        df_value_result = pd.DataFrame({
            '信号名称': result_sig_lst,
            'RetrievedValue': result_value_lst,
            'RetrievedDisplayValue': result_displayvalue_lst
        }) 
        df_send.to_excel(os.path.join(self.log_dir, f'df_send_{tag}.xlsx'),index=False)
        new_df = pd.merge(df_send, df_value_result, on='信号名称', how='left')
        # new_df.to_excel(f'newdf_{tag}.xlsx')
        result_df = pd.merge(new_df, self.df, on='信号名称', how='left').sort_values(by=["数据项类型编码","CAN_ID"])
        result_df = result_df.replace(np.nan, None) #treat nan as None
        # result_df.to_excel(os.path.join(test_data_path, f'temp_result_df_{tag}.xlsx'))

        # append test result State
        test_result_lst = []
        for row in result_df.itertuples():
            sendvalue = row.SendValue
            receivevalue = row.RetrievedValue
            RetrievedDisplayValue = row.RetrievedDisplayValue
            RetrievedDisplayValue = RetrievedDisplayValue.strip() if RetrievedDisplayValue else RetrievedDisplayValue
            signal_name = row.信号名称
            sig_type_name = row.数据项类型名称
            sig_can_id = row.CAN_ID
            value_tpye =row.value_tpye
            enum_data =row.企标要求
            if 'combined' in tag:  #skip mark combined signal 
                test_result_lst.append('Fail' if sendvalue != receivevalue else 'Pass') #
                continue
            if 'round_' in tag and signal_name in self.combined_sig_dic.keys():  #skip mark combined signal 
                test_result_lst.append('N/A')
            elif sig_type_name in ['终端系统'] or sig_can_id in ['0x30A','0x30B','0x30C','0x30D']: #skip EVENT FRAME TYPE
                test_result_lst.append('N/A')
            elif not RetrievedDisplayValue:
                test_result_lst.append('Fail')
            elif value_tpye in ['int']:
                if signal_name in ["AC_leftTempValue"]:
                    test_result_lst.append('Pass' if sendvalue == receivevalue else 'Fail')
                    continue
                if signal_name in ["BMS_ErrTabIndex"]:
                    test_result_lst.append('Pass' if sendvalue in receivevalue else 'Fail')
                    continue
                if re.match("^-*[0-9]+$",RetrievedDisplayValue):
                    test_result_lst.append('Fail' if int(sendvalue)!=int(RetrievedDisplayValue) else 'Pass') #data frame treat int as float if not specifiy each int value.
                else:
                    test_result_lst.append('Fail')
            elif value_tpye in ['float']:
                # if signal_name in ["AC_EnvirTemp"] and tag == 'round_0':
                #     test_result_lst.append('Pass')
                #     continue
                if signal_name in ["TPMS_PressureValue_FL","TPMS_PressureValue_FR","TPMS_PressureValue_RL","TPMS_PressureValue_RR"]:
                    test_result_lst.append('Fail' if  RetrievedDisplayValue != '无效' or receivevalue != 255 else 'Pass')
                    continue
                if signal_name in ["ESC_VehicleSpeed"] and sendvalue > 220:
                    test_result_lst.append('Fail' if  RetrievedDisplayValue != '无效' else 'Pass')
                    continue
                if re.match('^[\d-].*', RetrievedDisplayValue):
                    test_result_lst.append('Fail' if not math.isclose(sendvalue,float(RetrievedDisplayValue),rel_tol=1e-5) else 'Pass')
                else:
                    test_result_lst.append('Fail')
            # elif value_tpye in ['float']:
            #     test_result_lst.append('Fail' if float(sendvalue) != float(RetrievedDisplayValue) else 'Pass')
            else:
                if enum_dic := self.creat_dic(enum_data):
                    hex_str = f"0x{int(sendvalue):X}"
                    RetrievedDisplayValue = RetrievedDisplayValue.strip('：')
                    if hex_str in enum_dic.keys():
                        test_result_lst.append('Fail' if int(sendvalue) != receivevalue or enum_dic[hex_str]!=RetrievedDisplayValue else 'Pass')
                    else:
                        test_result_lst.append('Fail' if int(sendvalue) != receivevalue else 'Pass')
                else:
                    test_result_lst.append('Fail')
        # result_df['Result'] = test_result_lst
        loc =  5 if 'combined' in tag else 4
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
            if sheet_name.startswith("round_") or sheet_name=='combined':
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
                    signal_name = row.信号名称
                    signal_result = row.Result
                    if signal_result =='Fail'and signal_name not in failed_sig_lst:
                        # testsuit_failed_sig_lst = testsuit_failed_sig_lst + f',{signal_name}'
                        testsuit_failed_sig_lst.append(signal_name)
                        failed_sig_lst.append(signal_name)
                if testsuit_failed_sig_lst:
                    for i in range(0,len(testsuit_failed_sig_lst)):
                        testsuit_failed_sig_lst[i] = f'({i+1})' + testsuit_failed_sig_lst[i]
                # 记录结果
                results.append({
                    "Test Suit": sheet_name,
                    "Pass Count": pass_count,
                    "Fail Count": fail_count,
                    "Total Count": total_relevant,
                    "Pass Rate (%)": pass_percentage,
                    "New Fail Signal": ';'.join(testsuit_failed_sig_lst)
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
        self.test_result_file = os.path.join(self.output_path,'TSP_CAN_Test_result_' + time.strftime("%Y_%m_%d_%H%M", time.localtime()) +'.xlsx')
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
        lst = [f'round_{i}' for i in range(33)]+['combined']
        self.read_test_data('paas_config/paas_config_data_all_squenced.xlsx')
        self.get_test_data()
        for item in lst:
            df_send = pd.read_excel(os.path.join(self.log_dir, f'df_send_{item}.xlsx'))
            self.result = json.load(open(os.path.join(self.log_dir, f'retrieved_data_{item}.json'), 'r', encoding='gbk'))
            self.parse_result(df_send, tag=item)
        self.add_summary()

if __name__ == "__main__":
    DbcFilePath = "./dbc/ME11.dbc"
    test_db = CANTest()
    # test_db.read_test_data("./paas_config/paas_config_data_all_squenced_May_08.xlsx")
    # test_db.get_test_data()
    # test_db.connect_tsmaster()
    # test_db.load_dbc(DbcFilePath)
    # test_db.run_test_all()
    test_db.re_generate_report()
    # test_db.run_can_test()
    # test_db.run_can_test_combined_signal()
    # test_db.disconnect_tsmaster()
    