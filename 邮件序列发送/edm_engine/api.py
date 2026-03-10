#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenClaw / 外部调度用 API：触发 EDM 引擎运行、查询状态。

启动：uvicorn api:app --host 0.0.0.0 --port 8000
"""

import os
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

# 确保从 edm_engine 目录加载 engine
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in os.sys.path:
    os.sys.path.insert(0, str(SCRIPT_DIR))

app = FastAPI(
    title="东南亚假睫毛 EDM 引擎 API",
    description="数据在云端(Sheets)、大脑在 AI(Gemini)、执行在内存、痕迹在发件箱。",
    version="1.0.0",
)

# 上次运行结果（内存，不落盘）
_last_run = {"at": None, "result": None, "error": None}


@app.post("/run")
async def trigger_run():
    """触发一轮发信。引擎从 Google Sheet 读名单，按 36h 序列与回信检测执行，结果仅返回内存统计。"""
    global _last_run
    try:
        from engine import run_engine
        result = run_engine()
        _last_run = {"at": datetime.utcnow().isoformat() + "Z", "result": result, "error": None}
        return JSONResponse(content=_last_run)
    except Exception as e:
        _last_run["error"] = str(e)
        _last_run["at"] = datetime.utcnow().isoformat() + "Z"
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status")
async def get_status():
    """返回最近一次运行的统计与时间。"""
    if _last_run.get("at") is None:
        return {"status": "idle", "message": "尚未执行过 /run"}
    return {
        "status": "ok",
        "last_run_at": _last_run["at"],
        "result": _last_run.get("result"),
        "error": _last_run.get("error"),
    }


@app.get("/checklist")
async def get_checklist(n: int = 7):
    """
    生成发送前清单：5–7 封（默认 7）待发邮件，含 Gemini 根据公司近期动态生成的寒暄，仅返回不发送、不落盘。
    """
    try:
        from engine import generate_send_checklist
        out = generate_send_checklist(batch_size=max(1, min(15, n)))
        return JSONResponse(content=out)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
