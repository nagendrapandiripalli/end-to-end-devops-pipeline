# Alert response runbook

Use these checks to gather evidence before changing production workloads. Follow
the service owner's change and incident process before restarting or scaling a
system.

## HighCPUUsage

1. Confirm the affected instance and whether CPU pressure is sustained across
   the five-minute alert window.
2. Check node and pod usage with `kubectl top node` and `kubectl top pods -A`.
3. Compare the start time with recent releases, batch jobs, and traffic changes.
4. Check CPU requests, limits, throttling, and replica counts before changing
   capacity. Record the impact and the action taken.

## HighMemoryUsage

1. Confirm available memory and identify the affected node and workloads.
2. Use `kubectl top node` and `kubectl top pods -A` to find the largest users.
3. Inspect pod restarts, OOMKilled events, and recent deployment changes with
   `kubectl describe pod` and `kubectl logs --previous` where applicable.
4. Compare observed usage with requests and limits. Preserve logs and metrics
   before restarting a workload.

## DiskSpaceLow

1. Confirm the affected root filesystem and inspect both free space and inodes.
2. Identify recent log growth, temporary files, and container image usage.
3. Do not delete application data or container state without the host owner's
   approval. Use the approved cleanup procedure and verify recovery afterward.
4. Review retention and capacity trends if usage is expected to rise again.

## ServiceDown

1. Check whether the target remains down and inspect the related deployment,
   pods, service, and EndpointSlices with `kubectl get` and `kubectl describe`.
2. Review pod events and current and previous container logs.
3. Verify the readiness endpoint, service port mapping, and recent rollout
   status. A missing endpoint can indicate that all pods are unready.
4. Restore service using the approved rollback or recovery procedure, then
   confirm the target returns to `up == 1` and the alert resolves.

## ApplicationTargetMissing

1. Check the configured application target in `prometheus.yml` and confirm its
   service DNS name resolves from the Prometheus network.
2. Verify the Service exists and exposes port 80, then check that ready
   EndpointSlices contain the application pods.
3. Review Prometheus target status and configuration reload errors. Restore the
   target only after confirming the intended service endpoint.

## NodeExporterTargetMissing

1. Check node-exporter deployment health and the `node-exporter:9100` service
   endpoint from the Prometheus network.
2. Review Prometheus target status and recent configuration or network changes.
3. Restore exporter coverage and confirm node metrics resume before relying on
   host resource alerts.
