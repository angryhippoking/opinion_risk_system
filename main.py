"""
舆情风险监测平台 — 启动入口

用法:
    python main.py                  # 启动 API + 前端（一键全启动）
    python main.py --no-frontend    # 仅启动 API，不拉起前端
    python main.py --host 0.0.0.0 --port 8080
"""

import sys
import os
import subprocess
import signal
import atexit

# 确保项目根目录在 sys.path
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

_frontend_proc = None


def _start_frontend():
    """启动前端 dev server（子进程）"""
    global _frontend_proc
    frontend_dir = os.path.join(ROOT, "frontend")
    if not os.path.isdir(frontend_dir):
        print(f"⚠️  前端目录不存在: {frontend_dir}，跳过前端启动")
        return

    # Windows 下用 cmd /c npm run dev，避免 shell 问题
    cmd = ["cmd", "/c", "npm", "run", "dev"] if sys.platform == "win32" else ["npm", "run", "dev"]
    try:
        _frontend_proc = subprocess.Popen(
            cmd,
            cwd=frontend_dir,
            # 不吞输出，直接打印到控制台，方便看报错
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
        )
        print(f"🌐 前端启动中: http://localhost:5173 (PID: {_frontend_proc.pid})")
        # 等 2 秒检查是否立即崩溃
        import time
        time.sleep(2)
        if _frontend_proc.poll() is not None:
            print(f"⚠️  前端进程已退出（exit code: {_frontend_proc.returncode}），请检查上方报错")
            _frontend_proc = None
    except FileNotFoundError:
        print("⚠️  未找到 npm，请确认 Node.js 已安装。前端需手动启动: cd frontend && npm run dev")


def _stop_frontend():
    """停止前端子进程"""
    global _frontend_proc
    if _frontend_proc and _frontend_proc.poll() is None:
        _frontend_proc.terminate()
        try:
            _frontend_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _frontend_proc.kill()
        print("前端已停止")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="舆情风险监测平台")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口")
    parser.add_argument("--reload", action="store_true", help="开发模式热重载")
    parser.add_argument("--no-frontend", action="store_true", help="不启动前端 dev server")
    parser.add_argument("--generate-report", nargs=3,
                        metavar=("TYPE", "START", "END"),
                        help="直接生成报告: daily 2026-07-15 2026-07-16")
    args = parser.parse_args()

    if args.generate_report:
        # 命令行直接生成报告模式
        report_type, time_start, time_end = args.generate_report
        from agent.reporter import ReporterAgent

        print(f"正在生成 {report_type} 报告: {time_start} ~ {time_end}")
        agent = ReporterAgent()
        md = agent.generate(report_type, time_start, time_end)
        print(md)
        return

    # 启动 API 服务（后台线程），等就绪后再拉前端
    import uvicorn
    import threading
    import socket
    from api.app import app

    def _run_api():
        uvicorn.run(app, host=args.host, port=args.port, reload=args.reload)

    api_thread = threading.Thread(target=_run_api, daemon=True)
    api_thread.start()
    print(f"🚀 API 启动中: http://{args.host}:{args.port}")

    # 等 API 端口就绪（最多 10 秒）
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", args.port), timeout=0.2):
                break
        except OSError:
            import time
            time.sleep(0.2)

    print(f"🚀 API 就绪: http://{args.host}:{args.port}")
    print(f"📄 API 文档: http://{args.host}:{args.port}/docs")

    # API 就绪后再启动前端，避免 proxy error
    if not args.no_frontend:
        _start_frontend()
        atexit.register(_stop_frontend)

    # 主线程等待（Ctrl+C 退出）
    try:
        api_thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        _stop_frontend()


if __name__ == "__main__":
    main()
