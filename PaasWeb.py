import json
import os
import shutil
import subprocess
import time
from urllib.parse import urlencode
import pandas as pd
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageFilter, ImageEnhance
import io
import uuid
import pytesseract
import base64
from io import BytesIO
class PaasWeb:
    def __init__(self):
        self.usr = None
        # self.vin = 'ME11ERE19ST011731'
        self.login_url = "https://paas-devop.jenhoo.cn/dst-apis/auth/tenant/login2"
        self.user_defined_data_request_url = "https://paas-devop.jenhoo.cn/dst-apis/services/platformtenant/api/data/unpackNew"
        self.user_defined_data_request_url_gb = "https://paas-devop.jenhoo.cn/dst-apis/services/platformtenant/api/data/raw"
        self.session = None
        # 通过这个token获取验证码后登录，会获得一个新的有效token
        # 新token用于后续的查询操作
        # 如果新token过期，需要使用当前的token重新获取验证码登录
        self.access_token = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJ2ZWhpY2xlTW9kZWxJZHMiOm51bGwsInVzZXJfbmFtZSI6InRpYW50aWFuIiwicm9sZUlkIjoyLCJhY2NvdW50VHlwZSI6MCwidHlwZSI6bnVsbCwidGVuYW50U3ViSWQiOjg1ODEwNTMsImF1dGhvcml0aWVzIjpbIlJPTEVfVEVOQU5UX0FETUlOIl0sImNsaWVudF9pZCI6IndlYl9hcHAiLCJ1c2FibGUiOnRydWUsInNjb3BlIjpbIm9wZW5pZCJdLCJncmFkZSI6MCwidGVuYW50SWQiOjEsImN1c3RvbWVySWQiOm51bGwsImFjdGl2YXRlIjpudWxsLCJleHAiOjE3Njc5NDUyNjcsImlhdCI6MTc2NzkzODA2NywianRpIjoibjhVa3ZUOUFxRDh1Z1F3ZUM4V2ZhYVR5LWhFIn0.AAQRC4JXhuQME-UNcx2tbvfmaoatJRzPYHGAznzr64X6FnoDuvkRqWEBr72DJtwPoW-Y-zR5dkh5OconOuQFQwOQ2TGtHKy2AfmBcmlJUKiyrdfrZXOUTXX9U9-3syLIxnku1w0hmAe0urw20OD0a45sVQirezvWhlfCzO9Hqit0-Bx_3xkP1qxuoWKotD54QTqPge3USqHcQ3SGgwXUq4r-tq2kFl6h-CdrzOgdye55ijwpuL8Q2nxEXkHKkZ4mDN9NCl77HVAwbEfXlK6WcpayW4cxhxMHNuWw4Fsc0ZUWjbMVJpR8JQcUrm5e6ozLVH0PjdLtHwOidsAri9kePw"
        self.random_uuid = None
        self.headers = {
            'Content-Type': 'application/json'
        }

    def save_base64_image(self,base64_str, filename):
        img_data = base64.b64decode(base64_str)
        with open(filename, 'wb') as f:
            f.write(img_data)

    def Close_Paas_connection(self):
        if self.session:
            self.session.close()
    def ocr_captcha(self, image_path):
        image = Image.open(image_path)
        # 图像预处理（根据验证码特点调整）
        image = image.convert('L')  # 灰度化
        image = image.point(lambda x: 0 if x < 128 else 255)  # 二值化
        # OCR识别
        custom_config = r'--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
        pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        text = pytesseract.image_to_string(image, config=custom_config)
        return text.strip()

    def login_and_scrape(self):
        # 初始化会话
        self.session = requests.Session()
        # 第二步：获取并识别验证码
        self.random_uuid = uuid.uuid4().urn.split(":")[-1].strip()
        # 后端用于生成特定验证码的接口
        self.captcha_url = f'https://paas-devop.jenhoo.cn/dst-apis/auth/get-code/{self.random_uuid}'
        captcha_response = self.session.get(self.captcha_url)
        '''
        #  # 3. 处理不同类型的验证码响应
        # content_type = captcha_response.headers.get('Content-Type', '')
        # if 'image' in content_type:
        #     # 处理图片验证码
        #     image = Image.open(BytesIO(captcha_response.content))
        #     image.show()  # 显示给用户识别
        #     captcha_code = input("请输入看到的验证码: ")
        # elif 'json' in content_type:
        #     # 处理JSON响应
        #     data = captcha_response.json()
        #     captcha_code = data.get('data', '')
        # else:
        #     # 处理纯文本响应
        #     captcha_code = captcha_response.text.strip()
        # temp_captcha_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),"temp_captcha")
        # if not os.path.exists(temp_captcha_path):
        #     os.makedirs(temp_captcha_path)
        # self.save_base64_image(captcha_code,os.path.join(temp_captcha_path,f'captcha_img_{self.random_uuid}.png'))
        # captcha_text = self.ocr_captcha(os.path.join(temp_captcha_path,f'captcha_img_{self.random_uuid}.png'))
        # shutil.rmtree(temp_captcha_path)
        '''
        data = captcha_response.json()
        captcha_code = data.get('message', '')
        captcha_text = captcha_code.strip()
        if len(captcha_text)!= 4:
            raise Exception("Failed to get Captcha, please retry")
        # 第三步：构建了一个包含用户名、密码、UUID、验证码和租户 ID 的字典，作为登录请求的数据。
        login_data = {"username":"tiantian","password":"123456","uuid":self.random_uuid,"code":captcha_text,"tenantId":1}
        # 第四步：提交登录
        login_response = self.session.post(self.login_url, headers=self.headers, data=json.dumps(login_data))
        login_response_data = login_response.json()
        self.access_token = login_response_data.get('data')['access_token']
        self.refresh_token = login_response_data.get('data')['refresh_token']
        # 检查登录是否成功
        if  login_response.status_code == 200:
            print("登录成功")

    def build_query_data(self, start_time, end_time, vin, query_lst):
        # 1. 创建基础查询框架
        query_request = {
            "page": 0,
            "size": 1,
            "start": start_time,
            "end": end_time,
            "vin": vin,
            "headers": []  # 准备放所有数据分类
        }

        # 2. 处理每个数据分类（如电池数据、车辆状态）
        for data_category in query_lst:
            # 创建一个分类容器
            category_container = {
                "code": data_category["type_code"],  # 分类编码，如"A0"
                "name": data_category["type_name"],  # 分类名称，如"电池数据"
                "child": []  # 准备放这个分类下的信号
            }

            # 3. 处理这个分类下的每个信号
            for signal_info in data_category["child"]:
                # 检查信号是否有有效的服务器编码
                server_code = signal_info["sig_code"]
                if not server_code:  # 如果编码为空
                    signal_name = signal_info["sig_name"]
                    print(f"警告：信号'{signal_name}'没有服务器编码，跳过")
                    continue  # 跳过这个无效信号

                # 创建一个信号查询项
                signal_query_item = {
                    "code": server_code,  # 服务器上的编码
                    "name": signal_info["sig_name"]  # 服务器上的显示名
                }

                # 把这个信号添加到分类中
                category_container["child"].append(signal_query_item)

            # 4. 把这个分类添加到整个查询请求中
            query_request["headers"].append(category_container)

        # 5. 转换为JSON字符串（确保中文正常显示）
        return json.dumps(query_request, ensure_ascii=False)

    #向服务器发送HTTP请求，查询指定车辆在特定时间段内的数据，并处理返回结果。
    def query_data(self, vin, gb_data = True) -> json:
        self.session = requests.Session()  # 创建HTTP会话
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}", # JWT令牌认证
                "Content-Type": 'application/json',             # 内容类型
                "accept": 'application/json'                    # 期望返回JSON
            }
            endtime = int(time.time() * 1000)   # 当前时间（毫秒）
            starttime = endtime - 10 * 60 * 1000
            # 输出可读的时间，方便调试
            start_time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(starttime / 1000))
            end_time_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(endtime / 1000))
            # 10分钟前（600秒×1000）
            print(f"发送查询请求:")
            print(f"  VIN: {vin}")
            print(f"  时间范围: {starttime} -> {endtime}")
            print(f"  开始时间: {start_time_str}")
            print(f"  结束时间: {end_time_str}")
            data_response = None
            if gb_data:
                params = {
                    "vin": vin,
                    "cmd": 0,
                    "start": starttime,
                    "end": endtime,
                    "page": 0,
                    "size": 1,
                }
                query_string = urlencode(params)        # 把参数转为URL查询字符串
                url = f"{self.user_defined_data_request_url_gb}?{query_string}"
                print(f"Query URL: {url}")
                # 发送GET请求
                data_response = self.session.get(
                    url,
                    headers=headers,
                    verify=True,  # 验证SSL证书（生产环境应保持True）
                    timeout=10    # 设置超时时间（秒）
                )
            else:
                query_head = self.build_query_data(starttime, endtime, vin)
                data_response = self.session.post(
                    self.user_defined_data_request_url, #不同的URL
                    headers=headers,
                    data=query_head,
                    timeout=30  # Add timeout
                )
            # 检查响应是否存在
            if not data_response:
                print("No response from server")
                return None
            # 检查HTTP状态码
            if data_response.status_code != 200:
                print(f"Server returned status: {data_response.status_code}")
                return None
            # 解析JSON
            json_data = json.loads(data_response.text)

            if gb_data:
                # GB模式：检查是否有parseResult.subParseRestults
                if not json_data.get('data', {}).get('rows', [{}])[0].get("parseResult").get("subParseRestults"):
                    print("No parseResult in response")
                    return None
            else:
                # 企业标准模式：检查是否有protocolData
                if not json_data.get('data', {}).get('rows', [{}])[0].get("protocolData"):
                    print("No protocolData in response")
                    return None
            return json_data

        except Exception as e:
            print(f"Error in query_data: {str(e)}")
            return None

    def get_sig_paas_keys(self,sig):
        usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称"]
        df = pd.read_csv("./paas_config/GB_TSP_Test_Config_Data_EV48.csv", usecols = usecols, header= 0)
        if sig not in list(df["信号名称"]):
            raise Exception(f"signal{sig} not in paas_config file, please confirm" )
        result = df.query('信号名称 == @sig')
        if result["数据项类型编码"].empty:
            raise Exception(f"NO data in paas config of signal{sig}, please confirm" )
        return result.values
    def get_msg_value_from_paas(self, sig: str):
        data = self.query_data()
        sig_key_lv1, sig_key_lv2= self.get_sig_keys()
    def check_queryed_data_duplication(self,queryed_data) -> bool:
        if queryed_data:
            lst = []
            flag =False
            for item in queryed_data:
                if item['code'] in lst:
                    print (f'duplicate code:{item["code"]}, correspond name:{item["name"]},correspond value:{item["name"]}')
                    flag = True
                else:
                    lst.append(item['code'])
            return flag
        else:
            return False
if __name__ == "__main__":
    s = PaasWeb()
    print(s.query_data('LXWAERE19TT116626',gb_data=True))

