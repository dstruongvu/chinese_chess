import { MESSAGE } from "./protocol.js";

export function createGameSessionTransport({
    getGameAction,
    report,
    log
}) {
    function handleMessage(message, userId) {
        if (!message || typeof message !== "object") {
            return;
        }

        switch (message.type) {
            case MESSAGE.LOCAL_MOVE:
                report({
                    ...message,
                    type: MESSAGE.REMOTE_MOVE,
                    userId
                });
                return;

            case MESSAGE.GAME_STATE:
                report({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_STATE,
                    userId
                });
                return;

            case MESSAGE.GAME_ID:
                report({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_ID,
                    userId
                });
                return;

            case MESSAGE.GAME_ID_ACK:
                report({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_ID_ACK,
                    userId
                });
                return;

            case MESSAGE.GAME_STATE_ACK:
                report({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_STATE_ACK,
                    userId
                });
                return;

            default:
                return;
        }
    }

    async function send(message) {
        const gameAction = getGameAction();

        if (!gameAction) {
            throw new Error("Game action is not ready.");
        }

        switch (message.type) {
            case "LOCAL_MOVE":
                await gameAction.send(message);
                log(`Move sent: #${message.moveNumber}`);
                return;

            case "SYNC_GAME_STATE":
                await gameAction.send({
                    type: MESSAGE.GAME_STATE,
                    state: message.state,
                    connectionId: message.connectionId
                });
                log("Game state sent to opponent.");
                return;

            case "SET_GAME_ID":
                if (
                    typeof message.gameId !== "string" ||
                    !message.gameId.trim()
                ) {
                    throw new Error("Invalid game ID.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_ID,
                    gameId: message.gameId,
                    hasSavedState: message.hasSavedState === true,
                    connectionId: message.connectionId,
                    revision: Number.isInteger(message.revision)
                        ? message.revision
                        : 0
                });

                log("Shared game ID sent to peer.");
                return;

            case "SET_GAME_ID_ACK":
                if (
                    typeof message.gameId !== "string" ||
                    !message.gameId.trim()
                ) {
                    throw new Error("Invalid game ID acknowledgement.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_ID_ACK,
                    gameId: message.gameId,
                    connectionId: message.connectionId
                });

                log("Game ID acknowledgement sent.");
                return;

            case "SET_GAME_STATE_ACK":
                if (
                    typeof message.gameId !== "string" ||
                    typeof message.revision !== "number" ||
                    typeof message.stateHash !== "string"
                ) {
                    throw new Error("Invalid game-state acknowledgement.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_STATE_ACK,
                    gameId: message.gameId,
                    revision: message.revision,
                    stateHash: message.stateHash,
                    connectionId: message.connectionId
                });

                log("Board synchronization acknowledgement sent.");
                return;

            default:
                log(`Unsupported Python command: ${message.type}`);
        }
    }

    return {
        handleMessage,
        send
    };
}