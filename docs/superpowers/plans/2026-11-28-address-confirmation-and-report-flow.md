# Address Confirmation and Report Flow Remediation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every hazard submission stop at a real address confirmation step unless the user has supplied a concrete address or map coordinates, and guarantee that reports and task creation use one consistent, non-interactive contract.

**Architecture:** The report may be generated before the address is known. Task creation must not start until a concrete address or selected coordinates exist. Address extraction may read only user-authored messages and explicit map selections; it must never read assistant-generated reports, regulation text, or case text. The task confirmation card must provide a read-only model-extracted address plus an address search/map picker. Free text is only a search query and cannot become the selected address without an explicit search result.

**Tech Stack:** Python + LangGraph graph nodes, `tools/hazard_submit.py`, `tools/amap_geo.py`, Vue 3 + Vite frontend, AMap JavaScript SDK when available, pytest, Node test runner, Maven.

## Global Constraints

- A report may be delivered without a specific address; a **task must not be submitted** without a concrete address or selected coordinates.
- The source of truth for an extracted address is user-authored text or an explicit address/map selection. Assistant report text is never an address source.
- Legal text, regulation titles, explanatory prose, relative locations (`楼道`, `楼下`, `家门口`), and placeholders are not valid addresses.
- `report_mode=preliminary` must not offer task creation.
- `report_mode=full` with every active issue complete may enter `task_gate`.
- Full reports are non-interactive documents: no follow-up question may be presented to the user.
- Reports must not expose internal tags such as `[隐患1]`, `[法规1]`, `[检索结果]` or raw retrieval arrays.
- All behavior changes start with a failing test. Do not change production code before the corresponding test has been observed failing for the expected reason.
- Keep the existing unrelated working-tree changes untouched.

## Current Findings

The current task card has only a plain address input. The current backend `after_report` path can pass assistant messages into `extract_location`; a legal sentence containing `城市道路` can pass `_looks_like_address` and falsely prefill the confirmation card. That makes the card look as if an address exists, so the user is not sent through `ask_address`.

The intended behavior is:

```text
report generated
  -> if user supplied concrete address or map coords: show confirmation with that address
  -> otherwise: enter task_gate(address)
  -> user searches/selects/fills a concrete address
  -> validate address or coordinates
  -> submit task
```

## Target Contract

### Address sources

| Source | Allowed |
|---|---|
| User message with concrete address | yes |
| User-selected AMap place/coordinates | yes |
| Plain user-entered address in confirmation card | yes, after validation |
| Assistant report/regulation/case prose | no |
| Relative location such as `楼道` | no |
| Placeholder such as `未知` | no |

### State transitions

```text
after_report:
  address_text = extract_location(user_messages_only)
  if address_text is non-empty and valid:
      task_gate(confirm)
  else:
      task_gate(address)

task_gate(address):
  the frontend shows the model-extracted address and a visual search picker
  confirmation is disabled until address or coordinates are present

task_gate(confirm):
  submit only with address or coordinates
```

## File Structure

- Modify: `ai-module/tools/hazard_submit.py` — user-only address extraction, legal-text rejection, validation before submission.
- Modify: `ai-module/core/assistant_graph.py` — pass only user-authored history to address extraction, preserve task gate behavior.
- Create: `frontend/src/components/AddressPicker.vue` — address search, candidate selection, coordinate output; no free-text fallback.
- Modify: `frontend/src/views/HomeView.vue` — render `AddressPicker` inside the task confirmation card and submit `address` + `longitude`/`latitude`.
- Create: `frontend/src/utils/address-confirmation.mjs` — pure address-selection and submission-gate helpers.
- Create: `frontend/tests/address-confirmation.test.mjs` — Node tests for address selection and gate behavior.
- Modify: `ai-module/tests/test_location_guard.py` — legal text and user-only extraction regressions.
- Modify: `ai-module/tests/test_task_gate_interrupt.py` — no-address and selected-coordinate task gate regressions.
- Add: `docs/evidence/2026-11-28-address-confirmation-smoke.md` — final manual verification record.

---

### Task 1: Lock the backend address contract

**Files:**
- Modify: `ai-module/tests/test_location_guard.py`
- Modify: `ai-module/tests/test_task_gate_interrupt.py`
- Modify: `ai-module/tools/hazard_submit.py`
- Modify: `ai-module/core/assistant_graph.py`

**Interfaces:**
- Consumes: `extract_location(history, latest) -> str`
- Produces: address extraction that returns `""` when no user-authored concrete address exists; `submit_from_history(...)` returns `{"action": "ask_address"}` when address and coordinates are absent.

- [ ] **Step 1: Write failing tests for legal-text rejection and assistant-history isolation**

