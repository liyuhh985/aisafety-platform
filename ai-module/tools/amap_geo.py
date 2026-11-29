"""高德地理编码：地址 -> 坐标 + 行政区。失败降级返回空坐标（不抛错）。"""
import logging
import requests
from config import AMAP_WEB_KEY

LOGGER = logging.getLogger(__name__)
GEO_URL = "https://restapi.amap.com/v3/geocode/geo"
PLACE_URL = "https://restapi.amap.com/v3/place/text"


def _empty():
    return {"longitude": None, "latitude": None,
            "province": "", "city": "", "district": "", "level": ""}


def _text(value) -> str:
    """高德行政区字段类型不稳定（未命中时 district 可能是空数组 []/None），收敛成 str。"""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "".join(_text(item) for item in value)
    return str(value).strip()


def geocode(address: str) -> dict:
    """返回 {longitude, latitude, province, city, district, level}。

    - 地址空、无 key、超时、返回异常 -> 全部降级为空，坐标 None，不抛错。
    - 命中 -> 坐标浮点 + 行政区；level=道路/门牌/POI 等。
    """
    if not address or not str(address).strip():
        return _empty()
    if not AMAP_WEB_KEY:
        LOGGER.warning("AMAP_WEB_KEY 未配置，地理编码降级")
        return _empty()
    try:
        resp = requests.get(
            GEO_URL,
            params={"address": str(address).strip(), "key": AMAP_WEB_KEY},
            timeout=5,
        )
        data = resp.json()
    except Exception as e:  # noqa: BLE001
        LOGGER.warning("amap geocode 请求失败 address=%s error=%s", address, e)
        return _empty()
    if data.get("status") != "1":
        LOGGER.warning("amap geocode info=%s address=%s", data.get("info"), address)
        return _empty()
    geocodes = data.get("geocodes") or []
    if not geocodes:
        return _empty()
    g = geocodes[0]
    loc = g.get("location") or ""
    lng, lat = None, None
    if "," in loc:
        parts = loc.split(",", 1)
        try:
            lng = float(parts[0])
            lat = float(parts[1])
        except ValueError:
            lng = lat = None
    return {
        "longitude": lng,
        "latitude": lat,
        "province": g.get("province", ""),
        "city": g.get("city", ""),
        "district": _text(g.get("district")),
        "level": g.get("level", ""),
    }


def _location_pair(value):
    """AMap location 字符串 -> (lng, lat)；坏值返回 (None, None)。"""
    if not value or "," not in str(value):
        return None, None
    left, right = str(value).split(",", 1)
    try:
        return float(left), float(right)
    except (TypeError, ValueError):
        return None, None


def search_places(keyword: str, limit: int = 8) -> list[dict]:
    """用服务端 Web Key 搜索地址，供浏览器 Key 不可用时降级。

    返回值只包含前端地址选择器需要的字段；AMAP_WEB_KEY 永不返回给浏览器。
    搜索失败、无 Key、超时或上游格式异常统一返回空列表，不抛错。
    """
    text = str(keyword or "").strip()
    if not text or not AMAP_WEB_KEY:
        return []
    try:
        size = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        size = 8
    try:
        resp = requests.get(
            PLACE_URL,
            params={
                "key": AMAP_WEB_KEY,
                "keywords": text,
                "offset": size,
                "page": 1,
                "extensions": "all",
            },
            timeout=5,
        )
        data = resp.json()
    except Exception as e:  # noqa: BLE001
        LOGGER.warning("amap place search failed keyword=%s error=%s", text, e)
        return []
    if data.get("status") != "1":
        LOGGER.warning("amap place search rejected info=%s keyword=%s",
                       data.get("info"), text)
        return []
    result = []
    for poi in (data.get("pois") or [])[:size]:
        if not isinstance(poi, dict):
            continue
        longitude, latitude = _location_pair(poi.get("location"))
        name = _text(poi.get("name"))
        address = _text(poi.get("address"))
        if not name and not address:
            continue
        result.append({
            "id": _text(poi.get("id")),
            "name": name,
            "address": address,
            "district": _text(poi.get("adname")) or _text(poi.get("cityname")),
            "longitude": longitude,
            "latitude": latitude,
        })
    return result
