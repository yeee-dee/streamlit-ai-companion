# ============================================
# AI Chat Bot 镜像
# 基于 Python 3.11，运行 Streamlit 前端 + Agent 工具 + RAG 知识库
# ============================================
FROM python:3.11-slim

# 避免 pyc 缓存，保持镜像精简
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 工作目录：容器内项目根
WORKDIR /app

# 先复制依赖清单并安装，充分利用 Docker 层缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码（data/session/.env 由 .dockerignore 排除，运行时挂载）
COPY codes/ /app/codes/

# Streamlit 配置：容器内运行必须绑定 0.0.0.0
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# 暴露 Streamlit 默认端口
EXPOSE 8501

# 启动命令：进入 codes 目录运行 main.py
WORKDIR /app/codes
CMD ["streamlit", "run", "frontend/main.py"]
