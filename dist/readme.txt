1.该软件可完成自动化发送CAN消息至CDC，并从服务器拉取数据，按照信号取值类型，对比发送值和拉取值，最终形成测试报告（xlsx). 
2.免安装, 仅支持同星CAN工具,默认配置为单通道(通道1)。
3.执行测试前请确保车机已配置为测试服务器。
4. 使用步骤：
	1. 双击TSP_CAN_Test_App.exe.
	2. 分别手动选择"dbc"，”tsp_config_data_all_squenced.xlsx“文件；
	3. 默认等待服务器时间为19秒，可调整， 建议保持现状。
	4.填写被测机器VIN.
	5. 点击“Start TSP CAN Test" 
	6. 待测试结束（约20分钟），工具提示：“test complete", 点击”Open Test Result Folder" 打开测试报告文件夹。