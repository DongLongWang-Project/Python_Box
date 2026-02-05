'''
1.引入官方库
'''

from PyQt5.QtWidgets import QWidget,QApplication
import serial
import serial.tools.list_ports
from PyQt5.QtCore import QTimer
from PyQt5 import QtGui
import sys
'''
引入串口助手ui
'''
sys.path.append("..")
from core.Ui_serial_tool import Ui_SerialTool

'''
字典:
    1.校验位
    2.停止位
'''
paritybits_map={
    "None":serial.PARITY_NONE,
    "Even":serial.PARITY_EVEN,
    "Odd":serial.PARITY_ODD,
    "Mark":serial.PARITY_MARK,
    "Space":serial.PARITY_SPACE
}
stopbits_map={
    "1":serial.STOPBITS_ONE,
    "1.5":serial.STOPBITS_ONE_POINT_FIVE,
    "2":serial.STOPBITS_TWO,
}
'''
串口助手空间
'''
class MySerialtool(QWidget):
    def __init__(self, parent=None):
        #继承QWidget
        super().__init__(parent)
        
        self.ui=Ui_SerialTool()
        self.ui.setupUi(self)       
        self.ser=serial.Serial()
        #端口列表
        self.port_list={}
        #图标
        self.icon = QtGui.QIcon()

        self.ui_init()
    def on_check_port(self):
        print("检测端口中……")
        self.ui.cb_chooseport.clear()
        
        self.port_list=list(serial.tools.list_ports.comports())

        for p in self.port_list:
            self.ui.cb_chooseport.addItem(p[0]+":"+p[1])
        if not self.port_list:
            self.ui.cb_chooseport.addItem("无串口")
            
        self.ui.btn_switch.setEnabled(True)

    def Get_serial_parameter(self):
        self.ser.port=self.ui.cb_chooseport.currentText().split(":",1)[0]
        self.ser.baudrate=int(self.ui.cb_baudrate.currentText()) 
        self.ser.bytesize=int(self.ui.cb_databits.currentText()) 
        self.ser.parity=paritybits_map.get(self.ui.cb_paritybits.currentText(),serial.PARITY_NONE)
        self.ser.stopbits=stopbits_map.get(self.ui.cb_stopbits.currentText(),serial.STOPBITS_ONE)

        
    def on_switch_port(self):
        if self.ser.is_open:
            self.ser.close()
            self.ui.btn_switch.setText("打开串口(已断开)")
            self.icon.addPixmap(QtGui.QPixmap(":/icon/icon/toggle_off.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
            self.ui.btn_switch.setIcon(self.icon)
            self.set_enable_parameter(True)
        else :
            self.Get_serial_parameter()
            self.ser.open()
            self.ui.btn_switch.setText("关闭串口(已连接)")
            self.icon.addPixmap(QtGui.QPixmap(":/icon/icon/toggle_on.png"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
            self.set_enable_parameter(False)
        self.ui.btn_switch.setIcon(self.icon)

    def on_send_data(self):
        print("发送")
        if not getattr(self, "ser", None) or not self.ser.is_open:
            print("串口未打开")
            return
        data_bytes = self.ui.td_send.toPlainText().encode("UTF-8")
        self.ser.write(data_bytes)

    def rev_data(self):
        if not getattr(self, "ser", None) or not self.ser.is_open:
            return
        num = self.ser.in_waiting
        if num <= 0:
            return
        data = self.ser.read(num)
        self.ui.td_rev.append(data.decode("utf-8", errors="ignore"))
    def set_enable_parameter(self,state:bool):
        
        self.ui.btn_checkport.setEnabled(state)
        self.ui.cb_chooseport.setEnabled(state)        
        self.ui.cb_baudrate.setEnabled(state)
        self.ui.cb_databits.setEnabled(state)
        self.ui.cb_paritybits.setEnabled(state)
        self.ui.cb_stopbits.setEnabled(state)
        
    def on_delect_send(self):
        self.ui.td_send.setText("") 
    def on_delect_rev(self):
        self.ui.td_rev.setText("")  
             
    def ui_init(self):
        self.ui.btn_switch.setEnabled(False)
        #检测端口按钮
        self.ui.btn_checkport.clicked.connect(self.on_check_port)
        self.ui.btn_switch.clicked.connect(self.on_switch_port)
        self.ui.btn_send.clicked.connect(self.on_send_data)
        
        self.ui.btn_delect_send.clicked.connect(self.on_delect_send)
        self.ui.btn_delect_rev.clicked.connect(self.on_delect_rev)
        
        self.tb_rev_timer=QTimer()
        self.tb_rev_timer.timeout.connect(self.rev_data)
        self.tb_rev_timer.start(50)
        
        
def main_ui():
    app=QApplication(sys.argv)
    w=MySerialtool()
    w.show()
    sys.exit(app.exec_())
    
if __name__== '__main__':
  main_ui()

