import json
import logging
import os
import re
import time
import cantools
import numpy as np
import pandas as pd
from TSMasterController import TSMasterController

class DbcParser(TSMasterController):
    def __init__(self):
        super().__init__()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.info(f"Initialized {self.__class__.__name__}")
        # self.message = None
        self.can_channel_id = 0 # default channel id
        self.database1 = None
        self.database2 = None
        self.database3 = None
        self.load_dbc('dbc\E99项目整车网络通信协议-V6.7-EVCAN_CCM.dbc',
                      'dbc\E99项目整车网络通信协议-V6.7-BodyCAN_CCM.dbc',
                      'dbc\E99项目整车网络通信协议-V6.7-ChassisCAN_CCM.dbc')
        
    # 加载DBC文件
    def load_dbc(self, dbc_file, dbc_file2, dbc_file3 = None):
        """
        加载DBC文件
        
        :param dbc_file: 待加载的DBC文件的完整路径
        """
        self.database1 = cantools.db.load_file(dbc_file, encoding='gbk')
        self.database2 = cantools.db.load_file(dbc_file2, encoding='gbk')
        self.database3 = cantools.db.load_file(dbc_file3, encoding='gbk')

    def verify_signal_value_from_received_message(self, can_id:str, can_datas:list, signal_name:str, expected_signal_value:int):
        """
        从 CAN 报文中获取指定信号名称的值并进行验证。
        
        :param can_id: 要过滤出来的消息id, 16进制字符串形式，0x不用写，比如：1A0
        
        :param can_datas: 接收到的 CAN 报文（bytes 或 bytearray）组成的列表
        
        :param signal_name: 期望获取的信号名称（str）

        :param expected_signal_value: 期望获取的信号要验证的值
        
        :return: 找打对应的信号名称的期望值返回True，否则返回False
        """
        frame_id = eval('0x' + can_id)

        singal_values = []
        
        for data in can_datas:
            # 解码 CAN 报文
            decoded_message = self.database.decode_message(frame_id, data, decode_choices=False)
            print(decoded_message)

            # 获取指定信号的值
            if signal_name in decoded_message:
                singal_values.append(int(decoded_message[signal_name]))
            else:
                raise ValueError(f"信号名称 '{signal_name}' 不存在于报文中")

        print(singal_values)
        
        if int(expected_signal_value) in singal_values:
            return True
        else:
            return False

    def generate_can_message_by_signal_name(self,  *args, **kwargs):
        """
        通过信号名和信号值来生成待发送的报文。

        有2种情况：
        一、只提供1组信号名和信号值；
        二、提供2组或以上信号名和信号值，这种情况下，信号名必须是同一报文ID下面的，否则会报错
        
        :param args: 信号名称和值的键值对，例如：'signal1', value1, 'signal2', value2, ...
        信号要发送的物理值，必需是十进制数
        
        :param kwargs: SysPwrMode=True ,当messageID = 416 且SysPwrMode不在信号列表内时,是否设置系统电源模式为ON, default:True
        
        :param kwargs: SysPwrMode=True ,当messageID = 416 且SysPwrMode不在信号列表内时,是否设置系统电源模式为ON, default:True
        
        :return: 封装后的消息id, 数据，周期值
        """
        msg_data = {}
        message = None
        channel_id = 0 # default channel id
        channel_id = 0 # default channel id
        # 遍历所有报文，查找包含该信号的报文
        for msg in self.database.messages:
            if args[0] in msg.signal_tree:
                message = msg
                channel_id = 0
                channel_id = 0
                break
        if not message:
            print(f'{args[0]} not found in dbc1,tring to find it in dbc2')
            for msg in self.database2.messages:
                if args[0] in msg.signal_tree:
                    message = msg
                    channel_id = 1
                    break
        if not message:
            print(f'{args[0]} not found in dbc2,tring to find it in dbc3')
            for msg in self.database3.messages:
                if args[0] in msg.signal_tree:
                    message = msg
                    channel_id = 2
                    break
        if not message:
            print(f'{args[0]} not found in dbc1,tring to find it in dbc2')
            for msg in self.database2.messages:
                if args[0] in msg.signal_tree:
                    message = msg
                    channel_id = 1
                    break
        if not message:
            print(f'{args[0]} not found in dbc2,tring to find it in dbc3')
            for msg in self.database3.messages:
                if args[0] in msg.signal_tree:
                    message = msg
                    channel_id = 2
                    break
        if not message:
            # print(f"信号名{signal_name}未找到")
            raise Exception("信号名未找到")