Add to `ai-module/tests/test_location_guard.py`:

```python
def test_legal_text_is_not_an_address():
    assert hs._looks_like_address("城市道路范围内禁止擅自占用城市") is False


def test_location_extraction_ignores_assistant_report_text(monkeypatch):
    monkeypatch.setattr(
        hs, "_location_extractor",
        _FakeExtractor('{"address":"城市道路范围内禁止擅自占用城市","district":"三明市"}'),
    )
    history = [
        {"role": "user", "content": "小区门口有消防通道被纸箱堵住"},
        {"role": "assistant", "content": "《城市道路管理条例》禁止擅自占用城市道路。"},
    ]
    assert hs.extract_location(history, history[-1]["content"]) == ""
```

Add to `ai-module/tests/test_task_gate_interrupt.py`:

```python
def test_no_user_address_requires_address_phase(monkeypatch):
    def fake_submit(user_id, history, latest, *, address_hint="", coords=None,
                    session_id="", image_url="", image_file_id=None,
                    request_id="", draft=None):
        assert address_hint == ""
        return {"action": "ask_address", "message": "请提供具体地址"}

    monkeypatch.setattr("tools.hazard_submit.submit_from_history", fake_submit)
    state = {
        "user_id": 1,
        "messages": [ag.HumanMessage(content="小区门口有消防通道被堵")],
        "issues": [{"subcategory_code": "fire_lane_blocked"}],
        "categories": ["fire_lane_blocked"],
        "missing": [],
        "report_mode": "full",
        "address_text": "",
        "task_draft": {"categoryList": ["消防安全/消防通道占用"], "address": ""},
    }
    update = ag.submit_task(state)
    assert update.goto == "task_gate"
    assert update.update["task_phase"] == "address"
```

- [ ] **Step 2: Run the new tests and verify they fail**

Run:

```powershell
python -m pytest ai-module/tests/test_location_guard.py::test_legal_text_is_not_an_address ai-module/tests/test_location_guard.py::test_location_extraction_ignores_assistant_report_text ai-module/tests/test_task_gate_interrupt.py::test_no_user_address_requires_address_phase -q
```

Expected: failures showing the legal sentence is accepted, the assistant report contributes to extraction, or the gate does not remain in `address` phase.

- [ ] **Step 3: Implement the minimal backend fix**

In `ai-module/tools/hazard_submit.py`:

```python
_LEGAL_TEXT_RE = re.compile(
    r"(禁止|不得|擅自|应当|违法|处罚|条例|规定|范围内|法律责任|责令|整改)"
)


def _looks_like_address(text: str) -> bool:
    value = _as_text(text)
    if len(value) < 4:
        return False
    if _LEGAL_TEXT_RE.search(value):
        return False
    return bool(_ADDRESS_HINT_RE.search(value))


def _user_messages(history):
    return [
        item for item in (history or [])
        if isinstance(item, dict) and item.get("role") == "user"
    ]
```

Inside `extract_location`, construct `user_history = _user_messages(history)`, derive `user_latest` from the last user message or `latest`, and use only that rendered text for the LLM prompt and regex fallback. Do not include assistant messages in the address prompt or fallback source.

- [ ] **Step 4: Run the tests and verify they pass**

Run:

```powershell
python -m pytest ai-module/tests/test_location_guard.py ai-module/tests/test_task_gate_interrupt.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit the backend address contract**

```powershell
git add ai-module/tools/hazard_submit.py ai-module/core/assistant_graph.py ai-module/tests/test_location_guard.py ai-module/tests/test_task_gate_interrupt.py
git commit -m "fix(ai): require user-sourced address before task creation"
```

---

### Task 2: Add a reusable address picker

**Files:**
- Create: `frontend/src/utils/address-confirmation.mjs`
- Create: `frontend/src/components/AddressPicker.vue`
- Create: `frontend/tests/address-confirmation.test.mjs`

**Interfaces:**
- `normalizeAddressSelection(candidate)` returns `{ address, longitude, latitude, district }`.
- `canSubmitTask({ address, longitude, latitude })` returns a boolean.
- `AddressPicker` props: `modelValue: string`, `disabled: boolean`; emits `update:modelValue(name)`, `select({ address, longitude, latitude, district })`. The selected object is normalized by `normalizeAddressSelection`.

- [ ] **Step 1: Write failing pure-function tests**

```javascript
import test from 'node:test'
import assert from 'node:assert/strict'
import { canSubmitTask, normalizeAddressSelection } from '../src/utils/address-confirmation.mjs'

