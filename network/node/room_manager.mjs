import {
    joinRoom,
    getRelaySockets,
    defaultRelayUrls
} from "trystero";

import { RTCPeerConnection } from "werift";

import {
    APP_ID,
    RELAY_CONFIG,
    GAME_ACTION_NAME,
    MESSAGE
} from "../web/src/shared/protocol.js";

import { createPeerHandshake } from "./peer_handshake.mjs";
import { createGameSessionTransport } from "./game_session_transport.mjs";

export function createRoomManager(emit) {
    let room = null;
    let gameAction = null;
    let currentRoomName = null;
    let selfUserId = null;
    let roomPassword = "";

    const knownPeers = new Set();

    function log(message) {
        console.log(message);
    }

    function emitStatus(status) {
        emit({
            type: MESSAGE.ROOM_STATUS,
            status,
            peerCount: room
                ? Object.keys(room.getUsers()).length
                : 0
        });
    }

    function announceGameReady(peerId, connectionId) {
        if (!selfUserId || !peerId) {
            return;
        }

        const side = selfUserId < peerId
            ? "red"
            : "black";

        emit({
            type: MESSAGE.GAME_READY,
            side,
            roomId: currentRoomName,
            userId: selfUserId,
            opponentUserId: peerId,
            connectionId,
        });

        log(`[GAME] Assigned side: ${side}`);
    }

    const handshake = createPeerHandshake({
        getGameAction: () => gameAction,
        getSelfUserId: () => selfUserId,
        onReady: announceGameReady,
        log
    });

    const gameTransport = createGameSessionTransport({
        getGameAction: () => gameAction,
        emit,
        log
    });

    function handleIncomingMessage(message, userId) {
        if (handshake.handleMessage(message, userId)) {
            return;
        }

        gameTransport.handleMessage(message, userId);
    }

    function monitorRelays() {
        const sockets = getRelaySockets();

        let connected = 0;
        let connecting = 0;
        let closed = 0;

        // console.log("\n[TRYSTERO] Relay health:");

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

            // console.log(`  ${state}: ${url}`);
        }

        // console.log(
        //     `[TRYSTERO] Summary: ${connected} OPEN, ` +
        //     `${connecting} CONNECTING, ${closed} CLOSED`
        // );
    }

    async function leaveRoom() {
        handshake.clearAll();

        const oldRoom = room;

        room = null;
        gameAction = null;
        currentRoomName = null;
        selfUserId = null;
        roomPassword = "";

        knownPeers.clear();

        if (oldRoom) {
            try {
                await oldRoom.leave();
            } catch (error) {
                console.error("[TRYSTERO] Leave error:", error.message);
            }
        }

        emit({ type: MESSAGE.ROOM_LEFT });
        emitStatus("Not connected.");
    }

    async function joinRoomByName(roomName, password) {
        if (!roomName || typeof roomName !== "string") {
            throw new Error("Room ID is required.");
        }

        const normalizedRoomName = roomName.trim();

        if (!normalizedRoomName) {
            throw new Error("Room ID is required.");
        }

        if (room) {
            await leaveRoom();
        }

        currentRoomName = normalizedRoomName;
        roomPassword = (password || "").toString();

        const config = {
            appId: APP_ID,
            rtcPolyfill: RTCPeerConnection,
            maxUsers: 2,
            relayConfig: RELAY_CONFIG
        };

        if (roomPassword) {
            config.password = roomPassword;
        }

        console.log(`[TRYSTERO] Joining room: ${currentRoomName}`);

        try {
            room = joinRoom(config, currentRoomName);
            gameAction = room.makeAction(GAME_ACTION_NAME);

            gameAction.onMessage((message, { userId }) => {
                handleIncomingMessage(message, userId);
            });

            room.onUserJoin(({ userId }) => {
                console.log(`[TRYSTERO] Peer joined: ${userId}`);

                knownPeers.add(userId);

                emit({
                    type: MESSAGE.PEER_JOINED,
                    userId
                });

                handshake.start(userId);

                emitStatus("Opponent discovered. Establishing connection...");
            });

            room.onUserLeave(({ userId }) => {
                console.log(`[TRYSTERO] Peer left: ${userId}`);

                knownPeers.delete(userId);
                handshake.clear(userId);

                emit({
                    type: MESSAGE.PEER_LEFT,
                    userId
                });

                emitStatus("Opponent disconnected.");
            });

            room.onError(error => {
                console.error("[TRYSTERO]", error);

                emit({
                    type: MESSAGE.ROOM_ERROR,
                    message: `${error?.code || "TRYSTERO_ERROR"}: ${
                        error?.message || String(error)
                    }`
                });
            });

            const self = await room.getSelf();
            selfUserId = self.userId;

            emit({
                type: MESSAGE.ROOM_JOINED,
                roomId: currentRoomName,
                peerCount: Object.keys(room.getUsers()).length
            });

            emitStatus("Joined room. Waiting for opponent...");

            for (const peerId of Object.keys(room.getUsers())) {
                knownPeers.add(peerId);
                handshake.start(peerId);
            }

        } catch (error) {
            console.error("[TRYSTERO] Join error:", error);

            await leaveRoom();

            throw error;
        }
    }

    async function sendCommand(command) {
        if (
            command.type === "LOCAL_MOVE" ||
            command.type === "SYNC_GAME_STATE" ||
            command.type === "SET_GAME_ID" ||
            command.type === "SET_GAME_ID_ACK" ||
            command.type === "SET_GAME_STATE_ACK"
        ) {
            if (!room || !gameAction) {
                throw new Error("Join a room before sending game data.");
            }

            await gameTransport.send(command);
        }
    }

    function getStatus() {
        return {
            room,
            gameAction,
            currentRoomName,
            selfUserId,
            knownPeers: [...knownPeers]
        };
    }

    return {
        joinRoomByName,
        leaveRoom,
        sendCommand,
        monitorRelays,
        emitStatus,
        getStatus
    };
}