import sys 
sys.path.append("..") 
from TSMasterAPI import *
from ctypes import *
import time

class TSMasterController:
    def __init__(self):
        self.appname = b'TSMaster'
        self.message = None
        self.canfd = False        
        self.filtered_msg_data = []

    # 枚举当前插在电脑上的能够使用的CAN设备数量
    def _get_enumerate_hw_devices(self):
        ACount = c_int32(0)
        r = tsapp_enumerate_hw_devices(ACount)
        return r, ACount

    def connect_tsmaster(self, canfd: bool=False, can_channel_count: int =4):
        """
        连接TSmaster CAN控制器
        在TSMaster管理界面配置好，代码中不做配置
        默认使能1路
        以TC1014为例，默认从CANFD1通道开始，脚本设计时连接的是CANFD1

        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        """
        # 初始化TSMaster lib库
        initialize_lib_tsmaster(self.appname)
        
        ret, ACount = self._get_enumerate_hw_devices()
        if (ACount.value - 1) == 0:
            raise Exception("未发现已连接的TSMaster设备")
        else:
            # 设置can通道数（1路）
            if (tsapp_set_can_channel_count(can_channel_count) == 0):
                print("CAN通道设置成功")
            else:
                print("CAN通道设置失败", tsapp_set_can_channel_count(can_channel_count))

