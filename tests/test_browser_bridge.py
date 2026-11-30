import time
import urllib.request

from websockets.sync.client import connect

from network.browser_bridge import BrowserBridge

bridge = BrowserBridge()

try:
    print("\n=== STARTING BROWSER BRIDGE ===")

    bridge.start()

    # 1. Test HTTP server.
    print("\n=== TEST 1: HTTP ===")

    http_url = "http://127.0.0.1:8765/index.html"

    with urllib.request.urlopen(http_url, timeout=5) as response:
        html = response.read().decode("utf-8")

        print("HTTP status:", response.status)
        print("HTML loaded:", "<html" in html.lower())

        assert response.status == 200
        assert "<html" in html.lower()

    # 2. Test WebSocket connection and JavaScript -> Python.
    print("\n=== TEST 2: JAVASCRIPT -> PYTHON ===")

    ws_url = "ws://127.0.0.1:8766"

    with connect(ws_url, open_timeout=5) as websocket:

        websocket.send(
            '{"type":"TEST_MESSAGE","text":"Hello Python"}'
        )

        received = bridge.incoming_messages.get(timeout=5)

        print("Received by Python:", received)

        assert received["type"] == "TEST_MESSAGE"
        assert received["text"] == "Hello Python"

        # 3. Test Python -> JavaScript.
        print("\n=== TEST 3: PYTHON -> JAVASCRIPT ===")

        outgoing = {
            "type": "TEST_REPLY",
            "text": "Hello JavaScript"
        }

        bridge.send_to_js(outgoing)

        response = websocket.recv(timeout=5)

        print("Received by JavaScript:", response)

        import json

        response_data = json.loads(response)

        assert response_data["type"] == "TEST_REPLY"
        assert response_data["text"] == "Hello JavaScript"

    print("\nALL 3 TESTS PASSED")

finally:
    bridge.stop()