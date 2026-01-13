import os
import queue

import serial
import serial.tools.list_ports
import threading
import time
from queue import Queue, Empty
from datetime import datetime
import re

# 配置参数
SERIAL_PORT = 'auto'  # 'auto'自动检测，或手动指定如 '/dev/ttyS5'/'COM3'
BAUD_RATE = 1500000  # 必须与设备一致
LOG_FILE = 'serial.log'  # 输出文件路径
TIMEOUT = 0.1  # 非阻塞读取超时（秒）
CHUNK_SIZE = 8192  # 单次读取最大字节数


class SerialMonitor:
    def __init__(self):
        """
        :param port: 串口号 (e.g. 'COM3' or '/dev/ttyUSB0')
        :param baudrate: 波特率 (e.g. 115200)
        :param target_str: 要监测的目标字符串 (None表示不监测)
        :param log_file: 日志文件路径 (e.g. 'serial_log.txt')
        """
        self.target_str = None
        self.log_file = None
        self.start_monitor = threading.Event()  # 控制目标字符串监测
        self.stop_event = threading.Event()  # 控制整个程序退出
        self.log_queue = Queue()  # 线程安全的日志队列
        self.match_event = threading.Event()  # 目标字符串匹配事件
        self.timeout = 35
        self.start_time = None
        self.port = None
        self.baudrate = 9600
        self.ser = None
        self.target_line = None  # 目标字符串匹配行

    def connect_serial(self, port, baudrate=9600):
        # self.port = SERIAL_PORT if SERIAL_PORT != 'auto' else self.find_serial_port()
        self.port = f'COM{port}'
        self.baudrate = baudrate
        # 初始化串口（关键参数）
        self.ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            timeout=TIMEOUT,  # 非阻塞读取
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE
        )
        print(f"已连接 {self.ser.name}，波特率 {baudrate}")

    def find_serial_port(self):
        """自动检测串口设备（适用于Linux/Windows）"""
        ports = serial.tools.list_ports.comports()
        if not ports:
            raise Exception("未找到可用串口设备")
        return ports[0].device  # 返回第一个检测到的设备

    def _log_writer(self):
        """独立的后台日志写入线程"""
        # 初始化日志文件（立即写入头信息）
        with open(self.log_file, 'w+', encoding='utf-8') as log_f:
            log_f.write(f"\n=== Serial Monitor Started at {datetime.now()} ===\n")
            log_f.write(f"Port: {self.port} @ {self.baudrate} baud'\n")
            while not self.stop_event.is_set():
                try:
                    # 从队列获取日志数据（阻塞式等待）
                    data = self.log_queue.get(timeout=0.5)
                    log_f.write(data)
                    log_f.flush()  # 强制写入磁盘
                except Empty:
                    continue  # 队列为空时继续循环

    def _serial_reader(self):
        buffer = ""

        while not self.stop_event.is_set():
            try:
                if self.ser.in_waiting > 0:

                    # Read all available data
                    raw_data = self.ser.read(self.ser.in_waiting)
                    try:
                        data = raw_data.decode('utf-8', errors='replace')
                        buffer += data

                        # Process complete lines
                        while '\n' in buffer:
                            line, buffer = buffer.split('\n', 1)
                            time_stamp = f'<{datetime.now()}> '
                            # Always log the data
                            self.log_queue.put(time_stamp + line.lstrip('\r') + '\n')

                            # Check for target string if monitoring
                            if self.start_monitor.is_set():
                                if self.target_str in line:
                                    match_msg = f"\n>>> Detected target string: {self.target_str} <<<\n"
                                    print(match_msg)
                                    # self.log_queue.put(match_msg)
                                    self.match_event.set()
                                    self.start_monitor.clear()
                                    self.target_line = line
                                # Timeout check
                                if time.time() - self.start_time > self.timeout:
                                    timeout_msg = f"\n!!! Monitoring timeout ({self.timeout}s) - target not found !!!\n"
                                    print(timeout_msg)
                                    # self.log_queue.put(timeout_msg)
                                    self.match_event.set()  # Signal timeout
                                    self.start_monitor.clear()

                    except UnicodeDecodeError:
                        # Handle decode errors gracefully
                        self.log_queue.put(f"[BINARY DATA: {len(raw_data)} bytes]\n")

                # Small sleep to prevent CPU overload
                time.sleep(0.001)

            except serial.SerialException as e:
                error_msg = f"\nSerial error: {e}\n"
                print(error_msg)
                self.log_queue.put(error_msg)
                self.stop_event.set()
                break

    def start(self, log_file):
        """启动所有后台服务"""
        self.log_file = log_file
        # 启动日志写入线程
        self.writer_thread = threading.Thread(
            target=self._log_writer,
            daemon=True,
            name="LogWriter"
        )
        self.writer_thread.start()

        # 启动串口读取线程
        self.reader_thread = threading.Thread(
            target=self._serial_reader,
            daemon=True,
            name="SerialReader"
        )
        self.reader_thread.start()

        print(f"串口监控已启动 | 日志实时写入: {log_file}")

    def trigger_monitor(self):
        """触发目标字符串监测（不影响日志记录）"""
        if not self.target_str:
            raise ValueError("未设置目标字符串")
        self.match_event.clear()
        self.start_monitor.set()
        self.start_time = time.time()

        print(f"开始监测目标: '{self.target_str}' | 超时: {self.timeout}s")

    def stop(self):
        """安全停止所有线程"""
        self.stop_event.set()
        self.ser.close()

        # 等待队列剩余数据写入
        if not self.log_queue.empty():
            time.sleep(1)

        # 写入结束标记
        with open(self.log_file, 'a') as f:
            f.write(f"\n=== Monitor Stopped at {datetime.now()} ===\n")

        print(f"监控已停止 | 最终日志: {self.log_file}")

    def start_continuous_serial_read(self, log_file, timestamp=False):
        if not timestamp:
            output_file = f"{log_file}.txt"
        else:
            now = datetime.now()
            formatted_time = now.strftime("%Y-%m-%d_%H%M%S")
            output_file = f"{log_file}_{formatted_time}.txt"
        self.start(output_file)  # 立即开始记录日志

    # def read_serial_and_find_target(self, target_str, timeout=35.0) -> bool:
    #     '''
    #     Read serial data and look for a target string within a timeout period.
    #     :param target_str: The string to search for in the serial data.
    #     :param timeout: The maximum time to wait for the target string (in seconds).
    #     :return: True if the target string is found, False if timeout occurs.'''
    #     self.timeout = float(timeout)
    #     self.target_str = target_str
    #     self.trigger_monitor()
    #     # Wait for match or timeout
    #     result = self.match_event.wait(timeout=self.timeout)
    #
    #     # Return True if matched, False if timed out
    #     return result
    def read_serial_and_find_target(self, target_str: str, timeout: float = 35.0) -> bool:
        '''
        读取串口数据并在超时时间内查找目标字符串。

        Args:
            target_str: 要在串口数据中搜索的字符串
            timeout: 等待目标字符串的最大时间（秒）

        Returns:
            True 如果找到目标字符串，False 如果超时

        Raises:
            SerialException: 串口操作失败时抛出
            TimeoutError: 操作超时时抛出（可选）
        '''
        try:
            # 使用局部变量避免修改实例状态？但是这里需要与trigger_monitor通信，所以可能需要设置实例变量。
            # 但是，为了线程安全，我们可以使用锁来保护实例变量的修改，但这里先不引入锁，因为原有代码可能没有考虑多线程。
            # 我们暂时按照原有逻辑，设置实例变量，但这样在多线程环境下会有问题。
            # 如果存在多线程调用，那么每个线程应该使用不同的实例，或者使用锁来保护。

            # 设置实例变量，供trigger_monitor使用
            self.target_str = target_str
            self.timeout = float(timeout)

            # 重置事件状态（如果是可重用的）
            self.match_event.clear()

            # 启动监控器，注意：不传递参数
            self.trigger_monitor()

            # 等待匹配或超时
            found = self.match_event.wait(timeout=timeout)

            # 确保监控器停止（如果有停止方法）
            if hasattr(self, 'stop_monitor'):
                self.stop_monitor()

            # 记录调试信息（可选）
            if found:
                elapsed = time.time() - self.start_time
                print(f"Found '{target_str}' after {elapsed:.2f} seconds")
            else:
                print(f"Timeout after {timeout} seconds, target not found")

            return found

        except Exception as e:
            # 清理资源
            if hasattr(self, 'stop_monitor'):
                try:
                    self.stop_monitor()
                except:
                    pass

            # 根据错误类型重新抛出或处理
            if isinstance(e, serial.SerialException):
                raise
            elif isinstance(e, (TimeoutError, queue.Empty)):
                return False
            else:
                # 记录未预期的错误
                print(f"Unexpected error: {e}")
                raise

    def read_serial_and_get_target_str(self, target_str, timeout=35.0) -> str:
        '''
        Read serial data and look for a target string within a timeout period.
        :param target_str: The string to search for in the serial data.
        :param timeout: The maximum time to wait for the target string (in seconds).
        :return: target line if found, else empty string.'''
        self.timeout = float(timeout)
        self.target_str = target_str
        self.trigger_monitor()
        result = self.match_event.wait(timeout=self.timeout)
        # Return True if matched, False if timed out
        if result:
            return self.target_line
        else:
            return ""

    def read_serial_and_get_MCU_PowerState(self, ps_type: int = 1, timeout=35.0) -> float:
        '''
        Read serial data and return 'PowerState N X.XX' within a timeout period.
        :param ps_type: PowerState type (1 or 0).,default is 1
        :param target_str: The string to search for in the serial data.
        :param timeout: The maximum time to wait for the target string (in seconds).
        :return: target line if found, else empty string.'''
        target_str = f'PowerState {ps_type}'
        target_line = ''
        pattern = f'PowerState {ps_type} (\d+\.\d+)'
        target_line = self.read_serial_and_get_target_str(target_str, timeout)
        if target_line:
            match = re.search(pattern, target_line)
            if match:
                voltage_str = match.group(1)
                try:
                    voltage = float(voltage_str)
                    print(f'Found PowerState {ps_type} voltage: {voltage} V')
                    return voltage
                except ValueError:
                    print(f"无法将电压值转换为浮点数: {voltage_str}")
                    return -1.0
        print(f'NOT Found PowerState {ps_type} voltage,return -1.0 V')
        return -1.0

    def stop_continuous_serial_read(self):
        self.stop()

    # 打开第1路USB开关并反馈：A0 01 03 A4，继电器会吸合，并反馈状态A0 01 01 A2
    # 关闭第1路USB开关并反馈：A0 01 02 A3，继电器会释放，并反馈状态A0 01 00 A1

    def switch_kl15_on(self):
        d = bytes.fromhex('A0 01 03 A4')
        relay_raw_data = b''
        retry_count = 0
        try:
            while retry_count < 3:
                self.ser.write(d)
                if self.ser.in_waiting > 0:
                    relay_raw_data = self.ser.read(self.ser.in_waiting)
                if relay_raw_data == bytes.fromhex('A0 01 01 A2'):
                    print("relay 01 switched on")
                    break
                time.sleep(1)
                retry_count += 1
                if retry_count > 2:
                    raise Exception("Failed to switch kl15 on, please check Relay status!")
        except Exception as e:
            print(e)

    def switch_kl15_off(self):
        d = bytes.fromhex('A0 01 02 A3')
        relay_raw_data = b''
        retry_count = 0
        try:
            while retry_count < 3:
                self.ser.write(d)
                if self.ser.in_waiting > 0:
                    relay_raw_data = self.ser.read(self.ser.in_waiting)
                if relay_raw_data == bytes.fromhex('A0 01 00 A1'):
                    print("relay 01 switched off")
                    break
                time.sleep(1)
                retry_count += 1
                if retry_count > 2:
                    raise Exception("Failed to switch kl15 off, please check Relay status!")
        except Exception as e:
            print(e)

    def switch_relay_on(self, channel=1):
        '''
        works with new relay board
        param channel: 1-4
        '''
        d = bytes.fromhex(f'A0 0{channel} 01 A{1 + channel}')
        try:
            self.ser.flushOutput()
            self.ser.write(d)
            time.sleep(0.1)
            relay_raw_data = b''
            if self.ser.in_waiting > 0:
                relay_raw_data = self.ser.read(self.ser.in_waiting)
                if f'CH{channel}:ON' in relay_raw_data.decode('utf-8', errors='replace'):
                    print(f"---------Relay 0{channel} Switched ON---------")
                else:
                    print(f"relay 0{channel} switch on failed, feedback: {relay_raw_data}")
            time.sleep(1)
        except Exception as e:
            print(e)

    def switch_relay_off(self, channel=1):
        '''
        works with new relay board
        param channel: 1-4
        '''
        d = bytes.fromhex(f'A0 0{channel} 00 A{channel}')
        try:
            self.ser.flushOutput()
            self.ser.write(d)
            time.sleep(0.1)
            relay_raw_data = b''
            if self.ser.in_waiting > 0:
                relay_raw_data = self.ser.read(self.ser.in_waiting)
                if f'CH{channel}:OFF' in relay_raw_data.decode('utf-8', errors='replace'):
                    print(f"---------Relay 0{channel} Switched OFF---------")
                else:
                    print(f"Relay 0{channel} switch off failed, feedback: {relay_raw_data}")
            time.sleep(1)
        except Exception as e:
            print(e)

    def close_relay_connection(self):
        self.ser.close()
        print(f'Serial {self.ser.name} is closed!')

    def send_command(self, command, wait_response=True, delay=0.5):
        """发送命令到串口"""
        if not self.ser or not self.ser.is_open:
            print("串口未连接")
            return None

        try:
            # 确保命令以换行符结尾（模拟终端输入）
            if not command.endswith('\n'):
                command += '\n'

            print(f"发送命令: {command.strip()}")

            # 编码并发送
            data = command.encode('utf-8')
            self.ser.write(data)
            self.ser.flush()  # 确保数据完全发送

            # 等待响应
            if wait_response:
                time.sleep(delay)
                response = self.read_response()
                return response
            return True

        except Exception as e:
            print(f"发送命令失败: {e}")
            return None

    def read_response(self, timeout=2):
        """读取串口响应"""
        if not self.ser:
            return None

        original_timeout = self.ser.timeout
        self.ser.timeout = timeout

        try:
            response = b""
            start_time = time.time()

            while time.time() - start_time < timeout:
                if self.ser.in_waiting > 0:
                    chunk = self.ser.read(self.ser.in_waiting)
                    response += chunk
                    # 如果收到提示符，认为命令执行完成
                    if b'# ' in chunk or b'$ ' in chunk or b'> ' in chunk:
                        break
                time.sleep(0.1)

            return response.decode('utf-8', errors='ignore').strip()

        except Exception as e:
            print(f"读取响应失败: {e}")
            return None
        finally:
            self.ser.timeout = original_timeout


# 使用示例
if __name__ == "__main__":
    monitor = SerialMonitor()
    monitor.connect_serial(3, 115200)
    # while (1):
    # monitor.switch_kl15_on()
    # time.sleep(3)
    # monitor.switch_kl15_off()
    # time.sleep(3)
    monitor.switch_relay_on(1)
    # monitor.switch_relay_off(1)
    # try:
    #     monitor.start()  # 立即开始记录日志

    #     # 非阻塞式运行示例
    #     while True:
    #         cmd = input("\n输入命令 [start/stop/exit]: ").lower()
    #         if cmd == 'start':
    #             monitor.trigger_monitor()
    #         elif cmd == 'stop':
    #             monitor.start_monitor.clear()
    #             print("已停止监测目标（日志记录继续）")
    #         elif cmd == 'exit':
    #             break

    # except KeyboardInterrupt:
    #     print("\n用户中断操作")
    # finally:
    #     monitor.stop()