test('requires a concrete address or coordinates', () => {
  assert.equal(canSubmitTask({ address: '', longitude: null, latitude: null }), false)
  assert.equal(canSubmitTask({ address: '三明市梅列区东新四路', longitude: null, latitude: null }), true)
  assert.equal(canSubmitTask({ address: '', longitude: 117.63, latitude: 26.26 }), true)
})

test('normalizes a selected AMap result', () => {
  assert.deepEqual(
    normalizeAddressSelection({ name: '三明万达广场', address: '三明市梅列区东新四路', location: { lng: 117.63, lat: 26.26 } }),
    { address: '三明市梅列区东新四路 三明万达广场', longitude: 117.63, latitude: 26.26, district: '' },
  )
})
```

- [ ] **Step 2: Run the tests and verify they fail**

```powershell
node --test frontend/tests/address-confirmation.test.mjs
```

Expected: FAIL because `frontend/src/utils/address-confirmation.mjs` does not exist.

- [ ] **Step 3: Implement the pure helpers**

`frontend/src/utils/address-confirmation.mjs` must contain the two exported functions above. `canSubmitTask` accepts a non-empty trimmed address or two finite numeric coordinates. `normalizeAddressSelection` must not mutate its input.

- [ ] **Step 4: Implement `AddressPicker.vue`**

The component must:

- Render an address input with a search button.
- Load AMap lazily using `VITE_AMAP_KEY`; request `AMap.AutoComplete` and `AMap.PlaceSearch`.
- Show candidate results and select one on click.
- Emit `select` with normalized address and coordinates.
- If AMap is unavailable, use the authenticated server-side search fallback; the search query itself must never become a selected address.
- Never emit a non-empty address for a failed/empty selection.
- Use `aria-label="搜索地址"` and `data-testid="address-picker"`.

- [ ] **Step 5: Run frontend tests and SFC compilation**

```powershell
npm test
npm run build
```

Expected: PASS. The existing `compileHazardTaxonomyConsumers.mjs` must also compile the new component if it imports the address helper.

- [ ] **Step 6: Commit the address picker**

```powershell
git add frontend/src/utils/address-confirmation.mjs frontend/src/components/AddressPicker.vue frontend/tests/address-confirmation.test.mjs
git commit -m "feat(frontend): add searchable address picker"
```

---

### Task 3: Integrate address selection into task confirmation

**Files:**
- Modify: `frontend/src/views/HomeView.vue`
- Modify: `ai-module/core/assistant_graph.py` only if the SSE draft contract needs an explicit coordinate field.

- [ ] **Step 1: Write a failing task-card test**

Add a Node test that asserts a draft with no address renders the address phase and the confirmation action is disabled; selecting a valid address enables the action and persists `longitude`/`latitude` in the submitted payload.

- [ ] **Step 2: Run the test and verify it fails**

```powershell
node --test frontend/tests/address-confirmation.test.mjs
```

Expected: FAIL because the current card has no address picker and no submit gate.

- [ ] **Step 3: Replace the plain address input**

In the `confirm_create_task` card:

```vue
<AddressPicker
  v-model="msg.interrupt.draft.address"
  :disabled="analyzing"
  @select="onAddressSelected(msg, $event)"
