import {
    joinRoom,
    defaultRelayUrls,
    getRelaySockets
} from "trystero";

import {
    APP_ID,
    RELAY_CONFIG,
    GAME_ACTION_NAME,
    MESSAGE
} from "./protocol.js";

import { createPeerHandshake } from "./peer_handshake.js";
import { createGameSessionTransport } from "./game_session_transport.js";

export function initializeTrystero(sendToPython) {
    let room = null;
    let gameAction = null;
    let myUserId = null;
    let currentRoomId = null;

    let unsubscribe = [];
    let relayMonitorTimer = null;

    // --------------------------------------------------
    // Logging and Python communication
    // --------------------------------------------------

    function report(message) {
        sendToPython(message);
    }

    function log(message) {
        const formattedMessage = `[TRYSTERO] ${message}`;

        console.log(formattedMessage);

        report({
            type: MESSAGE.JS_LOG,
            message: formattedMessage
        });
    }

    function reportStatus(status) {
        report({
            type: MESSAGE.ROOM_STATUS,
            status,
            peerCount: room
                ? Object.keys(room.getUsers()).length
                : 0
        });
    }

    // --------------------------------------------------
    // Relay monitoring
    // --------------------------------------------------

    function monitorRelays() {
        const sockets = getRelaySockets();

        let connected = 0;
        let connecting = 0;
        let closed = 0;

        for (const [url, socket] of Object.entries(sockets)) {
            const state = [
                "CONNECTING",
                "OPEN",
                "CLOSING",
                "CLOSED"
            ][socket.readyState] || "UNKNOWN";

            if (state === "OPEN") connected++;
            else if (state === "CONNECTING") connecting++;
            else if (state === "CLOSED" || state === "CLOSING") closed++;

            // log(`Relay ${state}: ${url}`);
        }

        // log(
        //     `Relay summary: ${connected} OPEN, ` +
        //     `${connecting} CONNECTING, ${closed} CLOSED`
        // );
    }

    // --------------------------------------------------
    // Peer management
    // --------------------------------------------------

    function announceGameReady(peerId, connectionId) {
        if (!myUserId || !peerId) {
            return;
        }

        const side = myUserId < peerId ? "red" : "black";

        report({
            type: MESSAGE.GAME_READY,
            side,
            roomId: currentRoomId,
            userId: myUserId,
            opponentUserId: peerId,
            connectionId
        });

        log(`Handshake completed. Assigned side: ${side}`);
    }

    const handshake = createPeerHandshake({
        getGameAction: () => gameAction,
        getSelfUserId: () => myUserId,
        onReady: announceGameReady,
        log
    });

    const gameTransport = createGameSessionTransport({
        getGameAction: () => gameAction,
        report,
        log
    });

    function handleIncomingMessage(message, peerId) {
        log(
            `Message from ${peerId}: ${JSON.stringify(message)}`
        );

        if (handshake.handleMessage(message, peerId)) {
            return;
        }

        gameTransport.handleMessage(message, peerId);
    }

    // --------------------------------------------------
    // Join room
    // --------------------------------------------------

    async function joinGame(roomId, password) {
        if (room) {
            log("Already joined a room.");
            return;
        }

        if (!roomId || !password) {
            report({
                type: MESSAGE.ROOM_ERROR,
                message: "Room ID and password are required."
            });
            return;
        }

        try {
            log(`Joining room: ${roomId}`);

            reportStatus("Joining room...");

            currentRoomId = roomId;

            room = joinRoom(
                {
                    appId: APP_ID,
                    password,
                    maxUsers: 2,
                    identity: "none",
                    relayConfig: RELAY_CONFIG
                },
                roomId
            );

            log(`Available default relays: ${defaultRelayUrls.length}`);

            console.log(
                "[TRYSTERO] Default relay URLs:",
                defaultRelayUrls
            );

            relayMonitorTimer = setTimeout(() => {
                monitorRelays();
                relayMonitorTimer = null;
            }, 5000);

            gameAction = room.makeAction(GAME_ACTION_NAME);

            // Receive game and handshake messages.
            unsubscribe.push(
                gameAction.onMessage((message, context) => {
                    handleIncomingMessage(
                        message,
                        context.userId
                    );
                })
            );

            // Detect new opponents.
            unsubscribe.push(
                room.onUserJoin(({ userId }) => {
                    log(`Peer joined: ${userId}`);

                    report({
                        type: MESSAGE.PEER_JOINED,
                        userId,
                        peerCount: Object.keys(room.getUsers()).length
                    });

                    handshake.start(userId);

                    reportStatus("Opponent connected.");
                }, { replay: true })
            );

            // Detect disconnected opponents.
            unsubscribe.push(
                room.onUserLeave(({ userId }) => {
                    log(`Peer left: ${userId}`);

                    handshake.clear(userId);

                    report({
                        type: MESSAGE.PEER_LEFT,
                        userId,
                        peerCount: Object.keys(room.getUsers()).length
                    });

                    reportStatus("Opponent disconnected.");
                })
            );

            // Trystero errors.
            unsubscribe.push(
                room.onError(error => {
                    log(
                        `Error: ${error?.code || "unknown"} - ` +
                        `${error?.message || String(error)}`
                    );

                    report({
                        type: MESSAGE.ROOM_ERROR,
                        message: error?.message || String(error)
                    });
                })
            );

            const self = await room.getSelf();

            myUserId = self.userId;

            log(`My user ID: ${myUserId}`);
            log(`My peer ID: ${self.peerId}`);

            // Handle opponents already present in the room.
            for (const peerId of Object.keys(room.getUsers())) {
                handshake.start(peerId);
            }

            report({
                type: MESSAGE.ROOM_JOINED,
                roomId,
                userId: myUserId,
                peerCount: Object.keys(room.getUsers()).length
            });

            reportStatus("Joined room. Waiting for opponent...");

        } catch (error) {
            log(`JOIN FAILED: ${error.message}`);

            report({
                type: MESSAGE.ROOM_ERROR,
                message: error?.message || String(error)
            });

            await leaveGame();
        }
    }

    // --------------------------------------------------
    // Leave room
    // --------------------------------------------------

    async function leaveGame() {
        if (relayMonitorTimer !== null) {
            clearTimeout(relayMonitorTimer);
            relayMonitorTimer = null;
        }

        handshake.clearAll();

        const oldRoom = room;

        if (!oldRoom) {
            gameAction = null;
            myUserId = null;
            currentRoomId = null;
            return;
        }

        log("Leaving room...");

        for (const off of unsubscribe) {
            try {
                if (typeof off === "function") {
                    off();
                }
            } catch (error) {
                console.warn("[TRYSTERO] Unsubscribe error:", error);
            }
        }

        unsubscribe = [];

        room = null;
        gameAction = null;
        myUserId = null;
        currentRoomId = null;

        try {
            await oldRoom.leave();

            report({
                type: MESSAGE.ROOM_LEFT
            });

            log("Room closed.");

        } catch (error) {
            log(`LEAVE ERROR: ${error.message}`);

            report({
                type: MESSAGE.ROOM_ERROR,
                message: error?.message || String(error)
            });
        }
    }

    // --------------------------------------------------
    // Commands received from Python
    // --------------------------------------------------

    function receiveFromPython(message) {
        if (!message || typeof message !== "object") {
            return;
        }

        switch (message.type) {
            case "PING":
                report({
                    type: "PONG",
                    message: "Hello from JavaScript",
                    timestamp: Date.now()
                });
                break;

            case "JOIN_ROOM":
                joinGame(
                    message.roomId,
                    message.password
                );
                break;

            case "LEAVE_ROOM":
                leaveGame();
                break;

            case "LOCAL_MOVE":
            case "SYNC_GAME_STATE":
            case "SET_GAME_ID":
            case "SET_GAME_ID_ACK":
            case "SET_GAME_STATE_ACK":
                gameTransport.send(message).catch(error => {
                    log(`${message.type} failed: ${error.message}`);
                });
                break;

            default:
                log(`Unknown Python command: ${message.type}`);
        }
    }

    log("Xiangqi Trystero networking core loaded.");

    return {
        receiveFromPython
    };
}