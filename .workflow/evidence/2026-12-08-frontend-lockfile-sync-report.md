# 前端锁文件同步完成报告

- 日期：2026-12-08
- 契约：`.workflow/task-contracts/2026-12-08-frontend-lockfile-sync.md`
- 分支：`codex/chore-frontend-lockfile-sync`，基线 `origin/main` = `4e5fbea`

## 问题

`frontend/` 的 `npm ci` 在干净环境失败：

```
npm error Missing: @emnapi/wasi-threads@1.2.3 from lock file
npm error Missing: tslib@2.9.1 from lock file
```

`package.json` 与 `package-lock.json` 不同步。`npm install --package-lock-only` 在有或没有 `node_modules` 的情况下都报告 up to date，不产生改动；只有完整 `npm install` 会补齐这两个可选依赖条目。

## 改动

仅 `frontend/package-lock.json`，19 行新增，无删除、无版本变动：

- `node_modules/@emnapi/wasi-threads` 1.2.3（dev、optional）
- `node_modules/tslib` 2.9.1（dev、optional）

`package.json` 未改动，依赖声明不变。

## 验证结果

| 检查 | 结果 |
|---|---|
| `npm ci` | 退出码 0，55 个包 |
| `npm --prefix frontend test` | 31/31 通过 |
| `npm --prefix frontend run build` | 通过 |
| 改动范围 | 仅 `frontend/package-lock.json` |

## 说明

- 新增条目的 `resolved` 指向 `registry.npmmirror.com`。锁文件原本就混用两个来源（npmjs 74 处、npmmirror 28 处），本次未改变这一现状。
- 未升级任何依赖版本，未改业务代码，未重新部署线上。