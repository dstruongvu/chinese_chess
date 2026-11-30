import { WebSocketServer } from "ws";

import {
    MESSAGE
} from "../web/src/shared/protocol.js";

import {
    createRoomManager
} from "./room_manager.mjs";

const BRIDGE_HOST = "127.0.0.1";
const BRIDGE_PORT = Number(process.env.BRIDGE_PORT || 8765);

const wss = new WebSocketServer({
    host: BRIDGE_HOST,
    port: BRIDGE_PORT
});

const clients = new Set();

function emit(message) {
    const payload = JSON.stringify(message);

    for (const client of clients) {
        if (client.readyState === 1) {
            client.send(payload);
        }
    }
}

const roomManager = createRoomManager(emit);

// --------------------------------------------------
// Python bridge commands
// --------------------------------------------------

async function handleCommand(command) {
    try {
        if (!command || typeof command !== "object") {
            throw new Error("Invalid command received from Python.");
        }

        switch (command.type) {
            case MESSAGE.BRIDGE_READY:
                emit({ type: MESSAGE.BRIDGE_READY });
                break;

            case "JOIN_ROOM":
                await roomManager.joinRoomByName(
                    command.roomId,
                    command.password
                );
                break;

            case "LEAVE_ROOM":
                await roomManager.leaveRoom();
                break;

            case "LOCAL_MOVE":
            case "SYNC_GAME_STATE":
            case "SET_GAME_ID":
            case "SET_GAME_ID_ACK":
            case "SET_GAME_STATE_ACK":
                await roomManager.sendCommand(command);
                break;

            default:
                console.log("[BRIDGE] Unknown command:", command.type);
        }

    } catch (error) {
        console.error("[BRIDGE] Command error:", error);

        emit({
            type: MESSAGE.ROOM_ERROR,
            message: error?.message || String(error)
        });
    }
}

// --------------------------------------------------
// WebSocket connections
// --------------------------------------------------

wss.on("connection", socket => {
    console.log("[BRIDGE] Python connected");

    clients.add(socket);

    socket.send(JSON.stringify({
        type: MESSAGE.BRIDGE_READY
    }));

    socket.on("message", data => {
        let command;

        try {
            command = JSON.parse(data.toString());
        } catch {
            emit({
                type: MESSAGE.ROOM_ERROR,
                message: "Invalid JSON received from Python."
            });
            return;
        }

        handleCommand(command);
    });

    socket.on("close", () => {
        clients.delete(socket);
        console.log("[BRIDGE] Python disconnected");
    });

    socket.on("error", error => {
        clients.delete(socket);
        console.error("[BRIDGE] WebSocket error:", error.message);
    });
});

// --------------------------------------------------
// Server startup and shutdown
// --------------------------------------------------

wss.on("listening", () => {
    console.log(
        `[BRIDGE] Node WebSocket server listening at ` +
        `ws://${BRIDGE_HOST}:${BRIDGE_PORT}`
    );
});

const relayMonitor = setInterval(() => {
    roomManager.monitorRelays();
}, 15000);

relayMonitor.unref();

async function shutdown() {
    console.log("[NODE] Shutting down...");

    clearInterval(relayMonitor);

    await roomManager.leaveRoom();

    wss.close(() => {
        console.log("[NODE] Server stopped.");
        process.exit(0);
    });

    setTimeout(() => process.exit(1), 5000).unref();
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);