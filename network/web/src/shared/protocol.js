export const MESSAGE = Object.freeze({
    READY_CHECK: "READY_CHECK",
    READY_ACK: "READY_ACK",

    LOCAL_MOVE: "LOCAL_MOVE",
    REMOTE_MOVE: "REMOTE_MOVE",

    GAME_STATE: "GAME_STATE",
    REMOTE_GAME_STATE: "REMOTE_GAME_STATE",

    GAME_ID: "GAME_ID",
    REMOTE_GAME_ID: "REMOTE_GAME_ID",

    GAME_ID_ACK: "GAME_ID_ACK",
    REMOTE_GAME_ID_ACK: "REMOTE_GAME_ID_ACK",

    GAME_STATE_ACK: "GAME_STATE_ACK",
    REMOTE_GAME_STATE_ACK: "REMOTE_GAME_STATE_ACK",

    GAME_READY: "GAME_READY",
    PEER_JOINED: "PEER_JOINED",
    PEER_LEFT: "PEER_LEFT",

    ROOM_JOINED: "ROOM_JOINED",
    ROOM_LEFT: "ROOM_LEFT",
    ROOM_STATUS: "ROOM_STATUS",
    ROOM_ERROR: "ROOM_ERROR",

    BRIDGE_READY: "BRIDGE_READY",
    JS_LOG: "JS_LOG"
});

export const APP_ID = "com.example.xiangqi.stage1";

export const RELAY_CONFIG = Object.freeze({
    redundancy: 8,
    warnOnRelayFailure: false
});

export const GAME_ACTION_NAME = "xiangqi-game";