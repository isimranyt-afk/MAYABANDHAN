FROM cheaperinference/omniroute:latest

# Render exposes one public HTTP port. OmniRoute's dashboard is the public entry point.
ENV DASHBOARD_PORT=10000 \
    API_PORT=10001 \
    LIVE_WS_PORT=10002 \
    APP_BIND_HOST=0.0.0.0 \
    REQUIRE_API_KEY=true \
    OMNIROUTE_MEMORY_MB=1024

EXPOSE 10000
