FROM nginxinc/nginx-unprivileged:1.31.7-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e
COPY container/nginx.conf /etc/nginx/conf.d/default.conf
ARG APP_PORT=4749
RUN sed -i "s/host.docker.internal:4749;/host.docker.internal:${APP_PORT};/" /etc/nginx/conf.d/default.conf
COPY web /usr/share/nginx/html
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --start-interval=1s CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
