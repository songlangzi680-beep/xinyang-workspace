"""免费大模型目录自动更新（v0.4）：发现新模型、自动更换、更新日志。

lele 的要求：有新的强大免费大模型出现时自动更新、自动更换。
实现方式（诚实版）：
- 配置了某家 Key 时，调用该家 OpenAI-compatible 的 ``GET {base}/models``
  发现它当前提供的模型；只保留判定为免费的（见 is_free_model 的保守规则，
  拿不准的宁可不加入，绝不把付费模型悄悄塞进自动选择）。
- 新发现的免费模型自动加入目录，并按「强度分」参与自动选择排序；
  之前发现过、这次接口里消失的模型标记为已下线并自动降级，
  若它曾是该家首选，则首选自动更换为当前最强者，并记一条更换日志。
- 没配置 Key 的家用内置目录（providers 注册表名单），前台有手动
  「刷新模型目录」入口；刷新结果与新增/移除/更换记录保存在
  本地 data/model_catalog.json，前台「更新日志」可见。
- 强度分是启发式估计（参数量、版本号、max/pro 等关键词），不是跑分；
  它只决定免费模型之间的尝试顺序，失败仍会自动切下一家。

网络层可注入（fetcher），测试时用假实现，不发真实请求。
"""
from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from .config import PROJECT_ROOT
from .providers import PROVIDERS, PROVIDERS_BY_ID, Provider

DEFAULT_CATALOG_PATH = PROJECT_ROOT / "data" / "model_catalog.json"
MAX_CHANGELOG = 200

# fetcher(provider, api_key, base_url) -> 模型 id 列表；失败抛异常
Fetcher = Callable[[Provider, str, str], list]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ----------------------------------------------------------------------
# 免费判定（保守：拿不准不加入）
# ----------------------------------------------------------------------
def is_free_model(provider: Provider, model: str) -> bool:
    """判断某家接口返回的模型是否可按免费加入目录。

    规则按各家计费方式保守设定；注册表内置名单永远算免费（已核查）。
    trial 家的模型整家都是试用额度，加入但保持 trial 分组、排在真免费之后。
    """
    model = (model or "").strip()
    if not model:
        return False
    if provider.api_kind != "chat":
        return False  # 非聊天类别不参与免费聊天目录自动发现
    if model in provider.catalog_models():
        return True
    pid = provider.id
    low = model.lower()
    if provider.tier == "premium":
        return False  # 顶级付费模型绝不自动加入免费目录
    if provider.tier == "trial":
        return True  # 试用额度整家可用，但分组/排序仍按 trial
    if pid == "bigmodel":
        return "flash" in low  # 智谱只有 Flash 系列 ¥0
    if pid in ("openrouter", "nous"):
        return low.endswith(":free") or low == "openrouter/free"
    if pid in ("kilo", "requesty"):
        # 聚合网关免费/付费混排：只认带 free 标记的型号
        return low.endswith((":free", "/free", "-free")) or low == "kilo-auto/free"
    if pid == "zai":
        return "flash" in low  # Z.ai 国际站只有 Flash 系列免费，旗舰付费
    if pid == "streamlake":
        return "air" in low  # 快手万擎只有 KAT-Coder-Air 长期免费
    if pid in ("amd-token-factory", "dots", "sensenova", "ant-ling",
               "unisound", "moark", "vercel", "llm7"):
        # 免费池/积分/精选子集口径不一，接口不带价格：只认内置已核查名单，
        # 未知型号拿不准不加入，避免误把付费模型当免费自动调用。
        return False
    if pid == "siliconflow":
        # 硅基流动只有标价 ¥0 的小模型免费，接口不带价格：只认已知 ¥0 名单
        return False
    if pid in ("modelscope", "groq", "sambanova", "cohere", "nvidia",
               "cloudflare", "gemini", "longcat", "spark", "ovh"):
        # 这些家的免费层覆盖接口列出的模型（有速率/每日上限，非按量扣费）
        return True
    return False


# ----------------------------------------------------------------------
# 强度分（启发式，只用于免费模型之间的排序）
# ----------------------------------------------------------------------
_PARAM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*b\b", re.I)
# 版本号：glm-5 / glm-4.7 / qwen3 / qwen2.5（排除参数量如 235b）
_VERSION_RE = re.compile(r"(?:^|[-_/v]|[a-z])(\d+)(?:\.(\d+))?(?![\db])")