##            # 硬件通道映射至软件通道，一共9个参数，分别代表如下：
##            # 第1个：AppName应用程序名称
##            # 第2个：应用程序通道类型，比如APP_CAN = 0，APP_LIN = 1，APP_FlexRay = 2
##            # 第3个：应用程序通道编号，从0开始。0对应TSMaster中的CAN1，1对应TSMaster中的CAN2，依此类推
##            # 第4个：硬件（CAN盒）名称，比如TOSUN, Vector
##            # 第5个：有主流CAN卡硬件类型，比如TS_USB_DEVICE = 3, PEAK_USB_DEVICE = 4，ZLG_USB_DEVICE = 6
##            # 第6个：硬件设备下子设备型号，比如TS_USB_DEVICE下面包含TC1014，TC1016等设备。TC1014 = 8，TC1016 = 11
##            # 第7个：硬件（CAN盒）索引，默认为0，不需要修改
##            # 第8个：子设备硬件通道编号，比如TC1014有4个CANFD硬件通道，从0开始。CANFD1 = 0，CANFD2 = 1，依此类推
##            # 第9个：是否使能该映射，如果设置False，则该通道不能使用。
##            if 0 == tsapp_set_mapping_verbose(self.appname, 0, 0, "TC1014".encode("UTF8"), 3, 8, 0, 0, True):
##                print("1通道映射成功")
##            else:
##                print("1通道映射失败")
##
##            if 0 == tsapp_set_mapping_verbose(self.appname, 0, 1, "TC1014".encode("UTF8"), 3, 8, 0, 2, True):
##                print("2通道映射成功")
##            else:
##                print("2通道映射失败")
##
##
#             if canfd:
# ##                # 设置canfd波特率
#                if 0 == tsapp_configure_baudrate_canfd(0, 500.0, 2000.0, 1, 0, True):
#                    print("1通道canfd波特率成功")
#                else:
#                    print("1通道canfd波特率失败")
#             else:
#                 for i in range(0, can_channel_count):
#                     if 0 == tsapp_set_mapping_verbose(self.appname, 0, i, "TC1014".encode("UTF8"), 3, 8, 0, i, True):
#                         print(f"通道{i+1}映射成功")
#                     else:
#                         raise(f"通道{i+1}映射失败")
#                     if 0 == tsapp_configure_baudrate_can(i, 500.0, False, False):
#                         print(f"通道{i+1}can波特率成功")
#                     else:
#                         print(f"通道{i+1}can波特率失败")
        
            # 连接设备
            if 0 == tsapp_connect():
                print("can工具连接成功")
                # 硬件开启成功后，开启fifo接收
                tsfifo_enable_receive_fifo()
            else:
                print("can工具连接失败")
                raise Exception("TSMaster设备连接失败")

    def _wrapper_message(self, msgid: int, data: list, canchn: int=0, canfd: bool=True):
        """
        封装CAN消息，默认都是标准帧
        
        :param msgid: CAN消息ID, 以16进制形式输入
        
        :param data: CAN消息的数据

        :param canchn: 消息要送入的CAN硬件通道所对应的应用程序通道，序号默认从0开始

        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        
        :return: 封装后的消息
        """
        if not data:
            raise ValueError("CAN消息数据不能为空")

        if canfd:
            # CANFD报文
            self.message = TLIBCANFD(FIdxChn=canchn, FIdentifier=msgid, FData=data)
        else:
            # CAN报文
            self.message = TLIBCAN(FIdxChn=canchn, FIdentifier=msgid, FData=data)

        data_length = len(data)

        if not canfd: # 经典CAN最大DLC为8
            self.message.FDLC = min(data_length, 8)
        else: 
            if data_length <= 8:
                self.message.FDLC = data_length
            elif data_length <= 12:
                self.message.FDLC = 9
            elif data_length <= 16:
                self.message.FDLC = 10
            elif data_length <= 20:
                self.message.FDLC = 11
            elif data_length <= 24:
                self.message.FDLC = 12
            elif data_length <= 32:
                self.message.FDLC = 13
            elif data_length <= 48:
                self.message.FDLC = 14
            elif data_length <= 64:
                self.message.FDLC = 15
            else:
                raise ValueError("数据长度超出CAN FD范围")
        
        return self.message
        
    
    def send_tsmaster_can_message(self, msgid: int, data: list, canchn: int=0, canfd: bool=True):
        """
        TSMaster单帧发送CAN消息，默认都是标准帧
        
        :param msgid: CAN消息ID, 以16进制形式输入，如：0x330

        :param data: CAN消息的数据（列表形式，如[0x02, 0x00, 0x04, 0x00, 0x00, 0x00, 0x00, 0x00]）

        :param canchn: 消息要送入的CAN硬件通道所对应的应用程序通道，序号默认从0开始

        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        """
        msg = self._wrapper_message(msgid, data, canchn, canfd)

        if canfd:
            # 发送CANFD报文
            ret = tsapp_transmit_canfd_async(msg)
        else:
            # 发送CAN报文
            ret = tsapp_transmit_can_async(msg)

        if ret == 0:
            print("发送成功")
        else:
            print(ret)

    def send_tsmaster_can_message_cyclic(self, msgid: int, data: list, period: int, canchn: int=0, canfd: bool=False):
        """
        TSMaster循环发送CAN消息，默认都是标准帧
        
        :param can_id: CAN消息ID, 以16进制形式输入，如：0x330
        
        :param data: CAN消息的数据（列表形式，如[0x02, 0x00, 0x04, 0x00, 0x00, 0x00, 0x00, 0x00]）

        :param period: 周期值

        :param canchn: 消息要送入的CAN硬件通道所对应的应用程序通道，序号默认从0开始

        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        """
        msg = self._wrapper_message(msgid, data, canchn, canfd)

        if canfd:
            # 发送CANFD报文
            ret = tsapp_add_cyclic_msg_canfd(msg, period)
        else:
            # 发送CAN消息
            ret = tsapp_add_cyclic_msg_can(msg, period)

        if ret == 0:
            print(f"成功发送CAN消息至通道{canchn}")
        else:
            print(ret)

        '''
        #arg[0] ACAN
        tsapp_transmit_can_async = dll.tsapp_transmit_can_async
        tsapp_transmit_can_async.restype = s32
        tsapp_transmit_can_async.argtypes = [PLIBCAN]

        #arg[0] ACANFD
        tsapp_transmit_canfd_async = dll.tsapp_transmit_canfd_async
        tsapp_transmit_canfd_async.restype = s32
        tsapp_transmit_canfd_async.argtypes = [PLIBCANFD]
        '''
    
    def stop_tsmaster_cyclic_can_message(self):
        """
        停止TSMaster循环发送的CAN消息
        """
