#!/bin/bash
cd "$(dirname "$0")"
PY="../../venv/bin/python3"
if [ ! -f "$PY" ]; then
  PY="python3"
fi
CSV="../products_dashboard_result (1).csv"
if [ ! -f "$CSV" ]; then
  CSV="../products_dashboard_result_1.csv"
fi
"$PY" 生成新品时段着色表到GoogleSheets.py --csv "$CSV" --title "产品Dashboard_新品时段着色"
