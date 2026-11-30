import { MESSAGE } from "./protocol.js";

export function createPeerHandshake({
    getGameAction,
    getSelfUserId,
    onReady,
    log
}) {
    const handshakes = new Map();

    function createNonce() {
        const bytes = new Uint8Array(16);
        crypto.getRandomValues(bytes);

        return Array.from(bytes)
            .map(byte => byte.toString(16).padStart(2, "0"))
            .join("");
    }

    function sendReadyCheck(peerId) {
        const state = handshakes.get(peerId);
        const gameAction = getGameAction();
        const selfUserId = getSelfUserId();

        if (!state || state.ready || !gameAction || !selfUserId) {
            return;
        }

        gameAction.send({
            type: MESSAGE.READY_CHECK,
            from: selfUserId,
            to: peerId,
            nonce: state.nonce
        }, {
            target: peerId
        }).catch(error => {
            console.error(
                `[HANDSHAKE] Failed to send READY_CHECK to ${peerId}:`,
                error
            );
        });
    }

    function start(peerId) {
        const gameAction = getGameAction();
        const selfUserId = getSelfUserId();

        if (
            !peerId ||
            !selfUserId ||
            !gameAction ||
            handshakes.has(peerId)
        ) {
            return;
        }

        const state = {
            nonce: createNonce(),
            receivedPeerCheck: false,
            acknowledgedOwnCheck: false,
            ready: false,
            retryTimer: null,
            peerNonce: null
        };

        handshakes.set(peerId, state);

        log(`Starting handshake with ${peerId}`);

        sendReadyCheck(peerId);

        state.retryTimer = setInterval(() => {
            const current = handshakes.get(peerId);

            if (!current || current.ready) {
                return;
            }

            sendReadyCheck(peerId);
        }, 1500);
    }

    function clear(peerId) {
        const state = handshakes.get(peerId);

        if (!state) {
            return;
        }

        if (state.retryTimer !== null) {
            clearInterval(state.retryTimer);
        }

        handshakes.delete(peerId);

        log(`Cleared handshake with ${peerId}`);
    }

    function clearAll() {
        for (const peerId of [...handshakes.keys()]) {
            clear(peerId);
        }
    }

    function handleReadyCheck(message, peerId) {
        const selfUserId = getSelfUserId();
        const gameAction = getGameAction();

        if (
            !selfUserId ||
            !gameAction ||
            message.to !== selfUserId ||
            message.from !== peerId ||
            typeof message.nonce !== "string" ||
            !message.nonce
        ) {
            return;
        }

        if (!handshakes.has(peerId)) {
            start(peerId);
        }

        const state = handshakes.get(peerId);

        if (!state) {
            return;
        }

        if (state.peerNonce && state.peerNonce !== message.nonce) {
            return;
        }

        state.peerNonce = message.nonce;

        state.receivedPeerCheck = true;

        gameAction.send({
            type: MESSAGE.READY_ACK,
            from: selfUserId,
            to: peerId,
            nonce: message.nonce
        }, {
            target: peerId
        }).catch(error => {
            console.error(
                `[HANDSHAKE] Failed to send READY_ACK to ${peerId}:`,
                error
            );
        });

        complete(peerId);
    }

    function handleReadyAck(message, peerId) {
        const selfUserId = getSelfUserId();
        const state = handshakes.get(peerId);

        if (
            !state ||
            message.to !== selfUserId ||
            message.from !== peerId ||
            message.nonce !== state.nonce
        ) {
            return;
        }

        state.acknowledgedOwnCheck = true;

        complete(peerId);
    }

    function complete(peerId) {
        const state = handshakes.get(peerId);

        if (
            !state ||
            state.ready ||
            !state.receivedPeerCheck ||
            !state.acknowledgedOwnCheck
        ) {
            return;
        }

        state.ready = true;

        if (state.retryTimer !== null) {
            clearInterval(state.retryTimer);
            state.retryTimer = null;
        }

        log(`Connection verified with ${peerId}`);

        if (!state.peerNonce) {
            return;
        }

        const connectionId = [
            state.nonce,
            state.peerNonce
        ].sort().join(":");

        onReady(peerId, connectionId);
    }

    function handleMessage(message, peerId) {
        if (message?.type === MESSAGE.READY_CHECK) {
            handleReadyCheck(message, peerId);
            return true;
        }

        if (message?.type === MESSAGE.READY_ACK) {
            handleReadyAck(message, peerId);
            return true;
        }

        return false;
    }

    return {
        start,
        clear,
        clearAll,
        handleMessage
    };
}