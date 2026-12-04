# ============================================================================
# Multi-stage Dockerfile for the Oracle Database MCP Java Toolkit on Cloud Run
# - Stage 1 (builder): Compiles the pinned upstream commit of `oracle/mcp`
# - Stage 2 (runtime): Runs as non-root `appuser` (UID 10001) with HTTPS TLS
#   and Bearer token authentication enforced by `entrypoint.sh`.
# ============================================================================
# Build stage: pin upstream Oracle Database MCP Java Toolkit from oracle/mcp
FROM maven:3.9.12-eclipse-temurin-17 AS builder

ARG ORACLE_MCP_COMMIT=daf1bb3114e7058effb2cc7403dd8c490822efee
WORKDIR /build

RUN curl -fsSL "https://github.com/oracle/mcp/archive/${ORACLE_MCP_COMMIT}.tar.gz" \
    | tar -xz --strip-components=3 "mcp-${ORACLE_MCP_COMMIT}/src/oracle-db-mcp-java-toolkit" && \
    mvn -B -q -DskipTests clean package

# Runtime stage: Eclipse Temurin JDK 17 (includes keytool and OpenJDK 17 runtime)
FROM eclipse-temurin:17-jdk

RUN useradd -r -u 10001 appuser && \
    mkdir -p /app /ext && chown -R appuser:appuser /app /ext

WORKDIR /app
COPY --from=builder /build/target/oracle-db-mcp-toolkit-*.jar /app/oracle-db-mcp-toolkit.jar
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod 0755 /app/entrypoint.sh && chown appuser:appuser /app/oracle-db-mcp-toolkit.jar /app/entrypoint.sh

USER appuser

EXPOSE 8443
ENTRYPOINT ["/app/entrypoint.sh"]