##        if canfd:
##            tsapp_delete_cyclic_msg_canfd(self.message)
##        else:
##            tsapp_delete_cyclic_msg_can(self.message)
        for i in range(3):
            ret= tsapp_delete_cyclic_msgs()
            if ret ==0:
                print("delete_cyclic_msgs Succeed!")
                self.message = None
                break
            else:
                if i ==2:
                    print(f"delete_cyclic_msgs Failed {i+1} times, giving up!")
                print(f"delete_cyclic_msgs Failed {i+1} times, retrying...")
                time.sleep(1)

    def delete_last_cyclic_can_message(self):
        """
        停止TSMaster循环发送的CAN消息
        parameter: args, singnalname 
        """
        if self.message.FIdentifier == 416:
            print(f"Delete systempower frame is not allowed:{hex(self.message.FIdentifier)}!")
            return 0
        ret = tsapp_delete_cyclic_msg_can(self.message)
        if ret == 0:
            print(f'delete message:{hex(self.message.FIdentifier)} succeed!')
        else:
            print(f'delete message:{hex(self.message.FIdentifier)} failed!')

    def receive_tsmaster_can_message(self, canchn: int=0, canfd: bool=True):
        """
        TSMaster收到的CAN消息

        :param canchn: 消息要送入的CAN硬件通道所对应的应用程序通道，序号默认从0开始
        
        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        
        :return: 收到的CAN消息列表
        """
        if canfd:
            tsfifo_clear_canfd_receive_buffers(canchn)
            time.sleep(1.4) # 先等1.2s更新一下通道中的消息
            
            listcanfdmsg = (TLIBCANFD * 500)()
            canfdsize = c_int32(500)
            tsfifo_receive_canfd_msgs(listcanfdmsg, canfdsize, canchn, 1)
            
            return listcanfdmsg
        else:
            tsfifo_clear_can_receive_buffers(canchn)
            time.sleep(1.2) # 先等1.2s更新一下通道中的消息
            
            listcanmsg = (TLIBCAN * 500)()
            canfdsize = c_int32(500)
            tsfifo_receive_can_msgs(listcanmsg, canfdsize, canchn, 1)
            
            return listcanmsg
    
    def filter_received_message_by_id(self, frameid: str, canchn: int=0, canfd: bool=True):
        """
        通过报文ID来过滤TSMaster收到的CAN消息

        :param frameid: 要过滤出来的消息id, 16进制字符串形式，0x不用写，比如：1A0  

        :param canchn: 消息要送入的CAN硬件通道所对应的应用程序通道，序号默认从0开始
        
        :param canfd: 是否是CANFD报文, 默认是True, 即CANFD
        """
        self.filtered_msg_data = []
        
        msgs = self.receive_tsmaster_can_message(canchn, canfd)

        msgid = eval('0x' + frameid)

        for i in range(len(msgs)):
            if msgs[i].FIdentifier == msgid:
                # print(msgs[i])
                self.filtered_msg_data.append(bytearray(msgs[i].FData))
            else:
                continue

    def get_filtered_message_datas(self):
        """
        返回通过报文ID过滤后的CAN消息
        
        :return filtered_msg_data: 过滤后的含有相同ID的CAN报文数据
        """
        return self.filtered_msg_data
    
    def disconnect_tsmaster(self):
        """
        断开并关闭TSMaster CAN通道
        """
        # 连接设备
        if 0 == tsapp_disconnect():
            print("can工具断开连接成功")
        else:
            print("can工具断开连接失败")
        
        finalize_lib_tsmaster()


if __name__ == "__main__":
    can_controller = TSMasterController()
    can_controller.stop_tsmaster_cyclic_can_message()
##    Txt_WiprIntlTimeLv2 = "com.bihu.carcontrol:id/tv_wiper_3"
   
    try:
    #    can_controller.connect_tsmaster()
       can_controller.send_tsmaster_can_message_cyclic(0x1A0, [0x00, 0x00, 0x00, 0x0C, 0x00, 0x00, 0x00, 0x00], 50) # 左转向灯
##        time.sleep(1)
####        can_controller.send_tsmaster_can_message_cyclic(0x352, [0x00, 0x40, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00], 100, 1)
##        msgs = can_controller.capture_can_messages_and_click_element_parallel("1D0", Txt_WiprIntlTimeLv2)
####        for i in msgs:
####            print(i)
####        for i in range(len(msgs)):
####            print("fifo接收canID=", hex(msgs[i].FIdentifier))
####        can_controller.stop_tsmaster_cyclic_can_message()
    except Exception as e:
         print(f"Error: {e}")
    finally:
       # 关闭CAN通道
       can_controller.disconnect_tsmaster()
