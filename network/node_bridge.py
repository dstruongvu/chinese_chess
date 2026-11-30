
import json
import os  # add at the top of network/node_bridge.py
import queue
import subprocess
import sys
import threading
from pathlib import Path

from kivy.clock import Clock
from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

HOST = "127.0.0.1"
PORT = int(os.environ.get("BRIDGE_PORT", 8765))

def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent

def get_node_executable():
    base = get_base_dir()
    bundled_node = base / "node_bin" / ("node.exe" if sys.platform == "win32" else "node")
    if bundled_node.is_file():
        return str(bundled_node)
    return "node"  # Fallback for local development


class NodeBridge:

    def __init__(self):
        self.node_dir = get_base_dir() / "network" / "node"
        self.server_file = self.node_dir / "server.mjs"


        # self.node_dir = Path(__file__).resolve().parent / "node"
        # self.server_file = self.node_dir / "server.mjs"

        self.process = None
        self.connection = None

        self.outgoing_messages = queue.Queue()
        self.stop_event = threading.Event()

        self.process_thread = None
        self.websocket_thread = None

        self.on_message = None

    def start(self):
        if self.process is not None:
            return

        if not self.server_file.is_file():
            raise FileNotFoundError(
                f"Node server not found: {self.server_file}"
            )

        self.stop_event.clear()

        print("[NODE BRIDGE] Starting Node.js...")

        self.process = subprocess.Popen(
            #["node", str(self.server_file)],
            [get_node_executable(), str(self.server_file)],
            cwd=str(self.node_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )


        self.process_thread = threading.Thread(
            target=self.read_process_output,
            daemon=True
        )
        self.process_thread.start()

        self.websocket_thread = threading.Thread(
            target=self.websocket_worker,
            daemon=True
        )
        self.websocket_thread.start()

    def read_process_output(self):
        if self.process is None:
            return

        for line in self.process.stdout:
            print("[NODE]", line.rstrip())

    def dispatch_message(self, message):
        if self.on_message is None:
            return

        Clock.schedule_once(
            lambda dt, payload=message: self.on_message(payload),
            0
        )

    def websocket_worker(self):
        url = f"ws://{HOST}:{PORT}"

        while not self.stop_event.is_set():
            try:
                print(f"[NODE BRIDGE] Connecting to {url}...")

                with connect(
                    url,
                    open_timeout=2,
                    close_timeout=1
                ) as connection:

                    self.connection = connection

                    print("[NODE BRIDGE] Connected to Node.")

                    while not self.stop_event.is_set():
                        # Send queued Python messages.
                        while True:
                            try:
                                message = self.outgoing_messages.get_nowait()
                            except queue.Empty:
                                break

                            connection.send(
                                json.dumps(message, ensure_ascii=False)
                            )

                        # Receive Node messages.
                        try:
                            raw_message = connection.recv(timeout=0.1)

                        except TimeoutError:
                            continue

                        message = json.loads(raw_message)
                        print("[NODE BRIDGE] Received:", message)

                        self.dispatch_message(message)

            except ConnectionClosed:
                print("[NODE BRIDGE] Node connection closed.")

            except Exception as error:
                if not self.stop_event.is_set():
                    print("[NODE BRIDGE] Connection error:", error)

            finally:
                self.connection = None

            if not self.stop_event.is_set():
                self.stop_event.wait(1)

    def send_to_js(self, message):
        self.outgoing_messages.put(message)

    def stop(self):
        if self.stop_event.is_set():
            return

        print("[NODE BRIDGE] Stopping...")

        self.stop_event.set()

        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()

                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

            self.process = None

        self.connection = None

        print("[NODE BRIDGE] Stopped.")
