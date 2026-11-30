
import json
import queue
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from kivy.clock import Clock
from kivy.utils import platform


HOST = "127.0.0.1"
PORT = 8765
MAX_MESSAGE_SIZE = 64 * 1024


class AndroidWebView:
    def __init__(self):
        self.server = None
        self.server_thread = None
        self.webview = None
        self.evaluate_js = None

        # Messages arriving from JavaScript are placed here
        # by the HTTP server thread.
        self.incoming_messages = queue.Queue()

        self.on_message = None
        self.webview_ready = False
        self.pending_messages = []


        self.web_dir = (
            Path(__file__).resolve().parent
            / "web"
            / "dist"
        )

    def start_server(self):
        if not self.web_dir.exists():
            raise FileNotFoundError(
                f"Web assets not found: {self.web_dir}"
            )

        owner = self

        class BridgeHTTPRequestHandler(SimpleHTTPRequestHandler):

            def __init__(self, *args, **kwargs):
                super().__init__(
                    *args,
                    directory=str(owner.web_dir),
                    **kwargs
                )

            def log_message(self, format, *args):
                print("[WEB SERVER]", format % args)

            def do_POST(self):
                if self.path.split("?", 1)[0] != "/bridge":
                    self.send_error(404)
                    return

                try:
                    length = int(
                        self.headers.get("Content-Length", "0")
                    )

                    if length <= 0 or length > MAX_MESSAGE_SIZE:
                        self.send_error(413, "Invalid message size")
                        return

                    raw_body = self.rfile.read(length)
                    message = json.loads(raw_body.decode("utf-8"))

                    if not isinstance(message, dict):
                        self.send_error(400, "Expected a JSON object")
                        return

                    owner.incoming_messages.put(message)

                    response = json.dumps(
                        {"ok": True}
                    ).encode("utf-8")

                    self.send_response(200)
                    self.send_header(
                        "Content-Type",
                        "application/json"
                    )
                    self.send_header(
                        "Content-Length",
                        str(len(response))
                    )
                    self.end_headers()
                    self.wfile.write(response)

                except Exception as error:
                    print("[BRIDGE] HTTP error:", error)
                    self.send_error(400, "Invalid bridge message")

        self.server = ThreadingHTTPServer(
            (HOST, PORT),
            BridgeHTTPRequestHandler
        )

        self.server_thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True
        )
        self.server_thread.start()

        print(
            f"[WEB SERVER] Running at http://{HOST}:{PORT}"
        )

    def start(self):
        if platform != "android":
            print("[WEBVIEW] Android only")
            return

        self.start_server()

        # Process incoming JavaScript messages on Kivy's main thread.
        Clock.schedule_interval(
            self.process_incoming_messages,
            0.1
        )

        self.create_webview()


    def process_incoming_messages(self, dt):
        while True:
            try:
                message = self.incoming_messages.get_nowait()
            except queue.Empty:
                break

            message_type = message.get("type")

            print(
                "[BRIDGE] Received from JavaScript:",
                message
            )

            if message_type == "BRIDGE_READY":
                print("[BRIDGE] JavaScript is ready")

                self.webview_ready = True

                self.send_to_js({
                    "type": "PING",
                    "message": "Hello from Python",
                })

                pending = list(self.pending_messages)
                self.pending_messages.clear()

                for pending_message in pending:
                    self.send_to_js(pending_message)

            elif message_type == "PONG":
                print(
                    "[BRIDGE] Received PONG from JavaScript"
                )

            if self.on_message is not None:
                self.on_message(message)


    def create_webview(self):
        from jnius import autoclass
        from android.runnable import run_on_ui_thread

        PythonActivity = autoclass(
            "org.kivy.android.PythonActivity"
        )
        WebView = autoclass(
            "android.webkit.WebView"
        )
        WebViewClient = autoclass(
            "android.webkit.WebViewClient"
        )
        WebChromeClient = autoclass(
            "android.webkit.WebChromeClient"
        )
        LayoutParams = autoclass(
            "android.view.ViewGroup$LayoutParams"
        )

        @run_on_ui_thread
        def evaluate(script):
            if self.webview is not None:
                self.webview.evaluateJavascript(
                    script,
                    None
                )

        self.evaluate_js = evaluate

        @run_on_ui_thread
        def create():
            activity = PythonActivity.mActivity

            self.webview = WebView(activity)

            settings = self.webview.getSettings()
            settings.setJavaScriptEnabled(True)
            settings.setDomStorageEnabled(True)

            self.webview.setWebViewClient(
                WebViewClient()
            )
            self.webview.setWebChromeClient(
                WebChromeClient()
            )

            WebView.setWebContentsDebuggingEnabled(True)


            self.webview.setAlpha(0.0)
            self.webview.setClickable(False)
            self.webview.setFocusable(False)
            self.webview.setFocusableInTouchMode(False)

            activity.addContentView(
                self.webview,
                LayoutParams(1, 1)
            )


            url = f"http://{HOST}:{PORT}/index.android.html"

            print(f"[WEBVIEW] Loading {url}")
            self.webview.loadUrl(url)

        create()



    def send_to_js(self, message):
        if self.evaluate_js is None or not self.webview_ready:
            print(
                "[BRIDGE] JavaScript not ready. "
                "Queueing message:",
                message
            )
            self.pending_messages.append(message)
            return

        payload = json.dumps(
            message,
            ensure_ascii=False
        )

        script = (
            "if (window.xiangqiBridge) {"
            f"window.xiangqiBridge.receiveFromPython({payload});"
            "}"
        )

        self.evaluate_js(script)


    def stop_server(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

            print("[WEB SERVER] Stopped")
