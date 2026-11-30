
import { initializeTrystero } from "../shared/trystero.js";

const BRIDGE_URL = "/bridge";
const pendingMessages = [];

let bridgeReady = false;
let sending = false;
let retryTimer = null;
let retryDelay = 500;

function log(message) {
    console.log(message);
}

function enqueueMessage(message) {
    pendingMessages.push(message);
    processQueue();
}

async function processQueue() {
    if (!bridgeReady || sending || retryTimer !== null) {
        return;
    }

    sending = true;
    let failed = false;

    try {
        while (bridgeReady && pendingMessages.length > 0) {
            const message = pendingMessages[0];

            try {
                const response = await fetch(BRIDGE_URL, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(message)
                });

                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }

                pendingMessages.shift();

                console.log(`[JS -> PYTHON] ${message.type}`);

            } catch (error) {
                console.error(
                    `[BRIDGE] Send failed: ${error.message}`
                );

                failed = true;
                break;
            }
        }
    } finally {
        sending = false;

        if (failed && bridgeReady) {
            retryTimer = setTimeout(() => {
                retryTimer = null;
                processQueue();
            }, retryDelay);

            retryDelay = Math.min(retryDelay * 2, 5000);

        } else if (pendingMessages.length === 0) {
            retryDelay = 500;
        }
    }
}

function sendToPython(message) {
    enqueueMessage(message);
}

const trystero = initializeTrystero(sendToPython);

window.xiangqiBridge = {
    receiveFromPython(message) {
        log(`[PYTHON -> JS] ${JSON.stringify(message)}`);

        if (message.type === "PING") {
            bridgeReady = true;

            enqueueMessage({
                type: "PONG",
                message: "Hello from JavaScript",
                timestamp: Date.now()
            });

            processQueue();
            return;
        }

        trystero.receiveFromPython(message);
    }
};

log("[BRIDGE] Android HTTP bridge initialized.");

fetch(BRIDGE_URL, {
    method: "POST",
    headers: {
        "Content-Type": "application/json"
    },
    body: JSON.stringify({
        type: "BRIDGE_READY",
        timestamp: Date.now()
    })
}).catch((error) => {
    log(`[BRIDGE] Initial connection failed: ${error.message}`);
});
