# Dispatcharr monitoring

The manually installed Dispatcharr2OTel 1.1.5 plugin sends OTLP/HTTP to
`http://alloy-local.monitoring.svc.cluster.local:4318`. Metrics arrive every
60 seconds. Keep client identity aggregated and client IP, source URL,
user and per-client statistics disabled. Use event-based tracing only.

Grafana provisions the Dispatcharr folder, dashboard and alert group on
startup. The existing Grafana notification policy handles routing. This
deployment uses local Prometheus and Loki datasource UIDs. When changing
the provisioning files, update the pod annotation in helm-release.yaml
to reload the subPath mounts. Removing provisioned alerts requires an
explicit deleteRules entry in Grafana provisioning.

The drop alert compares each provider with its 24-hour maximum and can
also fire after intentional group changes. Refresh errors use a 15-minute
hold because a status gauge does not count failed import attempts. Expiry
is provider-reported. The channel inventory includes hidden PPV entries,
so only TV channels are checked for missing sources. Database backup age
requires a separate signal from the backup job or storage server.
