import assert from "node:assert/strict";
import { decodeTokenExpMs, isTokenExpired, AUTH_EXPIRY_CHECK_INTERVAL_MS } from "../src/utils/authToken.js";

const nowMs = Date.UTC(2026, 11, 8, 12, 0, 0);

function makeToken(payload) {
  const header = Buffer.from(JSON.stringify({ alg: "HS256", typ: "JWT" })).toString("base64url");
  const body = Buffer.from(JSON.stringify(payload)).toString("base64url");
  return `${header}.${body}.signature`;
}

// --- decodeTokenExpMs ---
assert.equal(decodeTokenExpMs(makeToken({ exp: 1796000000 })), 1796000000 * 1000, "exp 秒应换算为毫秒");
assert.equal(decodeTokenExpMs(makeToken({ sub: "1" })), null, "无 exp 返回 null");
assert.equal(decodeTokenExpMs(""), null, "空 token 返回 null");
assert.equal(decodeTokenExpMs("not-a-jwt"), null, "非 JWT 字符串返回 null");
assert.equal(decodeTokenExpMs("a.b.c"), null, "无法解码的 payload 返回 null");
assert.equal(decodeTokenExpMs(makeToken({ exp: "abc" })), null, "exp 非数字返回 null");
assert.equal(decodeTokenExpMs(null), null, "null 返回 null");
assert.equal(decodeTokenExpMs(undefined), null, "undefined 返回 null");
assert.equal(decodeTokenExpMs(12345), null, "非字符串返回 null");

// --- isTokenExpired ---
assert.equal(isTokenExpired("", nowMs), false, "空 token 不算过期（未登录态）");
assert.equal(isTokenExpired("not-a-jwt", nowMs), false, "非 JWT 不误判为过期");
assert.equal(isTokenExpired(makeToken({ sub: "1" }), nowMs), false, "无 exp 不误判为过期");

const expired = makeToken({ exp: Math.floor((nowMs - 1000) / 1000) });
assert.equal(isTokenExpired(expired, nowMs), true, "exp 早于当前时间应为过期");

const future = makeToken({ exp: Math.floor((nowMs + 3600000) / 1000) });
assert.equal(isTokenExpired(future, nowMs), false, "exp 晚于当前时间应未过期");

const boundary = makeToken({ exp: Math.floor(nowMs / 1000) });
assert.equal(isTokenExpired(boundary, nowMs), true, "exp 等于当前时间视为过期");

assert.equal(typeof AUTH_EXPIRY_CHECK_INTERVAL_MS, "number", "轮询间隔应为数字");
assert.ok(AUTH_EXPIRY_CHECK_INTERVAL_MS > 0, "轮询间隔必须为正数");

console.log("authToken: all assertions passed");