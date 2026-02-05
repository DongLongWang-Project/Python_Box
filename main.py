"""
    加入官方库
    1.QMainWindow:主窗口
    2.QApplication:App
    3.sys:系统
"""
from PyQt5.QtWidgets import QMainWindow,QApplication
import sys


"""
    加入自建库
    1.Ui_MainWindow:主窗口
"""
from core.Ui_main import Ui_MainWindow
from widget.serial_tool import MySerialtool
from widget.net_tool import MyNetTool
'''
1.主窗口:继承QMainWindow

'''

class MainWindow(QMainWindow):
    '''
    初始化
    '''
    def __init__(self):
        super().__init__()
        # 创建对象
        self.ui = Ui_MainWindow()
        # 初始化内容
        self.ui.setupUi(self)
        # 初始化ui
        self.init_ui() 
    '''
    ui初始化
    '''
    def init_ui(self):
        self.ui.tabWidget.addTab(MyNetTool(self),"网络助手")
        self.ui.tabWidget.addTab(MySerialtool(self),"串口助手")
        # self.ui.tabWidget

'''
主函数
'''
def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

'''
调用主函数
'''
if __name__ == '__main__':
    main()