def strength_score(model: str) -> float:
    """估计模型强度：参数量越大越强，版本号越高越新，关键词微调。"""
    low = (model or "").lower()
    score = 0.0
    params = [float(m) for m in _PARAM_RE.findall(low)]
    if params:
        score += min(max(params), 1000.0)  # 参数量（B）封顶，避免异常值
    version = _VERSION_RE.search(low)
    if version:
        score += int(version.group(1)) * 10 + int(version.group(2) or 0)
    for word, delta in (("max", 25), ("ultra", 25), ("pro", 15),
                        ("plus", 8), ("turbo", 5), ("flash", -5),
                        ("lite", -15), ("mini", -15), ("small", -20),
                        ("tiny", -25), ("free", 0)):
        if word in low:
            score += delta
    return score


def rank_models(models: list[str]) -> list[str]:
    """按强度从强到弱排序（同分保持原序）。"""
    return sorted(models, key=strength_score, reverse=True)


# ----------------------------------------------------------------------
# 默认网络层：GET {base}/models
# ----------------------------------------------------------------------
def default_fetcher(provider: Provider, api_key: str, base_url: str) -> list:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/models",
        method="GET",
        headers={} if api_key in ("", "anonymous") else {
            provider.auth_header: (f"Bearer {api_key}"
                                   if provider.auth_header == "Authorization"
                                   else api_key)},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{provider.name} 模型接口返回 {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"无法连接 {provider.name} 模型接口：{exc}") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError(f"{provider.name} 模型接口返回了无法解析的内容") from exc
    items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise RuntimeError(f"{provider.name} 模型接口返回格式不符合预期")
    ids = []
    for item in items:
        mid = item.get("id") if isinstance(item, dict) else None
        if isinstance(mid, str) and mid.strip():
            ids.append(mid.strip())
    return ids


