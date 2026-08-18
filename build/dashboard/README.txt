双击 start_dashboard.bat 启动写作仪表盘

新版 HITL 工作台默认使用 legacy-current 兼容作品上下文，提供全书 10 卷 × 每卷10篇 × 每篇20章矩阵、AI 标记、人工反馈、全局变量和多维写作库建议。

也可以显式启动：
  python server.py --project-id legacy-current

或:
  cd build/dashboard
  python dashboard_server.py

浏览器会自动打开 http://127.0.0.1:8765
