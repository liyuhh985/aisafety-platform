import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const testDir = path.dirname(fileURLToPath(import.meta.url));
const srcDir = path.resolve(testDir, "../src");
const read = (rel) => fs.readFileSync(path.join(srcDir, rel), "utf8");

const appSource = read("App.vue");
const routerSource = read("router/index.js");
const requestSource = read("utils/request.js");

// 过期检查模块存在
assert.ok(fs.existsSync(path.join(srcDir, "utils/authExpiryWatcher.js")), "应新增 authExpiryWatcher.js");
const watcherSource = read("utils/authExpiryWatcher.js");
assert.match(watcherSource, /setInterval/, "应按间隔轮询");
assert.match(watcherSource, /notifyAuthExpired/, "发现过期应通知");

// App.vue：必须挂载对话框并启动过期检查
assert.match(appSource, /LoginExpiredDialog/, "App.vue 应挂载 LoginExpiredDialog");
assert.match(appSource, /startAuthExpiryWatcher/, "App.vue 应启动过期检查");
assert.match(watcherSource, /AUTH_EXPIRY_CHECK_INTERVAL_MS/, "轮询间隔应来自统一常量");

// 路由：每次导航都要检查
assert.match(routerSource, /checkAuthExpiry/, "路由守卫应调用过期检查");

// request.js：401 不再硬跳转，改为触发对话框
assert.doesNotMatch(requestSource, /window\.location\.href\s*=\s*['"]\/login['"]/, "401 不应硬跳转登录页");
assert.match(requestSource, /notifyAuthExpired/, "401 应触发过期通知");

// 对话框组件存在且不记录 token
assert.ok(fs.existsSync(path.join(srcDir, "components/LoginExpiredDialog.vue")), "应新增 LoginExpiredDialog.vue");
const dialogSource = read("components/LoginExpiredDialog.vue");
assert.doesNotMatch(dialogSource, /localStorage\.(getItem|setItem)\(\s*['"]token['"]/, "对话框不应读写 token");
assert.match(dialogSource, /重新登录/, "对话框应含重新登录按钮");

// 登录成功后通过安全路由跳转返回，配合 HomeView 的 onActivated 刷新缓存登录态
const loginSource = read("views/LoginView.vue");
assert.match(loginSource, /router\.replace\(/, "登录成功后应执行 SPA 路由跳转");
const homeSource = read("views/HomeView.vue");
assert.match(homeSource, /\bonActivated\b/, "HomeView 应通过 onActivated 刷新登录态");

console.log("authExpiryWiring: all assertions passed");