# ----------------------------------------------------------------------
# 目录存储 + 刷新
# ----------------------------------------------------------------------
class ModelCatalog:
    """本地模型目录：内置名单打底 + 接口发现的新免费模型 + 更新日志。

    文件格式 data/model_catalog.json：
    {"providers": {"bigmodel": {"discovered": [...], "deprecated": [...],
                                 "best": "glm-...", "checked_at": "..."}},
     "changelog": [{"at","provider","provider_name","kind","model","detail"}]}
    kind: added（新增）/ removed（下线）/ replaced（首选更换）/ checked（检查）
    """

    def __init__(self, path: str | Path | None = None,
                 fetcher: Fetcher | None = None):
        self.path = Path(path) if path else DEFAULT_CATALOG_PATH
        self.fetcher = fetcher or default_fetcher
        self._lock = threading.Lock()

    # ---------------- 读 ----------------
    def load(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"providers": {}, "changelog": []}
        if not isinstance(data, dict):
            return {"providers": {}, "changelog": []}
        if not isinstance(data.get("providers"), dict):
            data["providers"] = {}
        if not isinstance(data.get("changelog"), list):
            data["changelog"] = []
        return data

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        tmp.replace(self.path)

    def models_for(self, provider: Provider) -> list[str]:
        """某家当前可用免费模型：内置名单 + 已发现未下线，按强度排序。"""
        entry = self.load()["providers"].get(provider.id) or {}
        deprecated = set(entry.get("deprecated") or [])
        merged: list[str] = []
        for name in (*provider.catalog_models(),
                     *(entry.get("discovered") or [])):
            if name and name not in merged and name not in deprecated:
                merged.append(name)
        return rank_models(merged)

    def best_model(self, provider: Provider) -> str:
        """该家当前首选（最强免费模型）；目录为空返回 ""。"""
        models = self.models_for(provider)
        return models[0] if models else ""

    def catalog(self) -> list[dict]:
        """全部目录（含自动发现的新模型与强度分），供前台展示。"""
        data = self.load()
        result = []
        for provider in PROVIDERS:
            entry = data["providers"].get(provider.id) or {}
            discovered = set(entry.get("discovered") or [])
            for model in self.models_for(provider):
                result.append({
                    "provider": provider.id,
                    "provider_name": provider.name,
                    "group": provider.group,
                    "tier": provider.tier,
                    "category": provider.category,
                    "api_kind": provider.api_kind,
                    "model": model,
                    "score": strength_score(model),
                    "discovered": model in discovered
                    and model not in provider.catalog_models(),
                })
        return result

    def changelog(self, limit: int = 50) -> list[dict]:
        return list(reversed(self.load()["changelog"][-limit:]))

    def status(self) -> dict:
        data = self.load()
        return {
            "total_models": len(self.catalog()),
            "providers_checked": {
                pid: (entry or {}).get("checked_at")
                for pid, entry in data["providers"].items()
            },
            "changelog": self.changelog(),
        }

    # ---------------- 刷新（自动更新/自动更换） ----------------
    def refresh_provider(self, provider: Provider, api_key: str,
                         base_url: str) -> dict:
        """刷新一家：发现新免费模型、下线失效模型、首选自动更换。

        返回 {provider, ok, added, removed, replaced, best, error?}。
        接口失败时不改目录（保留旧目录继续用），只回报错误。
        """
        try:
            found = self.fetcher(provider, api_key, base_url)
        except Exception as exc:  # 网络/接口错误：保留旧目录
            return {"provider": provider.id, "ok": False, "error": str(exc),
                    "added": [], "removed": [], "replaced": None,
                    "best": self.best_model(provider)}
        free_found = [m for m in dict.fromkeys(found)
                      if is_free_model(provider, m)]
        with self._lock:
            data = self.load()
            entry = dict(data["providers"].get(provider.id) or {})
            old_discovered = list(entry.get("discovered") or [])
            old_deprecated = set(entry.get("deprecated") or [])
            old_best = entry.get("best") or ""
            builtin = provider.catalog_models()

            added = [m for m in free_found
                     if m not in old_discovered and m not in builtin]
            # 之前发现过、这次接口里没有了 → 下线降级（内置名单不下线，
            # 它是我们核查过的保底；接口偶尔不全也不会误删）
            removed = [m for m in old_discovered if m not in free_found]
            deprecated = sorted((old_deprecated | set(removed))
                                - set(free_found))
            discovered = [m for m in free_found if m not in builtin]

            entry.update({
                "discovered": discovered,
                "deprecated": deprecated,
                "checked_at": _now(),
            })
            data["providers"][provider.id] = entry
            # 先落盘再算首选（best_model 读文件）
            self._save(data)
            new_best = self.best_model(provider)
            entry["best"] = new_best
            replaced = None
            if old_best and new_best and old_best != new_best:
                replaced = {"from": old_best, "to": new_best}
            log = data["changelog"]
            for model in added:
                log.append(self._log(provider, "added", model,
                                     "发现新的免费模型，已自动加入自动选择"))
            for model in removed:
                log.append(self._log(provider, "removed", model,
                                     "接口已无此模型，自动下线降级"))
            if replaced:
                log.append(self._log(
                    provider, "replaced", new_best,
                    f"首选模型自动更换：{old_best} → {new_best}"))
            if not added and not removed and not replaced:
                log.append(self._log(provider, "checked", "",
                                     "已检查，免费模型目录无变化"))
            data["changelog"] = log[-MAX_CHANGELOG:]
            self._save(data)
        return {"provider": provider.id, "ok": True, "added": added,
                "removed": removed, "replaced": replaced, "best": new_best}

    def ingest_discovered(self, provider: Provider, models: list[str],
                          source: str) -> dict:
        """把公开动态发现的免费模型接入目录（不下线已有模型）。

        只接受 is_free_model 判定通过的；新模型记 added 日志并参与
        自动选择排序。返回 {added, best}。
        """
        free = [m for m in dict.fromkeys(models) if is_free_model(provider, m)]
        with self._lock:
            data = self.load()
            entry = dict(data["providers"].get(provider.id) or {})
            old = list(entry.get("discovered") or [])
            builtin = provider.catalog_models()
            added = [m for m in free if m not in old and m not in builtin]
            entry["discovered"] = old + added
            entry["deprecated"] = [m for m in (entry.get("deprecated") or [])
                                   if m not in free]
            entry["checked_at"] = _now()
            data["providers"][provider.id] = entry
            self._save(data)
            best = self.best_model(provider)
            entry["best"] = best
            for model in added:
                data["changelog"].append(self._log(
                    provider, "added", model,
                    f"{source}发现新的免费模型，已自动加入自动选择"))
            data["changelog"] = data["changelog"][-MAX_CHANGELOG:]
            self._save(data)
        return {"added": added, "best": best}

    @staticmethod
    def _log(provider: Provider, kind: str, model: str, detail: str) -> dict:
        return {"at": _now(), "provider": provider.id,
                "provider_name": provider.name, "kind": kind,
                "model": model, "detail": detail}

    def refresh_all(self, gateway) -> dict:
        """刷新所有已配置 Key 的家；没配置的用内置目录并说明。

        gateway: providers.ModelGateway（读有效配置，不回传 key）。
        """
        env = gateway.env
        results, skipped = [], []
        for provider in PROVIDERS:
            if provider.tier == "premium" or provider.api_kind != "chat":
                skipped.append(provider.id)  # 顶级付费/非聊天类不做免费发现
            elif provider.api_key(env) and "{" not in provider.resolved_base_url(env):
                results.append(self.refresh_provider(
                    provider, provider.api_key(env),
                    provider.resolved_base_url(env)))
            else:
                skipped.append(provider.id)
        return {
            "ok": True,
            "refreshed": results,
            "skipped_unconfigured": skipped,
            "note": ("没配置 Key 的家使用内置目录；配置 Key 后点刷新即可"
                     "自动发现新免费模型。付费模型不会加入。"),
            "total_models": len(self.catalog()),
            "changelog": self.changelog(),
        }
