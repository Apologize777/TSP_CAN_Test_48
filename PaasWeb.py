import json
import os
import shutil
import subprocess
import time
from urllib.parse import urlencode
import pandas as pd
import requests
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
        self.session = None
        self.access_token = None
        self.random_uuid = None
        self.headers = {
            'Content-Type': 'application/json'
        }
        # self.login_and_scrape()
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
        # image = ImageEnhance.Contrast(image).enhance(2.0)  # 增加对比度
        # image = image.filter(ImageFilter.SHARPEN)  # 锐化
        image = image.point(lambda x: 0 if x < 128 else 255)  # 二值化
        # OCR识别
        custom_config = r'--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
        pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        text = pytesseract.image_to_string(image, config=custom_config)
        return text.strip()

    def login_and_scrape(self):
        # 初始化会话
        self.session = requests.Session()
        # 第一步：获取登录页和CSRF token
        # response = session.get(self.login_url)
        # soup = BeautifulSoup(response.text, 'html.parser')
        
        # 第二步：获取并识别验证码
        self.random_uuid = uuid.uuid4()
        #'urn:uuid:5f0a5819-d9c5-40fa-9769-a59784c03b58'
        self.random_uuid = self.random_uuid.urn.split(":")[-1].strip()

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
        # 第三步：构造登录数据
        login_data = {"username":"tiantian","password":"123456","uuid":self.random_uuid,"code":captcha_text,"tenantId":1}
        # 第四步：提交登录
        login_response = self.session.post(self.login_url, headers=self.headers, data=json.dumps(login_data))
        #"data":{"access_token":"eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJ2ZWhpY2xlTW9kZWxJZHMiOm51bGw
        login_response_data = login_response.json()
        self.access_token = login_response_data.get('data')['access_token']
        self.refresh_token = login_response_data.get('data')['refresh_token']
        # 检查登录是否成功
        if  login_response.status_code == 200:
            print("登录成功")

    def build_quary_data(self, start_time:int, end_time:int, vin:str, query_lst):
        '''
        dic = {
            "type_code":type_name,
            "type_name":type_name,
            "child":[
                {
                    "sig_code":sig_name,
                    "sig_name":sig_name
                }
            ]
        }
        '''
        data = {
                "page": 0,
                "size": 1,
                "start": start_time,
                "end": end_time,
                "vin": vin,
                "headers": [
                    # {
                    #     "code": type_code,
                    #     "name": type_name,
                    #     "child": [
                    #     ]
                    # }
                ]
            }
        # js_data = json.dumps(data)
        for item in query_lst:
            # if not item["type_code"] ==type_code:
            #     continue
            new_header =  {
                        "code": item["type_code"],
                        "name": item["type_name"],
                        "child": [
                        ]
                    }
            # new_header = json.dumps(new_header)
            for child in item["child"]:
                if not child["sig_code"]:
                    print (f'signal {child["sig_name"]}\'s code is: {child["sig_code"]}')
                    continue
                new_child = {
                    "code": child["sig_code"],
                    "name": child["sig_name"]
                }
                new_header['child'].append(new_child)
            data["headers"].append(new_header)
        return json.dumps(data,ensure_ascii=False)
    
    
    def build_quary_data_gb(self, start_time:int, end_time:int, vin:str, query_lst):
        '''
        dic = {
            "type_code":type_name,
            "type_name":type_name,
            "child":[
                {
                    "sig_code":sig_name,
                    "sig_name":sig_name
                }
            ]
        }
        '''
        data = {
                "page": 0,
                "size": 1,
                "start": start_time,
                "end": end_time,
                "vin": vin,
                "cmd": 0,
                "asc": 'false',
                # "headers": [
                #     # {
                #     #     "code": type_code,
                #     #     "name": type_name,
                #     #     "child": [
                #     #     ]
                #     # }
                # ]
            }
        # js_data = json.dumps(data)
        # for item in query_lst:
        #     # if not item["type_code"] ==type_code:
        #     #     continue
        #     new_header =  {
        #                 "code": item["type_code"],
        #                 "name": item["type_name"],
        #                 "child": [
        #                 ]
        #             }
        #     # new_header = json.dumps(new_header)
        #     for child in item["child"]:
        #         if not child["sig_code"]:
        #             print (f'signal {child["sig_name"]}\'s code is: {child["sig_code"]}')
        #             continue
        #         new_child = {
        #             "code": child["sig_code"],
        #             "name": child["sig_name"]
        #         }
        #         new_header['child'].append(new_child)
        #     data["headers"].append(new_header)
        return json.dumps(data,ensure_ascii=False)
    
    def query_data(self, vin, query_lst, user_defined_data_request_url = '') -> json:
        try:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": 'application/json', 
                "accept": 'application/json'
            }
            
            endtime = int(time.mktime(time.localtime()))*1000
            starttime = endtime - 600000
            
            
            # Log the query being sent
            print(f"Sending query for VIN: {self.vin}")
            print(f"Query time range: {starttime} to {endtime}")
            
            #for GB request, use the user_defined_data_request_url if provided
            data_response = None
            if user_defined_data_request_url:
                self.user_defined_data_request_url = user_defined_data_request_url
                params = {
                    "vin": self.vin,
                    "cmd": 0,
                    "start": starttime,
                    "end": endtime,
                    "page": 0,
                    "size": 1,
                    "token": self.access_token  # 替换为你的实际token
                }
                query_string = urlencode(params)
                url = f"{self.user_defined_data_request_url}?{query_string}"
                print(f"Query URL: {url}")
                # 发送GET请求
                data_response = self.session.get(
                    url,
                    verify=True,  # 验证SSL证书（生产环境应保持True）
                    timeout=10    # 设置超时时间（秒）
                )
            else:
                query_head = self.build_quary_data(starttime, endtime, vin, query_lst)
                data_response = self.session.post(
                    self.user_defined_data_request_url,
                    headers=headers,
                    data=query_head,
                    timeout=30  # Add timeout
                )
            if not data_response:
                print("No response from server")
                return None
            if data_response.status_code != 200:
                print(f"Server returned status: {data_response.status_code}")
                return None
                
            json_data = json.loads(data_response.text)
            
            if user_defined_data_request_url:
                if not json_data.get('data', {}).get('rows', [{}])[0].get("parseResult").get("subParseRestults"):
                    print("No parseResult in response")
                    return None
            else:
                if not json_data.get('data', {}).get('rows', [{}])[0].get("protocolData"):
                    print("No protocolData in response")
                    return None    
            return json_data
            
        except Exception as e:
            print(f"Error in query_data: {str(e)}")
            return None
        #     print (f'get result data failed, please check')
        #     return None
        # else:
        #     return json_data['data']['rows']["protocolData"]

        # # 将数据转换为DataFrame
        # df = pd.json_normalize(
        #     json_data['data']['rows'],
        #     record_path='protocolData',
        #     meta=['vin']
        # )
        # # 提取displayValue列
        # display_values = df['displayValue'].tolist()
        # print(display_values)
        # # qyery_time = json_data['data']['rows'][0]['protocolData'][0]['value']
        # # msg_value = json_data['data']['rows'][0]['protocolData'][0]['displayValue']
        # qyery_time = display_values[0]
        # msg_value = display_values[1]
        # return msg_value
        # def pasrse_json_result(self,)

  
       
    def get_sig_paas_keys(self,sig):
        usecols = ["企标名称", "数据项编码","数据项类型名称","数据项类型编码","信号名称"]		
        df = pd.read_excel("./libraries/paas_config/paas_config.xlsx", usecols = usecols, header= 0)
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
        '''
        check whether returned data has duplicate 'code'
        queryed_data :[{value:x,displayvalue:x,code:x,name:x}]
        '''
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
    s.login_and_scrape()

    # with open('./queryed data.txt','r') as f:
    #     json_dic = json.load(f)
    #     data = json_dic['data']['rows'][0]["protocolData"]
    #     if s.check_queryed_data_duplication(data):
    #         raise  Warning("duplicate code of queryed data!")
    print(s.query_data('ME11ZHILIANG12345',[],user_defined_data_request_url="https://paas-devop.jenhoo.cn/dst-apis/services/platformtenant/api/data/raw"))
    # s.cat_sig_data()
    # s.get_sig_paas_keys("FCM_AccMode")
    # s.parse_sig_mapping_keys(52)

