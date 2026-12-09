# AI Test Hub — 前端镜像（Vite 构建 + nginx 静态托管 + /api 反代后端）

# ---- 1. 构建阶段 ----
FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ---- 2. 运行阶段 ----
FROM nginx:1.27-alpine
# nginx 配置：托管 dist/ 静态文件，并把 /api 反代到后端容器
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
