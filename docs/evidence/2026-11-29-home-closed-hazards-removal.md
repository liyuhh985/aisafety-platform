# Home Closed-Hazards Carousel Removal Evidence

> 状态：已部署并通过线上验证
> 日期：2026-11-29

## 1. 用户决定

首页“已办结治理动态”轮播功能不再保留。

原问题：

- 组件视觉上被 `items.length > 0` 隐藏；
- 组件仍会挂载并请求 `/api/hazard?status=3&current=1&size=8`；
- 请求未携带登录令牌，线上控制台出现 403；
- 后端列表接口也未消费 `status` 参数。

## 2. 改动

- 删除 `HomeView.vue` 中 `ClosedHazardsCarousel` 的 import；
- 删除模板中的 `<ClosedHazardsCarousel />`；
- 删除 `frontend/src/components/ClosedHazardsCarousel.vue`；
- 新增 Node 回归测试，锁死组件和引用不得重新出现。

## 3. 测试

```text
frontend npm test: 23 passed
hazardTaxonomy Vue consumers compiled: 5
```

## 4. 验收

- 前端不再引用 `ClosedHazardsCarousel`；
- HomeView 构建产物不再包含 `/api/hazard?status=3`；
- 全站构建产物不再包含 `ClosedHazardsCarousel`；
- 首页不再出现该轮播；
- 控制台不再出现对应 403。
## 5. 线上部署

- 前端发布备份：`/var/www/safety-platform.bak-20261129T133839`
- `index.html` SHA-256：`45ed6aba43303ea1ef57061fec329bc9c7af5b3f60c509fddd6242540b829002`
- 公网首页：200
- 登录后首页验证：
  - `status3Requests=[]`
  - `badResponses=[]`
  - `consoleErrors=[]`
  - `carouselCount=0`
  - `bodyHasCarouselText=false`

截图：`docs/evidence/screenshots/2026-11-29-routing-decoupling/03-home-without-closed-hazards.png`
