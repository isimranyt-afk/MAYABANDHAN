FROM cheaperinference/omniroute:latest

# Render provides one public HTTP port. Use OmniRoute single-port mode so
# the dashboard and /api + /v1 endpoints are reachable through the same URL.
ENV PORT=10000 \
    APP_BIND_HOST=0.0.0.0 \
    REQUIRE_API_KEY=true \
    OMNIROUTE_MEMORY_MB=1024

EXPOSE 10000