##        # 打印报文信息  
##        print(f"Message Name: {message.name}")  
##        print("Message ID: {}".format(hex(message.frame_id)))
##        print(f"Message Period: {message.cycle_time}")
##        print(f"Message DLC: {message.length}")
        
        # 设置信号值
        for signal in message.signals:
            if signal.name in args[::2]:
                raw_value = args[args.index(signal.name) + 1]
                if "." in str(raw_value):
                    value = float(raw_value)
                else:
                    value = int(raw_value)
            else:
                value = 0
             
            msg_data[signal.name] = value
        powermode = True
        if 'SysPwrMode' in kwargs.keys():
            powermode = kwargs['SysPwrMode']
        powermode = True
        if 'SysPwrMode' in kwargs.keys():
            powermode = kwargs['SysPwrMode']
        if message.frame_id == 416: # 0x1A0，ME11电源模式
            if not "BCM_SysPwrMode" in args[::2]  and powermode: 
                msg_data["BCM_SysPwrMode"] = 2
            if not "BCM_SysPwrMode" in args[::2]  and powermode: 
                msg_data["BCM_SysPwrMode"] = 2
            msg_data["BCM_SysPwrModeV"] = 1
        if message.frame_id == 491: # 0x1EB
            if not "HU_vSetDis" in args[::2]:
                msg_data["HU_vSetDis"] = 30 # 该信号的最小值为30
        
        if message.frame_id == 285: # 0x11D
            if not "BMS_PwrTrainConnectSta" in args[::2]:
                msg_data["BMS_PwrTrainConnectSta"] = 1 # set   动力电池断开告警关闭      

        # 编码报文
        encoded_data = message.encode(msg_data)
