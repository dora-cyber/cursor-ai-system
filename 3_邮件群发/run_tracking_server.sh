#!/bin/bash
# 启动邮件打开追踪服务（自动创建 venv 并安装 Flask）
# 用法：
#   ./run_tracking_server.sh          前台运行（关终端即停）
#   ./run_tracking_server.sh -b       后台持续运行（关终端也继续）
#   ./run_tracking_server.sh status   查看是否在运行
#   ./run_tracking_server.sh stop     停止后台服务
cd "$(dirname "$0")"
PID_FILE="$PWD/.tracking_server.pid"
LOG_FILE="$PWD/tracking_server.log"
PORT="${PORT:-8765}"

cmd_status() {
    if [ -f "$PID_FILE" ]; then
        pid=$(cat "$PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            echo "✅ tracking_server 正在运行 (PID $pid)"
            echo "   报告: http://localhost:$PORT/report"
            return 0
        fi
        rm -f "$PID_FILE"
    fi
    echo "⏹ tracking_server 未运行"
    return 1
}

cmd_stop() {
    if [ -f "$PID_FILE" ]; then
        pid=$(cat "$PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null
            echo "✅ 已停止 tracking_server (PID $pid)"
        fi
        rm -f "$PID_FILE"
    else
        echo "⏹ 未找到运行中的 tracking_server"
    fi
}

cmd_start_background() {
    if [ -f "$PID_FILE" ]; then
        pid=$(cat "$PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            echo "✅ tracking_server 已在运行 (PID $pid)"
            echo "   报告: http://localhost:$PORT/report"
            return 0
        fi
        rm -f "$PID_FILE"
    fi
    if [ ! -d "venv" ]; then
        echo "创建虚拟环境..."
        python3 -m venv venv
    fi
    source venv/bin/activate
    pip install -q flask
    echo "启动 tracking_server（后台）..."
    export PORT="$PORT"
    nohup python tracking_server.py >> "$LOG_FILE" 2>&1 &
    echo $! > "$PID_FILE"
    sleep 1
    if kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "✅ 已在后台运行，可关闭此终端"
        echo "   报告: http://localhost:$PORT/report"
        echo "   日志: $LOG_FILE"
    else
        echo "❌ 启动失败，查看: tail -20 $LOG_FILE"
        rm -f "$PID_FILE"
    fi
}

cmd_start_foreground() {
    if [ ! -d "venv" ]; then
        echo "创建虚拟环境..."
        python3 -m venv venv
    fi
    source venv/bin/activate
    pip install -q flask
    echo "启动 tracking_server（前台），Ctrl+C 停止"
    export PORT="$PORT"
    python tracking_server.py
}

case "${1:--}" in
    status)
        cmd_status
        ;;
    stop)
        cmd_stop
        ;;
    -b|--background|bg)
        cmd_start_background
        ;;
    *)
        cmd_start_foreground
        ;;
esac
