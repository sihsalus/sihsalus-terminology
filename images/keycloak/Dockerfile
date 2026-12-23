FROM quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43 AS upstream

# Update UBI packages and their RPM database together until the upstream image
# includes the fixes for glibc (CVE-2026-136270), NSS (CVE-2026-149235) and
# SQLite (CVE-2026-154739 and CVE-2026-154740).
FROM registry.access.redhat.com/ubi9/ubi:9.9@sha256:b53a088876cc7b894a4facb45f9e9833bd13f33c017208932ad24d263314c7b9 AS os-update
COPY --from=upstream / /mnt/rootfs/
# Refresh OS packages when the source revision changes.
ARG SOURCE_COMMIT
RUN dnf --installroot=/mnt/rootfs --releasever=9 --setopt=install_weak_deps=False \
        upgrade -y glibc glibc-common glibc-langpack-en nspr nss nss-softokn \
        nss-softokn-freebl nss-sysinit nss-util sqlite-libs \
    && rpm --root /mnt/rootfs -q glibc glibc-common glibc-langpack-en nspr nss nss-softokn \
        nss-softokn-freebl nss-sysinit nss-util sqlite-libs \
    && dnf --installroot=/mnt/rootfs clean all

FROM scratch AS keycloak
COPY --from=os-update /mnt/rootfs/ /
ENV LANG=en_US.UTF-8 KC_RUN_IN_CONTAINER=true
USER 1000
EXPOSE 8080 8443 9000

FROM keycloak AS builder
RUN /opt/keycloak/bin/kc.sh build --db=postgres --health-enabled=true --metrics-enabled=true \
    --http-relative-path=/auth --http-management-relative-path=/

FROM keycloak
COPY --from=builder /opt/keycloak/ /opt/keycloak/
COPY --chown=1000:0 themes/sihsalus /opt/keycloak/themes/sihsalus
ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_METRICS_ENABLED=true \
    KC_CACHE=ispn \
    KC_HTTP_RELATIVE_PATH=/auth \
    KC_HTTP_MANAGEMENT_RELATIVE_PATH=/
# The management listener stays private; the application runs behind the HTTPS proxy.
HEALTHCHECK --interval=15s --timeout=5s --start-period=180s --retries=12 \
    CMD bash -ec "{ printf 'HEAD /health/ready HTTP/1.0\\r\\n\\r\\n' >&0; grep 'HTTP/1.0 200'; } 0<>/dev/tcp/localhost/9000"
ARG SOURCE_COMMIT
LABEL org.opencontainers.image.source="https://github.com/sihsalus/sihsalus-terminology" \
      org.opencontainers.image.revision="${SOURCE_COMMIT}" \
      org.opencontainers.image.version="26.8.2" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="quay.io/keycloak/keycloak:26.8.2" \
      org.opencontainers.image.base.digest="sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43"
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
