# Prometheus alert rules

`alert_rules.yml` defines CPU, memory, disk-space, and target-availability
alerts. The adjacent `alert_rules_test.yml` uses synthetic time series to check
thresholds, pending periods, alert labels and annotations, and recovery behavior.
These tests do not require a Prometheus server or cloud resources.
Separate alerts detect when the application or node-exporter scrape target
disappears entirely, because `up == 0` alone cannot detect a missing time series.
The disk alert and Grafana panel ignore zero-sized filesystems and common
container/temporary filesystem types to reduce false positives.

Scrape targets use service DNS names (`node-exporter` and `myapp-service`) rather
than Prometheus container loopback. Make those names resolvable on the Prometheus
network or update the targets to the service names used in your cluster. The app
target uses the Kubernetes Service port 80, which forwards to container port 8080.
The alertmanager target also uses service DNS (`alertmanager:9093`); provide an
Alertmanager Service with that name on the Prometheus network or adjust the
target before enabling alert delivery. `localhost` would point back to Prometheus
itself when these services run in separate containers or pods.

Run the same rule tests used by CI from the repository root with Docker:

```sh
docker run --rm --entrypoint /bin/promtool \
  -v "$PWD/5-monitoring/prometheus:/etc/prometheus:ro" \
  -w /etc/prometheus \
  prom/prometheus:v3.2.1 test rules alert_rules_test.yml
```

Validate the scrape and alert-manager configuration with:

```sh
docker run --rm --entrypoint /bin/promtool \
  -v "$PWD/5-monitoring/prometheus:/etc/prometheus:ro" \
  prom/prometheus:v3.2.1 check config /etc/prometheus/prometheus.yml
```
