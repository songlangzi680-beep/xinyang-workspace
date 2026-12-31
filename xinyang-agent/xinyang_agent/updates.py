"""动态自动接入更新（v0.8）：像刷「动态」一样发现新免费模型并自动接入。

lele 的要求：这些动态全部接入、自动更新，有新的自动更新接入。
实现方式（诚实版）：
- 来源一：已配置 Key 的渠道官方 ``GET /models``（catalog.refresh_all），
  新免费模型自动加入目录与自动选择，失效自动下线、首选自动更换。
- 来源二：公开免费模型追踪源（无需 Key）：
  * OpenRouter 公开模型列表（只认 :free / 定价为 0 的模型）；
  * models.dev 公开目录（只认 input/output 定价都为 0 的模型，
    且能对应到已接入渠道的才自动接入；对应不上的新渠道只登记
    「待核实」，不自动调用，等人工核查免费规则后再接入）。
- 安全边界：只自动接入正规免费/开源；付费模型绝不自动加入自动调用；
  盗 key/共享 key/逆向代理类来源不在来源名单里，永不接入；
  免费判定拿不准的一律登记待核实，不自动调用。
- 会记录请求内容的渠道（如 AMD Token Factory、Kilo 免费端点）带
  privacy_note 隐私提醒且 backup_only，只作备用通道排在自动选择最后。
- 定时检查：后台线程按设置间隔（默认开、24 小时）自动检查；
  前台「🔄 模型更新」面板可手动「立即检查更新」、开关自动更新、
  改间隔，并看最近发现（来源/接入状态）与更新日志。
- 没配置任何 Key 时，公开追踪源仍可查；已配置渠道那一路查不了，
  结果里如实标注 skipped，不假装查过。

网络层可注入（json_fetcher），测试用假实现，不发真实请求。
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from .catalog import ModelCatalog, is_free_model
from .config import PROJECT_ROOT
from .providers import PROVIDERS_BY_ID

DEFAULT_STATE_PATH = PROJECT_ROOT / "data" / "dynamic_updates.json"
MAX_DISCOVERIES = 200

# 公开追踪源（无需 Key）。只放正规公开目录，不放中转/共享 key 站。
PUBLIC_SOURCES = (
    {
        "id": "openrouter-public",
        "name": "OpenRouter 公开模型列表",
        "url": "https://openrouter.ai/api/v1/models",
        "provider": "openrouter",
        "note": "只认 :free 后缀或定价为 0 的模型；接入后需配 OpenRouter 免费 Key 才能调用",
    },
    {
        "id": "models-dev",
        "name": "models.dev 公开目录",
        "url": "https://models.dev/api.json",
        "provider": None,
        "note": "只认定价为 0 的模型；能对应已接入渠道的自动接入，新渠道登记待核实不自动调用",
    },
)

# models.dev 的 provider id -> 光枢已接入渠道 id（只映射核查过的）
MODELS_DEV_PROVIDER_MAP = {
    "openrouter": "openrouter",
    "groq": "groq",
    "cerebras": "cerebras",
    "cohere": "cohere",
    "cloudflare-workers-ai": "cloudflare",
    "siliconflow": "siliconflow",
    "zhipuai": "bigmodel",
    "alibaba": "dashscope",
    "moonshotai": "moonshot",
    "minimax": "minimax",
    "deepseek": "deepseek-premium",
}

JsonFetcher = Callable[[str], object]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def default_json_fetcher(url: str) -> object:
    request = urllib.request.Request(
        url, headers={"User-Agent": "GuangshuAgent/0.8 (+local)"})
    try:
        with urllib.request.urlopen(request, timeout=25) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"动态来源返回 {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"无法连接动态来源：{exc}") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError("动态来源返回了无法解析的内容") from exc


def _is_zero_price(value: object) -> bool:
    try:
        return float(value) == 0.0  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def classify_external(model: str, pricing: dict | None = None) -> str:
    """外部动态里一个模型的免费判定：free / pending / paid。

    保守规则：:free 后缀或定价明确为 0 才算 free；定价明确大于 0
    算 paid（不接入自动调用）；没有定价信息又无 free 标记算 pending
    （只登记待核实）。
    """
    low = (model or "").strip().lower()
    if not low:
        return "pending"
    if low.endswith((":free", "/free", "-free")) or low == "openrouter/free":
        return "free"
    if isinstance(pricing, dict) and pricing:
        inputs = [pricing.get(k) for k in ("prompt", "input") if k in pricing]
        outputs = [pricing.get(k) for k in ("completion", "output") if k in pricing]
        if inputs and outputs:
            if all(_is_zero_price(v) for v in inputs + outputs):
                return "free"
            return "paid"
    return "pending"


class DynamicUpdates:
    """动态自动更新：检查来源、自动接入、发现记录、定时调度。"""

    def __init__(self, catalog: ModelCatalog, settings_store=None,
                 state_path: str | Path | None = None,
                 json_fetcher: JsonFetcher | None = None):
        self.catalog = catalog
        self.settings_store = settings_store
        self.state_path = Path(state_path) if state_path else DEFAULT_STATE_PATH
        self.json_fetcher = json_fetcher or default_json_fetcher
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ---------------- 设置 ----------------
    def settings(self) -> dict:
        if self.settings_store is not None:
            return self.settings_store.get_update_settings()
        return {"enabled": True, "interval_hours": 24}

    def save_settings(self, payload: dict) -> dict:
        if self.settings_store is None:
            raise ValueError("本地设置存储未启用（服务需通过 python3 app.py 启动）")
        return self.settings_store.save_update_settings(payload)

    # ---------------- 状态/发现记录 ----------------
    def _load_state(self) -> dict:
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        data.setdefault("last_checked_at", None)
        data.setdefault("discoveries", [])
        data.setdefault("source_status", {})
        return data

    def _save_state(self, data: dict) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        tmp.replace(self.state_path)

    def status(self) -> dict:
        state = self._load_state()
        settings = self.settings()
        last = state.get("last_checked_at")
        next_at = None
        if settings["enabled"] and last:
            try:
                next_at = _iso(datetime.fromisoformat(last)
                               + timedelta(hours=settings["interval_hours"]))
            except ValueError:
                next_at = None
        return {
            "settings": settings,
            "last_checked_at": last,
            "next_check_at": next_at,
            "sources": [
                {"id": "provider-models", "name": "已配置渠道官方模型列表",
                 "note": "配了 Key 的渠道查 /models；没配 Key 的查不了，如实标注跳过"},
                *[{k: s[k] for k in ("id", "name", "note")}
                  for s in PUBLIC_SOURCES],
            ],
            "source_status": state.get("source_status") or {},
            "discoveries": list(reversed(
                (state.get("discoveries") or [])[-50:])),
            "changelog": self.catalog.changelog(),
            "total_models": len(self.catalog.catalog()),
            "privacy_note": ("会记录请求内容的渠道（如 AMD Token Factory、"
                             "Kilo 免费端点）只作备用通道，敏感资料不要发进去"),
        }

    # ---------------- 检查 ----------------
    def check_now(self, gateway) -> dict:
        """立即检查全部来源：新免费模型自动接入，待核实只登记。"""
        with self._lock:
            return self._check_locked(gateway)

    def _check_locked(self, gateway) -> dict:
        state = self._load_state()
        discoveries: list[dict] = list(state.get("discoveries") or [])
        seen = {(d.get("provider"), d.get("model"), d.get("status"))
                for d in discoveries}
        added, pending, removed, source_status = [], [], [], {}

        def record(provider_id, provider_name, model, source, status, detail):
            key = (provider_id, model, status)
            if key in seen:
                return
            seen.add(key)
            item = {"at": _iso(_now()), "provider": provider_id,
                    "provider_name": provider_name, "model": model,
                    "source": source, "status": status, "detail": detail}
            discoveries.append(item)
            (added if status == "added" else
             pending if status == "pending" else removed).append(item)

        # 来源一：已配置渠道官方 /models（catalog 负责接入/下线/更换）
        refresh = self.catalog.refresh_all(gateway)
        checked = [r for r in refresh["refreshed"] if r.get("ok")]
        failed = [r for r in refresh["refreshed"] if not r.get("ok")]
        source_status["provider-models"] = {
            "ok": not failed,
            "checked_providers": len(checked),
            "skipped_unconfigured": len(refresh["skipped_unconfigured"]),
            "errors": [r.get("error") for r in failed][:5],
            "note": ("没配置 Key 的渠道查不了官方列表（已跳过 "
                     f"{len(refresh['skipped_unconfigured'])} 家），"
                     "公开追踪源仍会查"),
        }
        for result in refresh["refreshed"]:
            provider = PROVIDERS_BY_ID.get(result["provider"])
            name = provider.name if provider else result["provider"]
            for model in result.get("added") or []:
                record(result["provider"], name, model,
                       "已配置渠道官方模型列表", "added",
                       "新的免费模型，已自动加入自动选择")
            for model in result.get("removed") or []:
                record(result["provider"], name, model,
                       "已配置渠道官方模型列表", "removed",
                       "接口已无此模型，自动下线")

        # 来源二：公开追踪源（无需 Key）
        for source in PUBLIC_SOURCES:
            try:
                payload = self.json_fetcher(source["url"])
            except Exception as exc:
                source_status[source["id"]] = {"ok": False, "error": str(exc)}
                continue
            try:
                if source["id"] == "openrouter-public":
                    summary = self._ingest_openrouter(payload, record)
                else:
                    summary = self._ingest_models_dev(payload, record)
                source_status[source["id"]] = {"ok": True, **summary}
            except Exception as exc:
                source_status[source["id"]] = {
                    "ok": False, "error": f"解析动态来源失败：{exc}"}

        state.update({
            "last_checked_at": _iso(_now()),
            "discoveries": discoveries[-MAX_DISCOVERIES:],
            "source_status": source_status,
        })
        self._save_state(state)
        return {
            "ok": True,
            "checked_at": state["last_checked_at"],
            "added": added, "pending": pending, "removed": removed,
            "source_status": source_status,
            "discoveries": list(reversed(discoveries[-50:])),
            "changelog": self.catalog.changelog(),
            "total_models": len(self.catalog.catalog()),
            "note": ("新免费模型已自动接入自动选择（免费优先）；"
                     "待核实的不自动调用；付费不加入。"),
        }

    def _ingest_openrouter(self, payload, record) -> dict:
        provider = PROVIDERS_BY_ID["openrouter"]
        items = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise ValueError("OpenRouter 列表格式不符合预期")
        free_models, paid = [], 0
        for item in items:
            if not isinstance(item, dict):
                continue
            model = str(item.get("id") or "").strip()
            verdict = classify_external(model, item.get("pricing"))
            if verdict == "free" and is_free_model(provider, model):
                free_models.append(model)
            elif verdict == "paid":
                paid += 1
        result = self.catalog.ingest_discovered(
            provider, free_models, source="OpenRouter 公开动态")
        for model in result["added"]:
            record(provider.id, provider.name, model,
                   "OpenRouter 公开动态", "added",
                   "公开动态发现的免费模型，已自动加入自动选择"
                   "（需配 OpenRouter 免费 Key 才能调用）")
        return {"free_models": len(free_models), "paid_skipped": paid,
                "newly_added": len(result["added"])}

    def _ingest_models_dev(self, payload, record) -> dict:
        if not isinstance(payload, dict):
            raise ValueError("models.dev 目录格式不符合预期")
        free_total, added_total, pending_total, paid = 0, 0, 0, 0
        for source_pid, spec in payload.items():
            if not isinstance(spec, dict):
                continue
            models = spec.get("models")
            if not isinstance(models, dict):
                continue
            provider = PROVIDERS_BY_ID.get(
                MODELS_DEV_PROVIDER_MAP.get(str(source_pid), ""))
            for model_id, model_spec in models.items():
                if not isinstance(model_spec, dict):
                    continue
                cost = model_spec.get("cost")
                verdict = classify_external(str(model_id), cost)
                if verdict == "paid":
                    paid += 1
                    continue
                if verdict != "free":
                    continue
                free_total += 1
                if provider is None or provider.tier == "premium" \
                        or provider.api_kind != "chat" \
                        or not is_free_model(provider, str(model_id)):
                    # 新渠道/顶级/判定拿不准：只登记待核实，不自动调用
                    before = pending_total
                    record(str(source_pid),
                           str(spec.get("name") or source_pid),
                           str(model_id), "models.dev 公开动态", "pending",
                           "发现定价为 0 的模型，但渠道未核查免费规则，"
                           "只登记待核实，不自动调用")
                    pending_total = before + 1
                    continue
                result = self.catalog.ingest_discovered(
                    provider, [str(model_id)], source="models.dev 公开动态")
                for model in result["added"]:
                    added_total += 1
                    record(provider.id, provider.name, model,
                           "models.dev 公开动态", "added",
                           "公开动态发现的免费模型，已自动加入自动选择")
        return {"free_models": free_total, "newly_added": added_total,
                "pending": pending_total, "paid_skipped": paid}

    # ---------------- 定时调度 ----------------
    def due(self) -> bool:
        settings = self.settings()
        if not settings["enabled"]:
            return False
        last = self._load_state().get("last_checked_at")
        if not last:
            return True
        try:
            return _now() >= datetime.fromisoformat(last) + timedelta(
                hours=settings["interval_hours"])
        except ValueError:
            return True

    def start_scheduler(self, gateway, tick_seconds: float = 60.0) -> None:
        """启动后台定时检查线程（服务启动时调用；重复调用无副作用）。"""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()

        def loop() -> None:
            while not self._stop.wait(tick_seconds):
                try:
                    if self.due():
                        self.check_now(gateway)
                except Exception:
                    pass  # 定时检查失败不拖垮服务，下个周期再试

        self._thread = threading.Thread(
            target=loop, name="guangshu-dynamic-updates", daemon=True)
        self._thread.start()
        # 启动后尽快做第一次到期检查（不阻塞启动）
        threading.Thread(
            target=lambda: self.due() and self.check_now(gateway),
            name="guangshu-dynamic-updates-first", daemon=True).start()

    def stop_scheduler(self) -> None:
        self._stop.set()
