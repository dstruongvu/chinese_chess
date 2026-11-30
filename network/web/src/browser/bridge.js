
import { initializeTrystero } from "../shared/trystero.js";

const PYTHON_BRIDGE_URL = "ws://127.0.0.1:8766";

let pythonSocket = null;
let pythonBridgeReady = false;

const pendingMessages = [];

function log(message) {
    const logElement = document.getElementById("log");

    if (logElement) {
        const time = new Date().toLocaleTimeString();
        logElement.textContent += `[${time}] ${message}\n`;
        logElement.scrollTop = logElement.scrollHeight;
    }

    console.log(message);
}

function sendToPython(message) {
    if (
        !pythonBridgeReady ||
        !pythonSocket ||
        pythonSocket.readyState !== WebSocket.OPEN
    ) {
        log("[BRIDGE] Python is not connected. Queueing message.");
        pendingMessages.push(message);
        return;
    }

    pythonSocket.send(JSON.stringify(message));

    log(`[JS -> PYTHON] ${JSON.stringify(message)}`);
}

const trystero = initializeTrystero(sendToPython);

window.xiangqiBridge = {
    receiveFromPython(message) {
        log(`[PYTHON -> JS] ${JSON.stringify(message)}`);

        trystero.receiveFromPython(message);
    }
};

function connectPythonBridge() {
    log("[BRIDGE] Connecting to Python...");

    pythonSocket = new WebSocket(PYTHON_BRIDGE_URL);

    pythonSocket.onopen = () => {
        pythonBridgeReady = true;

        log("[BRIDGE] Connected to Python.");

        sendToPython({
            type: "BRIDGE_READY",
            timestamp: Date.now()
        });

        while (pendingMessages.length > 0) {
            sendToPython(pendingMessages.shift());
        }
    };

    pythonSocket.onmessage = (event) => {
        try {
            const message = JSON.parse(event.data);

            window.xiangqiBridge.receiveFromPython(message);

        } catch (error) {
            log(`[BRIDGE] Invalid message from Python: ${error.message}`);
        }
    };

    pythonSocket.onclose = () => {
        pythonBridgeReady = false;
        log("[BRIDGE] Disconnected from Python.");
    };

    pythonSocket.onerror = (error) => {
        log("[BRIDGE] WebSocket error.");
        console.error(error);
    };
}

log("[BRIDGE] Browser WebSocket bridge initialized.");

connectPythonBridge();
