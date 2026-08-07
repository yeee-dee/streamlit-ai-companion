# ============================================
# AI Chat Bot 镜像：多 Agent 智能客服
# 同时运行 FastAPI（8000）+ Streamlit（8501）
# 包含 ODBC Driver 18 for SQL Server（pyodbc 连接生产库）
# ============================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 安装系统依赖：gcc 编译 + ODBC Driver 18 for SQL Server
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ curl gnupg unixodbc unixodbc-dev \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/$(cat /etc/os-release | grep VERSION_CODENAME | cut -d= -f2)/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && rm -rf /var/lib/apt/lists/*

# 依赖安装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY backend/ /app/backend/
COPY api/ /app/api/
COPY frontend/ /app/frontend/
COPY tests/ /app/tests/
COPY alembic/ /app/alembic/
COPY alembic.ini /app/
COPY config.py /app/

# 数据目录
COPY data/ /app/data/
COPY session/ /app/session/

# Streamlit 配置
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

EXPOSE 8000 8501

# 同时启动 FastAPI 和 Streamlit
CMD ["sh", "-c", "uvicorn api.app:app --host 0.0.0.0 --port 8000 & streamlit run frontend/main.py --server.port 8501"]