/>
```

`onAddressSelected` must set `msg.interrupt.draft.address`, `longitude`, and `latitude`. `handleInterruptAction` must send the same three fields in the structured `interrupt_reply`.

The confirm button must be disabled when `canSubmitTask(draft)` is false. Do not rely on the backend to repair an empty address after the user has clicked confirm.

- [ ] **Step 4: Run frontend tests and build**

```powershell
npm test
npm run build
```

Expected: PASS.

- [ ] **Step 5: Commit the task-card integration**

```powershell
git add frontend/src/views/HomeView.vue frontend/src/utils/address-confirmation.mjs frontend/tests/address-confirmation.test.mjs
git commit -m "fix(frontend): require address selection before task submit"
```

---

### Task 4: Add the end-to-end regression case

**Files:**
- Modify: `ai-module/tests/test_hazard_submit_payload.py`
- Modify: `ai-module/tests/test_task_gate_interrupt.py`
- Create: `docs/evidence/2026-11-28-address-confirmation-smoke.md`

- [ ] **Step 1: Add a no-address end-to-end test**

The test sends a report with two complete hazards and no user address, then asserts:

```text
after_report -> task_gate(address)
no submit_from_history call with accepted action
no task_accepted event
```

Then resume with:

```json
{"decision":"confirm","address":"三明市梅列区东新四路 1 号","longitude":117.63,"latitude":26.26}
```

and assert the submitted payload contains the address and coordinates.

- [ ] **Step 2: Run the test and verify it fails**

```powershell
python -m pytest ai-module/tests/test_task_gate_interrupt.py -q
```

Expected: FAIL until the address phase and payload integration are complete.

- [ ] **Step 3: Implement the minimal state/payload changes**

Ensure `task_gate` accepts `longitude` and `latitude` from the resume dict, and `submit_task` passes them as `coords` to `submit_from_history`.

- [ ] **Step 4: Run the relevant suites**

```powershell
python -m pytest ai-module/tests/test_task_gate_interrupt.py ai-module/tests/test_hazard_submit_payload.py -q
```

Expected: PASS.

- [ ] **Step 5: Write the manual smoke record**

Record:

- test input without address;
- observed `ask_address` phase;
- searched/selected address;
- submitted payload;
- Java/MQ acceptance and polling result;
- no task created before address confirmation.

- [ ] **Step 6: Commit the regression coverage and smoke record**

```powershell
git add ai-module/tests/test_hazard_submit_payload.py ai-module/tests/test_task_gate_interrupt.py docs/evidence/2026-11-28-address-confirmation-smoke.md
git commit -m "test(ai): cover address-gated task creation"
```

---

## Acceptance Commands

Run all of the following before claiming completion:

```powershell
python -m pytest ai-module/tests eval/vision/v3/tests/test_v3_manifest.py -q --ignore=ai-module/tests/test_memory_store.py
```

```powershell
cd frontend
npm test
npm run build
```

```powershell
$env:JAVA_HOME='E:\java\IntelliJ IDEA 2025.2.1\jbr'
$env:Path=$env:JAVA_HOME+'\bin;'+$env:Path
& 'E:\java\tools\apache-maven-3.9.16\bin\mvn.cmd' test -q
```

Expected:

- Python: all non-remote-memory tests pass.
- Frontend: all Node tests and Vue compilation pass.
- Frontend build: succeeds.
- Maven: succeeds.
- Manual smoke: no task is accepted until the address phase receives either a valid model-extracted address or an explicitly selected candidate with finite coordinates.

## Out of Scope

- Reopening the taxonomy migration.
- Changing the current report wording unless it violates the address/task gate contract.
- Replacing AMap with a different provider.
- Changing production environment secrets.
---

## Post-Smoke Finding: Server-Side Address Search Fallback

**Date:** 2026-11-28

**Observation:** On the deployed page, the address picker is rendered and the confirmation gate works, but `AMap.PlaceSearch` returns `地址搜索失败` for the existing JavaScript key. The backend `AMAP_WEB_KEY` geocoder succeeds for the same concrete address. This means the browser key is not a reliable search transport.

### Task 5: Add a backend AMap search fallback

**Files:**
- Modify: `ai-module/tools/amap_geo.py`
- Modify: `ai-module/server.py`
- Modify: `safety-web/src/main/java/com/safety/web/service/AiService.java`
- Modify: `safety-web/src/main/java/com/safety/web/controller/AiController.java`
- Modify: `frontend/src/components/AddressPicker.vue`
- Add: `ai-module/tests/test_amap_search.py`
- Modify: `safety-web/src/test/java/com/safety/web/service/AiServiceInternalTokenTest.java`

- [ ] Add a failing Python test for parsing AMap `place/text` POIs and preserving `name`, `address`, `district`, and coordinates.
- [ ] Add a Java `AiService` proxy test for `/address/search`.
- [ ] Implement `search_places(keyword)` with the server-side `AMAP_WEB_KEY`; never expose that key to the browser.
- [ ] Add `GET /api/ai/address/search` in Python and the Java proxy.
- [ ] In `AddressPicker`, use the browser AMap `PlaceSearch` first, then call the backend endpoint when the browser key/search is unavailable.
- [ ] Run Python, Java, frontend tests/build; deploy the three components; verify a real online address search and confirm payload.

---

## Revision: Preserve Original Task Card, Add Address Modal, Remove Meta Report Text

**User requirement:** Do not replace the original task confirmation card. The card must keep category, severity, description, and the original actions. Its address field must be read-only, showing the address inferred by the model; a polished “搜索/更改地址” button opens a visual address-search modal where the user can search, view map candidates, and select a replacement address. A-class slot completeness remains the hard gate for offering task creation.

**Additional report rule:** The report must not include process/meta sentences such as “上一轮已建议联系物业清理并视情况上报，结论不再重复。长期占用这一事实带来的增量如下”. Reports should directly state the current facts, analysis, and actions.

- [ ] Add frontend tests for read-only card address, address-change modal, and map candidate selection.
- [ ] Add backend report post-processing tests for removing the meta sentences.
- [ ] Keep `can_offer_task_creation`'s `missing=[]` and `report_mode != preliminary` gates unchanged.
