# -*- coding: utf-8 -*-
from typing import Optional, Tuple
import sys
import socket
import threading
import errno

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import QWidget, QApplication
from PyQt5 import QtGui

sys.path.append("..")
from core.Ui_net_tool import Ui_Net_Tool  # 保持你的 UI 类不变


# ============================================================
#                    公共：工具类与线程
# ============================================================

class TcpReceiver(QThread):
    """
    客户端接收线程：阻塞 recv，收到文本就发信号回主线程。
    """
    message = pyqtSignal(str)     # 收到文本
    closed  = pyqtSignal(str)     # 结束原因：peer-closed / error:xxx

    def __init__(self, sock: socket.socket, parent=None):
        super().__init__(parent)
        self.sock = sock
        self._running = True

    def run(self):
        # 便于线程可退出：最多等待0.5s，就能检查一次 _running
        self.sock.settimeout(0.5)
        try:
            while self._running:
                try:
                    data = self.sock.recv(4096)
                except socket.timeout:
                    continue
                except Exception as e:
                    self.closed.emit(f"error:{e}")
                    break
                if not data:  # 对端优雅关闭
                    self.closed.emit("peer-closed")
                    break
                data = "Rx:" + data.decode("utf-8", errors="replace")
                self.message.emit(data)
        finally:
            try:
                self.sock.close()
            except Exception:
                pass

    def stop(self):
        self._running = False


# ============================================================
#                    主窗口：网络小助手
# ============================================================

