# Infrastructure dashboard

Import `dashboard.json` into Grafana and select a Prometheus data source
that can query the node exporter metrics. Adjust the data source and scrape
labels to match your environment.

CPU, memory and root filesystem panels show percentages. The memory and disk
queries exclude zero-sized totals so invalid capacity samples do not produce
misleading percentages. The disk panel also excludes common temporary and
container filesystem types.

The availability panel displays Prometheus `up` for each scrape target.
A value of 1 means the scrape succeeded and 0 means it failed. This metric
does not measure application uptime. A missing series can mean the target
was removed or is no longer discovered. The Prometheus rules include
separate checks for the example application and node exporter jobs.

Legends include both job and instance so targets with the same instance
label in different scrape jobs remain distinguishable.
