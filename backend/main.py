"""TCL TV Control Center - local API. Run: python -m backend (port 8777, binds 127.0.0.1 only)."""
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from . import tv

app = FastAPI(title="TCL TV Control Center", docs_url=None, redoc_url=None)
FRONT = Path(__file__).resolve().parent.parent / "frontend" / "index.html"
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    # Defence against DNS rebinding / cross-site requests: only accept our own origin.
    host = (request.headers.get("host") or "").split(":")[0]
    origin = request.headers.get("origin")
    if host not in ALLOWED_HOSTS:
        return JSONResponse({"detail": "forbidden host"}, status_code=403)
    if request.method != "GET":
        if origin is None or origin.split("//")[-1].split(":")[0] not in ALLOWED_HOSTS:
            return JSONResponse({"detail": "forbidden origin"}, status_code=403)
    return await call_next(request)


def guard(fn, *a):
    try:
        return fn(*a)
    except tv.TvError as e:
        raise HTTPException(502, str(e))


@app.get("/")
def index():
    return FileResponse(FRONT, headers={"Cache-Control": "no-store"})


@app.get("/api/status")
def status():
    if tv._user_disconnected:
        return {"connected": False, "error": "Disconnected by user - open Connection and press Connect"}
    try:
        return {"connected": True, **tv.connect()}
    except tv.TvError as e:
        return {"connected": False, "error": str(e)}


@app.get("/api/overview")
def overview():
    return guard(tv.overview)


@app.get("/api/packages")
def packages():
    return guard(tv.packages)


class PkgChange(BaseModel):
    action: str
    reason: str
    confirm: bool = False


@app.post("/api/packages/{pkg}/state")
def package_state(pkg: str, body: PkgChange):
    if not body.confirm:
        raise HTTPException(400, "confirmation required")
    if not body.reason.strip():
        raise HTTPException(400, "reason required")
    return guard(tv.set_package, pkg, body.action, body.reason.strip()[:200])


@app.get("/api/changes")
def changes():
    return tv.changes()


@app.post("/api/changes/{cid}/rollback")
def rollback(cid: str):
    return guard(tv.rollback, cid)


from . import monitor


@app.get("/api/monitor")
def monitor_poll(since: float = 0, window: int = 900, interval: int = 0):
    """Client poll. Starting/continuing sampling is tied to clients polling (see monitor.py)."""
    monitor.touch(interval or None)
    return monitor.query(since or None, max(60, min(window, 7 * 86400)))


# ---------------------------------------------------------------- connection manager
class AddrBody(BaseModel):
    address: str


class PairBody(BaseModel):
    address: str
    code: str


@app.get("/api/connection")
def connection():
    return guard(tv.connection_state)


@app.post("/api/connection/connect")
def conn_connect():
    return guard(tv.user_connect)


@app.post("/api/connection/disconnect")
def conn_disconnect():
    return guard(tv.disconnect)


@app.post("/api/connection/reconnect")
def conn_reconnect():
    return guard(tv.reconnect)


@app.get("/api/connection/diagnostics")
def conn_diag():
    return guard(tv.diagnostics)


@app.post("/api/connection/address")
def conn_address(body: AddrBody):
    return guard(tv.set_address, body.address)


@app.post("/api/connection/pair")
def conn_pair(body: PairBody):
    return guard(tv.pair, body.address, body.code)


# ---------------------------------------------------------------- DNS & privacy
from . import privacy


class DnsBody(BaseModel):
    preset: str
    hostname: str = ""
    confirm: bool = False


@app.get("/api/privacy")
def privacy_state():
    return guard(privacy.state)


@app.post("/api/privacy/test")
def privacy_test():
    return guard(privacy.lookup_test)


@app.post("/api/privacy/dns")
def privacy_dns(body: DnsBody):
    if not body.confirm:
        raise HTTPException(400, "confirmation required")
    return guard(privacy.set_dns, body.preset, body.hostname)


@app.get("/api/monitor/apps")
def monitor_apps(window: int = 3600):
    return monitor.app_names(max(60, min(window, 7 * 86400)))


@app.get("/api/monitor/app")
def monitor_app(name: str, window: int = 900, since: float = 0):
    return guard(monitor.app_series, name, max(60, min(window, 7 * 86400)), since or None)


# ---------------------------------------------------------------- benchmarks
from . import bench


class BenchStart(BaseModel):
    label: str
    scenario: str
    duration: int = 120
    interval: int = 2
    notes: str = ""
    confirm: bool = False


@app.get("/api/bench/scenarios")
def bench_scenarios():
    return bench.SCENARIOS


@app.get("/api/bench/runs")
def bench_runs():
    return bench.runs()


@app.post("/api/bench/start")
def bench_start(body: BenchStart):
    if not body.confirm:
        raise HTTPException(400, "confirmation required")
    return guard(bench.start, body.label, body.scenario, body.duration, body.interval, body.notes)


@app.get("/api/bench/status")
def bench_status():
    return bench.status()


@app.post("/api/bench/cancel")
def bench_cancel():
    return bench.cancel()


@app.get("/api/bench/compare")
def bench_compare(ids: str):
    return guard(bench.compare, ids.split(","))


@app.post("/api/bench/delete/{rid}")
def bench_delete(rid: str):
    return guard(bench.delete, rid)


# ---------------------------------------------------------------- health report (read-only)
from . import health


@app.get("/api/health")
def health_report():
    return guard(health.report)
