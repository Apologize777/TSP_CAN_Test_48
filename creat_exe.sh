pip install -r requirements.txt
pyinstaller --onefile --windowed --add-data "CANTest.py;." --add-data "DbcParser.py;." --add-data "TSMasterController.py;." --add-data "PaasWeb.py;." CANTest_GUI.py