import { MESSAGE } from "../web/src/shared/protocol.js";

export function createGameSessionTransport({
    getGameAction,
    emit,
    log = console.log
}) {
    function handleMessage(message, userId) {
        if (!message || typeof message !== "object") {
            return;
        }

        switch (message.type) {
            case MESSAGE.GAME_STATE:
                log(`[GAME] Game state received from ${userId}`);

                emit({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_STATE,
                    userId
                });
                return;

            case MESSAGE.GAME_ID:
                emit({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_ID,
                    userId
                });
                return;

            case MESSAGE.GAME_ID_ACK:
                emit({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_ID_ACK,
                    userId
                });
                return;

            case MESSAGE.GAME_STATE_ACK:
                emit({
                    ...message,
                    type: MESSAGE.REMOTE_GAME_STATE_ACK,
                    userId
                });
                return;

            case MESSAGE.LOCAL_MOVE:
                log(`[GAME] Remote move from ${userId}`);

                emit({
                    ...message,
                    type: MESSAGE.REMOTE_MOVE,
                    userId
                });
                return;

            default:
                return;
        }
    }

    async function send(command) {
        const gameAction = getGameAction();

        if (!gameAction) {
            throw new Error("Join a room before sending game data.");
        }

        switch (command.type) {
            case "LOCAL_MOVE":
                await gameAction.send(command);
                return;

            case "SYNC_GAME_STATE":
                await gameAction.send({
                    type: MESSAGE.GAME_STATE,
                    state: command.state,
                    connectionId: command.connectionId
                });
                log("[GAME] Game state sent to peer.");
                return;

            case "SET_GAME_ID":
                if (
                    typeof command.gameId !== "string" ||
                    !command.gameId.trim()
                ) {
                    throw new Error("Invalid game ID.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_ID,
                    gameId: command.gameId,
                    hasSavedState: command.hasSavedState === true,
                    connectionId: command.connectionId,
                    revision: Number.isInteger(command.revision)
                        ? command.revision
                        : 0
                });

                log("[GAME] Shared game ID sent to peer.");
                return;

            case "SET_GAME_ID_ACK":
                if (
                    typeof command.gameId !== "string" ||
                    !command.gameId.trim()
                ) {
                    throw new Error("Invalid game ID acknowledgement.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_ID_ACK,
                    gameId: command.gameId,
                    connectionId: command.connectionId
                });

                log("[GAME] Game ID acknowledgement sent.");
                return;

            case "SET_GAME_STATE_ACK":
                if (
                    typeof command.gameId !== "string" ||
                    typeof command.revision !== "number" ||
                    typeof command.stateHash !== "string"
                ) {
                    throw new Error("Invalid game-state acknowledgement.");
                }

                await gameAction.send({
                    type: MESSAGE.GAME_STATE_ACK,
                    gameId: command.gameId,
                    revision: command.revision,
                    stateHash: command.stateHash,
                    connectionId: command.connectionId
                });

                log("[GAME] Board synchronization acknowledgement sent.");
                return;

            default:
                throw new Error(
                    `Unsupported game-session command: ${command.type}`
                );
        }
    }

    return {
        handleMessage,
        send
    };
}