##        print(f"Message Data: {encoded_data}")

        return message.frame_id, encoded_data, message.cycle_time, channel_id
        return message.frame_id, encoded_data, message.cycle_time, channel_id

    def generate_can_message_boundary_value(self, msg_id:int, *args):
        """
      
        """
        msg_data = {}
        message = None
        print(os.path.curdir)
        # 遍历所有报文，查找包含该信号的报文
        message = self.database.get_message_by_frame_id(msg_id)
        lst = []
        with open(f'./libraries/paas_config/signalsof {str(msg_id)}.txt','w', encoding = 'utf-8') as f:
            for signal in message.signals:
                print(dir(signal))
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
           
    def generate_can_signal_attr(self, *args):
        """
        generate service msg test data as excel file
        """
        msg_data = {}
        message = None
        print(os.path.curdir)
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
        typical_value_map = []
        invalid_value_map = []
        #creat df of each signal
        # usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称","CAN_ID"]		
        # df = pd.read_excel("paas_config\~$TSP_Test_Config_Data_EV48_with_attr.xlsx", header= 0)
        tempdic = {}
        with open("send_data_frame_dic_combined_0.json", 'r', encoding='utf-8') as jsonfile:    
            tempdic = json.load(jsonfile)
        
        # def gen_msg(message):
        #     for msg in message:
        #         yield msg
        # messages = gen_msg(self.database.messages)
        pattern = r"'big_endian', False, (.*?), False"  #'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
        for k,v in tempdic.items():
            print(k,v)
            sig_frame_id = int(k)
        # for i in df.index:
            flag = False
            # sig_name = df.at[i,"信号名称"].strip() 
            # sig_frame_id = int(df.at[i,"CAN_ID"],16) # STR'0xAB' to INT 0xAB
            message = self.database1.get_message_by_frame_id(sig_frame_id)
            if not message:
                # print(f"信号名{signal_name}未找到")
                raise Exception("信号名未找到")
            for sig_name in v.keys():
            # sig_name = df.at[i,"信号名称"].strip() 
            
                for signal in message.signals:
                    if not signal.name == sig_name:
                        continue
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
                            value_type = 'other'    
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
            # if not flag:
        #         sig_data_not_fufilled.append(i)
        # for k in sig_data_not_fufilled:
        #     print (df.at[k,"信号名称"])
        # #creat new df 
        # new_df = pd.DataFrame(index=df.index)
        # new_df['value_tpye'] = sig_value_tpye_map
        # new_df['resolution'] = sig_value_resolution_map
        # new_df['min_value'] = min_value_map
        # new_df['max_value'] = max_value_map
        # temp_df = pd.concat([df, new_df], axis=1)
        # temp_df.to_excel("./libraries/paas_config/paas_config_new.xlsx", index=False)  # index=False 表示不写入行索引
        
    def  get_frame_id_by_signal_name (self, signal_name:str):
        """
        通过信号名称获取对应的报文ID
        
        :param signal_name: 信号名称
        
        :return: 对应的报文ID，如果未找到则返回None
        """
        
        for message in self.database1.messages:
            if signal_name in message.signal_tree and 'CCM' in message.receivers:
                return message.frame_id 
        print(f'{signal_name} not found in dbc1,tring to find it in dbc2')
        for message in self.database2.messages:
            if signal_name in message.signal_tree:
                return message.frame_id
        print(f'{signal_name} not found in dbc1,tring to find it in dbc2')
        for message in self.database3.messages:
            if signal_name in message.signal_tree:
                return message.frame_id
        raise Exception("信号名未找到")
    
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
        
    def send_message_by_frameid(self,send_data_frame_dic):
        #send can message by frameid:sig_name_value_dic {frameid:{signalname1:value1,signalname2:value2,...}}
        for frameid, sig_name_value_dic in send_data_frame_dic.items():
            # if not self.should_continue():
            #     self.logger.info("Test stopped by user during send message")
            #     return
            if not sig_name_value_dic: # skip frameid that has no value to send
                continue
            # msgid = int(frameid, 16)
            msgid = frameid
            self.message = None
            database = None 
            database = self.get_database_by_messageid(msgid)
            self.message = self.database1.get_message_by_frame_id(msgid)
            if not self.message:
                self.logger.warning (f'CAN message not found in database1 for frame ID: {frameid}, trying to find it in database2!')
                self.message = self.database2.get_message_by_frame_id(msgid)
                self.can_channel_id = 1
            else:
                self.logger.info (f'CAN message found in database1 for frame ID: {frameid}.')
                self.can_channel_id = 0
            if not self.message:
                raise Exception (f'CAN message not found in database2 for frame ID: {frameid}, please check!')
            data = self.generate_can_message_by_dic(sig_name_value_dic)
            self.logger.info (f'trying to send msg id:{frameid},value:{data}, send type: {self.message.send_type}')
            if self.message.send_type in ['Cycle','CA','CE'] :
                try:
                    super().send_tsmaster_can_message_cyclic(msgid=self.message.frame_id,data=data,period=self.message.cycle_time, channel_id=self.can_channel_id)
                    time.sleep(1)
                except:
                    self.logger.warning (f'send msg: {msgid} failed! message send type: {self.message.send_type}')
                    continue
            else:
                try:
                    super().send_tsmaster_can_message(msgid=self.message.frame_id,data=data, channel_id=self.can_channel_id)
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
    
    
    def stop_tsmaster_cyclic_can_message(self):
        super().stop_tsmaster_cyclic_can_message()
        self.logger.info("Stopped all cyclic CAN messages.")
        
           
    def get_database_by_messageid(self, message_id:int):
        """
        check which database the message id belongs to
        :param message_id: message id in int
        :return: database1, database2, database3
        """
        #get all message of dbc
       
        tempdic = {}
        with open("send_data_frame_dic_combined_0.json", 'r', encoding='utf-8') as jsonfile:    
            tempdic = json.load(jsonfile)
        
        # def gen_msg(message):
        #     for msg in message:
        #         yield msg
        # messages = gen_msg(self.database.messages)
        pattern = r"'big_endian', False, (.*?), False"  #'big_endian', False, 12400, 0.5, -6200, -6200, 6200, 'Nm', False  : canmin,resolution,offset,min,max
        for k,v in tempdic.items():
            print(k,v)
            sig_frame_id = int(k)
        # for i in df.index:
            flag = False
            # sig_name = df.at[i,"信号名称"].strip() 
            # sig_frame_id = int(df.at[i,"CAN_ID"],16) # STR'0xAB' to INT 0xAB
            message = self.database1.get_message_by_frame_id(sig_frame_id)
            if not message:
                # print(f"信号名{signal_name}未找到")
                raise Exception("信号名未找到")
            for sig_name in v.keys():
            # sig_name = df.at[i,"信号名称"].strip() 
            
                for signal in message.signals:
                    if not signal.name == sig_name:
                        continue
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
                            value_type = 'other'    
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
if __name__ == "__main__":
    # DbcFilePath = "D:\git_src\Gecko\AutomationTest\ME11_Full\dbc\ME11.dbc"
    dbparser = DbcParser()
    # dbparser.load_dbc(DbcFilePath)
    dbparser.generate_can_signal_attr()
    # dbparser.verify_signal_value_from_received_message(2FB    ${msg}    HU_VehTarSoc    ${val})
    


