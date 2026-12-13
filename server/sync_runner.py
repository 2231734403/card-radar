# -*- coding: utf-8 -*-
"""
Web 端手动触发增量爬虫调度器（零第三方依赖）：
  - 单模块互斥锁：同一游戏同一时间最多只运行 1 个抓取子进程，杜绝重复并发
  - 默认透传 --retry-network：仅跳过网络异常项退避，继续尊重 404 未上架冷却
  - Windows 下使用 CREATE_NO_WINDOW 静默拉起，绝不闪烁控制台黑框
  - 实时缓存最近 60 行输出日志，供设置页轮询展示
"""
from collections import deque
import logging
import os
import subprocess
import sys
import threading
import time

from server.config import PROJECT_ROOT

log = logging.getLogger("server.sync")

SCRAPER_SPEC = {
    "pjsk": ("scraper/scrape.py", "scrape.log"),
    "bandori": ("scraper/bandori_scrape.py", "bandori_scrape.log"),
    "shinycolors": ("scraper/shinycolors_scrape.py", "shinycolors_scrape.log"),
    "onotes": ("scraper/onotes_scrape.py", "onotes_scrape.log"),
}

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _read_tail_lines(path, limit=25):
    if not path or not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = deque((ln.rstrip("\r\n") for ln in f), maxlen=limit)
        return list(lines)
    except OSError:
        return []


class SyncRunner:
    def __init__(self, registry, data_dir, project_root=None):
        self.registry = registry
        self.data_dir = data_dir
        self.project_root = project_root or PROJECT_ROOT
        self._lock = threading.RLock()
        self._states = {}  # mod_id -> state dict
        self._logs = {}    # mod_id -> deque[str]
        self._procs = {}   # mod_id -> Popen

    def _log_path(self, mod_id):
        spec = SCRAPER_SPEC.get(mod_id)
        if not spec:
            return ""
        return os.path.join(self.data_dir, "logs", spec[1])

    def _script_path(self, mod_id):
        spec = SCRAPER_SPEC.get(mod_id)
        if not spec:
            return ""
        return os.path.join(self.project_root, *spec[0].split("/"))

    def _snapshot_locked(self, mod):
        mid = mod.id
        st = self._states.get(mid) or {
            "mod": mid,
            "state": "idle",
            "running": False,
            "startedAt": None,
            "finishedAt": None,
            "exitCode": None,
            "retryNetwork": True,
            "error": "",
        }
        mem_lines = list(self._logs.get(mid) or ())
        tail = mem_lines[-25:] if mem_lines else _read_tail_lines(self._log_path(mid), limit=15)
        summary = mod.status_summary()
        return {
            "mod": mid,
            "name": mod.name,
            "routeId": mod.route_id,
            "sourceName": mod.source_name,
            "schedule": mod.schedule_text,
            "cardCount": summary["cardCount"],
            "lastRun": summary["lastRun"],
            "lastResult": summary["lastResult"],
            "retryPending": summary["retryPending"],
            "state": st["state"],
            "running": st["running"],
            "startedAt": st["startedAt"],
            "finishedAt": st["finishedAt"],
            "exitCode": st["exitCode"],
            "retryNetwork": st["retryNetwork"],
            "error": st["error"],
            "logTail": tail,
        }

    def status(self, mod_key=None):
        with self._lock:
            if mod_key:
                mod = self.registry.require(mod_key)
                return self._snapshot_locked(mod)
            mods = self.registry.all()
            items = {m.id: self._snapshot_locked(m) for m in mods}
            any_running = any(v["running"] for v in items.values())
            return {
                "anyRunning": any_running,
                "modules": items,
            }

    def start(self, mod_key, retry_network=True):
        mod = self.registry.require(mod_key)
        mid = mod.id
        script = self._script_path(mid)
        if not script or not os.path.isfile(script):
            raise FileNotFoundError(f"找不到模块 {mid} 的爬虫脚本")

        with self._lock:
            cur = self._states.get(mid)
            if cur and cur.get("running"):
                return {"ok": True, "alreadyRunning": True, "task": self._snapshot_locked(mod)}

            cmd = [sys.executable, "-X", "utf8", script]
            if retry_network:
                cmd.append("--retry-network")

            env = os.environ.copy()
            env["PYTHONUTF8"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            kwargs = {
                "cwd": self.project_root,
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "bufsize": 1,
                "env": env,
            }
            if sys.platform == "win32" and _CREATE_NO_WINDOW:
                kwargs["creationflags"] = _CREATE_NO_WINDOW

            proc = subprocess.Popen(cmd, **kwargs)
            buf = deque(maxlen=60)
            self._logs[mid] = buf
            self._procs[mid] = proc
            self._states[mid] = {
                "mod": mid,
                "state": "running",
                "running": True,
                "startedAt": int(time.time() * 1000),
                "finishedAt": None,
                "exitCode": None,
                "retryNetwork": bool(retry_network),
                "error": "",
            }
            log.info("已启动手动增量同步：%s（pid=%s，retry_network=%s）", mid, proc.pid, retry_network)

        threading.Thread(target=self._watch, args=(mid, proc, buf), daemon=True).start()
        return {"ok": True, "alreadyRunning": False, "task": self.status(mid)}

    def _watch(self, mid, proc, buf):
        err_msg = ""
        code = -1
        try:
            if proc.stdout:
                for line in proc.stdout:
                    text = line.rstrip("\r\n")
                    if text:
                        with self._lock:
                            buf.append(text)
            code = proc.wait()
        except Exception as exc:  # noqa: BLE001
            err_msg = str(exc)
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
        finally:
            if proc.stdout:
                try:
                    proc.stdout.close()
                except Exception:  # noqa: BLE001
                    pass
            final_state = "ok" if code == 0 else "partial" if code == 2 else "error"
            if final_state == "error" and not err_msg:
                err_msg = f"同步退出码 {code}"
            with self._lock:
                st = self._states.get(mid)
                if st:
                    st["running"] = False
                    st["state"] = final_state
                    st["exitCode"] = code
                    st["finishedAt"] = int(time.time() * 1000)
                    st["error"] = err_msg
                self._procs.pop(mid, None)
            log.info("手动增量同步结束：%s -> %s（exit=%s）", mid, final_state, code)
