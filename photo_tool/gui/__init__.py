# GUI package: PyWebView 窗口与 Flask 后端
import socket
import threading
import time

import webview

from .server import app, run_server


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Api:
    """暴露给前端的 pywebview.api。"""

    def choose_directory(self, title: str = "选择目录") -> str:
        """弹出系统目录选择对话框，返回选中路径；取消返回空字符串。"""
        result = webview.windows[0].create_file_dialog(
            webview.FOLDER_DIALOG,
            allow_multiple=False,
            directory="",
        )
        if result and len(result) > 0:
            return result[0]
        return ""


def run():
    """启动后端线程并打开 PyWebView 窗口。"""
    port = _find_free_port()
    url = f"http://127.0.0.1:{port}"

    def start_server():
        run_server(host="127.0.0.1", port=port)

    t = threading.Thread(target=start_server, daemon=True)
    t.start()

    for _ in range(50):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                s.connect(("127.0.0.1", port))
            break
        except (socket.error, OSError):
            time.sleep(0.1)
    else:
        raise RuntimeError("后端服务启动超时")

    api = Api()
    window = webview.create_window(
        "照片整理工具",
        url,
        width=900,
        height=700,
        resizable=True,
        js_api=api,
    )
    webview.start(debug=False)
