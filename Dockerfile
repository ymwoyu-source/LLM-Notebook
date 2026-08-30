# ---------- 阶段 1：构建前端 ----------
FROM node:20-alpine AS webbuild
WORKDIR /web
COPY web/package*.json ./
RUN npm install
COPY web/ ./
# 构建产物输出到 /server/static（vite --outDir ../server/static）
RUN npm run build

# ---------- 阶段 2：Python 运行时 ----------
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# 先装依赖，利用层缓存
COPY server/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# 复制后端代码与前端产物
COPY server/ ./
COPY --from=webbuild /server/static ./static

# 注册 python3 内核（供 jupyter_client 发现）
RUN python -m ipykernel install --name python3

# 数据目录（SQLite 落盘，可挂载卷持久化）
RUN mkdir -p /app/data
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