class MyNetTool(QWidget):
    # 服务端工作线程通过它把文本发回 UI（子线程->主线程）
    new_msg = pyqtSignal(str)

    # 新增：后台线程 -> 主线程 的安全 UI 信号
    server_error = pyqtSignal(str)    # 服务端启动/监听错误文本
    client_joined = pyqtSignal(str)   # 有客户端上线："ip:port"
    client_left   = pyqtSignal(str)   # 客户端下线："ip:port"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_Net_Tool()
        self.ui.setupUi(self)

        # -------- 公共状态 --------
        self.icon = QtGui.QIcon()

        # -------- 客户端相关 --------
        self.tcp_client: Optional[socket.socket] = None
        self.client_connected: bool = False
        self.rx: Optional[TcpReceiver] = None  # 客户端接收线程

        # -------- 服务端相关 --------
        self.tcp_server: Optional[socket.socket] = None
        self.server_running: bool = False
        self.server_thread: Optional[threading.Thread] = None
        self.server_has_conn: bool = False
        self.last_conn: Optional[socket.socket] = None  # 最近接入的客户端（简单版单发）

        # 子线程 -> 主线程：统一由主线程追加 UI
        self.new_msg.connect(self.ui.tb_rev.append)

        # 绑定后台信号到 UI（跨线程安全）
        self.server_error.connect(self.ui.tb_rev.append)
        self.client_joined.connect(self._on_client_joined)
        self.client_left.connect(self._on_client_left)

        self._ui_init()

    # ============================================================
    #                         公共函数
    # ============================================================

    def _set_switch_icon(self, on: bool) -> None:
        self.icon = QtGui.QIcon()
        self.icon.addPixmap(
            QtGui.QPixmap(":/icon/icon/toggle_on.png" if on else ":/icon/icon/toggle_off.png"),
            QtGui.QIcon.Normal, QtGui.QIcon.Off
        )
        self.ui.btn_switch.setIcon(self.icon)

    def _get_local_ips(self):
        """
        获取本机 IPv4 列表（保留顺序，含 127.0.0.1）
        """
        local_ips = ["127.0.0.1"]
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                local_ips.append(ip)
        except Exception:
            pass
        # 去重保序
        return list(dict.fromkeys(local_ips))

    def _get_target_ip_port(self) -> Tuple[str, int]:
        ip = self.ui.cb_target_ip.currentText().strip()
        port = int(self.ui.cb_target_port.currentText().strip())
        return ip, port

    # 下拉框增删（在主线程执行）
    def _on_client_joined(self, key: str):
        cb = self.ui.cb_client_addr
        if cb.findText(key) == -1:
            cb.addItem(key)

    def _on_client_left(self, key: str):
        cb = self.ui.cb_client_addr
        idx = cb.findText(key)
        if idx >= 0:
            cb.removeItem(idx)

    # ============================================================
    #                         TCP 客户端
    # ============================================================

    def _on_client_closed(self, reason: str) -> None:
        """客户端接收线程发来的 closed 信号：统一收尾"""
        # 停接收线程
        try:
            if self.rx and self.rx.isRunning():
                self.rx.stop()
                self.rx.wait(500)
        except Exception:
            pass
        self.rx = None

        # 关 socket
        if self.tcp_client is not None:
            try:
                self.tcp_client.close()
            except Exception:
                pass
        self.tcp_client = None

        # 复位标志/UI
        self.client_connected = False
        self._set_switch_icon(False)
        self.ui.tb_rev.append(f"[提示] 客户端连接结束：{reason}")

    def _client_connect(self, ip: str, port: int) -> bool:
        """
        客户端连接：成功才点亮图标和置位；失败不假阳性。
        """
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 如需低延迟/保活，可解开：
            # s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            # s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            s.connect((ip, port))
            local_ip, local_port = s.getsockname()
        except Exception as e:
            self.ui.tb_rev.append(f"[连接失败] {e}")
            try:
                s.close()
            except Exception:
                pass
            return False

        # 成功后再挂到 self（避免失败路径留下“半初始化”对象）
        self.tcp_client = s
        self.client_connected = True
        self.ui.tb_rev.append("[连接成功]")
        self.ui.tb_rev.append("本机地址: " + local_ip)
        self.ui.tb_rev.append("本机端口: " + str(local_port))

        # 启动接收线程
        self.rx = TcpReceiver(self.tcp_client, self)
        self.rx.message.connect(self.ui.tb_rev.append)
        self.rx.closed.connect(self._on_client_closed)
        self.rx.start()
        return True

    def _client_disconnect(self) -> None:
        """客户端断开：停线程+关 socket+复位"""
        # 停接收线程
        try:
            if self.rx and self.rx.isRunning():
                self.rx.stop()
                self.rx.wait(500)
        except Exception:
            pass
        self.rx = None

        # 关 socket
        if self.tcp_client is not None:
            try:
                self.tcp_client.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self.tcp_client.close()
            except Exception:
                pass
        self.tcp_client = None

        # 复位标志/UI
        self.client_connected = False
        self._set_switch_icon(False)
        self.ui.tb_rev.append("[提示] 已断开服务器连接")

    # ============================================================
    #                         TCP 服务端
    # ============================================================

    def _handle_new_client(self, client_socket: socket.socket, client_addr) -> None:
        """
        服务端：每个客户端一个工作线程，阻塞 recv。
        """
        try:
            client_socket.settimeout(0.5)
            key = f"{client_addr[0]}:{client_addr[1]}"
            while True:
                # 若要全局停服时立即退出，可在此检查 server_running
                # if not self.server_running: break
                try:
                    data = client_socket.recv(4096)
                except socket.timeout:
                    continue
                if not data:  # 对端优雅关闭
                    break
                msg = data.decode("utf-8", errors="replace")
                self.new_msg.emit(f"{client_addr}: {msg}")  # 子线程 -> 主线程
        except Exception as e:
            print(f"[客户端线程异常] {client_addr}: {e}")
        finally:
            try:
                client_socket.close()
            except Exception:
                pass
            print(f"有客户端 {client_addr} 断开")

            # 发信号让主线程从下拉框移除
            try:
                key = f"{client_addr[0]}:{client_addr[1]}"
                self.client_left.emit(key)
            except Exception:
                pass

            if self.last_conn is client_socket:
                self.server_has_conn = False
                self.last_conn = None

    def _server_loop(self, ip: str, port: int) -> None:
        """
        服务端主监听循环（在专用线程里运行）
        """
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((ip, int(port)))
            srv.listen(128)
            srv.settimeout(0.5)  # 便于可控退出
        except OSError as e:
            # 精确判断：端口被占用
            if e.errno == errno.EADDRINUSE:
                self.server_error.emit(f"[启动失败] 端口 {port} 已被占用")
            else:
                self.server_error.emit(f"[启动失败] {e}")
            self.server_running = False
            return
        except Exception as e:
            self.server_error.emit(f"[启动失败] {e}")
            self.server_running = False
            return

        self.tcp_server = srv
        self.server_running = True
        print(f"[监听中] 本地ip:{ip} 端口:{port}")

        try:
            while self.server_running:
                try:
                    client_socket, client_addr = srv.accept()
                except socket.timeout:
                    continue
                except OSError as e:
                    # 关闭监听后 accept() 会抛 OSError；若正在关停，不算异常
                    if self.server_running:
                        print("[监听异常]", e)
                    break

                print(f"有新的客户端[{client_addr}]加入")
                self.last_conn = client_socket
                self.server_has_conn = True

                # 安全更新下拉框（发信号到主线程）
                key = f"{client_addr[0]}:{client_addr[1]}"
                self.client_joined.emit(key)

                # 会话 socket 也给短超时，线程可退出
                try:
                    client_socket.settimeout(0.5)
                except Exception:
                    pass

                t = threading.Thread(
                    target=self._handle_new_client,
                    args=(client_socket, client_addr),
                    daemon=True
                )
                t.start()
        except Exception as e:
            print("[服务端错误]", e)
        finally:
            self.server_running = False
            try:
                srv.close()
            except Exception:
                pass
            self.tcp_server = None

    def _server_start(self) -> None:
        """
        从 UI 取 ip/port，启动服务端（后台线程），成功再点亮 Icon。
        """
        raw = self.ui.cb_target_ip.currentText().strip()
        ip = raw.split()[0]  # 兼容“0.0.0.0 (全部接口)”之类的描述

        port_text = self.ui.cb_target_port.currentText().strip()
        if not port_text:
            self.ui.tb_rev.append("[提示] 请输入端口号")
            return
        try:
            port = int(port_text)
            if not (1 <= port <= 65535):
                self.ui.tb_rev.append("[提示] 端口范围应在 1~65535")
                return
        except ValueError:
            self.ui.tb_rev.append("[提示] 端口必须是整数")
            return

        if self.server_running:
            self.ui.tb_rev.append(f"[提示] 服务端 {ip}:{port} 已在运行")
            return

        def _run():
            try:
                self._server_loop(ip, port)
            finally:
                self.server_running = False

        self.server_thread = threading.Thread(target=_run, daemon=True)
        self.server_thread.start()

        # 启动后先点亮；如需严格，可在 _server_loop 成功后另发信号再点亮
        self._set_switch_icon(True)

    def _server_stop(self) -> None:
        """
        停止服务端：打断 accept + 等待线程退出 + 复位 UI。
        """
        if not self.server_running:
            return
        self.server_running = False

        if self.tcp_server is not None:
            try:
                self.tcp_server.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass
            try:
                self.tcp_server.close()
            except Exception:
                pass
            self.tcp_server = None

        if self.server_thread is not None:
            try:
                self.server_thread.join(timeout=1.0)
            except Exception:
                pass

        self._set_switch_icon(False)
        self.ui.tb_rev.append("[提示] 已停止服务器")

    # ============================================================
    #                      UI：事件与初始化
    # ============================================================

    def _on_clicked_send(self) -> None:
        mode = self.ui.cb_net_type.currentText()
        text = self.ui.td_send.toPlainText()
        if not text:
            return
        data = text.encode("utf-8", errors="replace")

        if mode == "TCP_Client":
            if not self.client_connected or self.tcp_client is None:
                self.ui.tb_rev.append("[提示] 未连接服务器")
                return
            try:
                self.tcp_client.sendall(data)
                self.ui.tb_rev.append("Tx:" + text)
            except Exception as e:
                self.ui.tb_rev.append(f"[发送失败] {e}")
                # 进入统一清理
                self._on_client_closed(f"error:{e}")

        elif mode == "TCP_Server":
            if not self.server_has_conn or self.last_conn is None:
                self.ui.tb_rev.append("[提示] 还没有客户端连接")
                return
            try:
                self.last_conn.sendall(data)
                self.ui.tb_rev.append("Tx:" + text)
            except Exception as e:
                self.ui.tb_rev.append(f"[发送失败] {e}")
                self.server_has_conn = False
                try:
                    self.last_conn.close()
                except Exception:
                    pass
                self.last_conn = None

    def _on_clicked_switch(self) -> None:
        mode = self.ui.cb_net_type.currentText()

        if mode == "TCP_Client":
            if not self.client_connected:
                ip, port = self._get_target_ip_port()
                ok = self._client_connect(ip, port)
                self._set_switch_icon(ok)
            else:
                self._client_disconnect()

        elif mode == "TCP_Server":
            if not self.server_running:
                self._server_start()
            else:
                self._server_stop()

    def _on_change_mode(self) -> None:
        mode = self.ui.cb_net_type.currentText()
        if mode == "TCP_Client":
            self.ui.lb_target_ip.setText("目标服务器ip")
            self.ui.lb_target_port.setText("目标服务器port")
            self.ui.btn_switch.setText("连接服务器")
        elif mode == "TCP_Server":
            self.ui.lb_target_ip.setText("本地服务器ip")
            self.ui.lb_target_port.setText("本地服务器port")
            self.ui.btn_switch.setText("打开服务器")

    def _ui_init(self) -> None:
        self.ui.btn_switch.clicked.connect(self._on_clicked_switch)
        self.ui.btn_send.clicked.connect(self._on_clicked_send)
        self.ui.cb_net_type.currentIndexChanged.connect(self._on_change_mode)

        self.ui.cb_target_ip.addItems(self._get_local_ips())
        self._set_switch_icon(False)

        # 可选：给客户端列表先加一个“ALL”
        try:
            cb = self.ui.cb_client_addr
            if cb.findText("ALL") == -1:
                cb.addItem("ALL")
        except Exception:
            pass

    # 退出时清理资源
    def closeEvent(self, e):
        try:
            self._client_disconnect()
        except Exception:
            pass
        try:
            self._server_stop()
        except Exception:
            pass
        super().closeEvent(e)


# ============================================================
#                         入口
# ============================================================

def main_ui():
    app = QApplication(sys.argv)
    w = MyNetTool()
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main_ui()
