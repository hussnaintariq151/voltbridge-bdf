FROM node:20-alpine AS builder

WORKDIR /workspace

COPY package.json ./
COPY packages ./packages
COPY apps/frontend ./apps/frontend

RUN npm install

# Empty base URL routes API calls through Nginx reverse proxy (/api/v1/...)
ENV VITE_API_BASE_URL=""
RUN npm run build --workspace=@bdf/frontend

FROM nginx:1.27-alpine
COPY apps/frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /workspace/apps/frontend/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
