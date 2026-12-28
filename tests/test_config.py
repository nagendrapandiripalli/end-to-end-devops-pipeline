import shutil
import tempfile
import unittest
from pathlib import Path
import sys
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_config import positive_quantity, validate, validate_dashboard

class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = Path(__file__).resolve().parents[1]
        for folder in ["4-orchestration", "5-monitoring"]:
            shutil.copytree(source/folder, self.root/folder)

    def change(self, path, edit):
        f = self.root/path
        data = yaml.safe_load(f.read_text())
        edit(data)
        f.write_text(yaml.safe_dump(data))

    def test_valid(self):
        self.assertEqual(validate(self.root), [])

    def test_bad_service_selector(self):
        self.change("4-orchestration/service.yaml", lambda d: d["spec"]["selector"].update(app="wrong"))
        self.assertIn("Service selector does not match pod labels", validate(self.root))

    def test_bad_target_port(self):
        self.change("4-orchestration/service.yaml", lambda d: d["spec"]["ports"][0].update(targetPort=9999))
        self.assertIn("Service targetPort is not an exposed container port", validate(self.root))

    def test_blocking_budget(self):
        self.change("4-orchestration/pdb.yaml", lambda d: d["spec"].update(minAvailable=3))
        self.assertIn("PDB must leave room for a voluntary disruption", validate(self.root))

    def test_missing_rules(self):
        (self.root/"5-monitoring/prometheus/alert_rules.yml").unlink()
        self.assertTrue(any("rule file missing" in e for e in validate(self.root)))

    def test_invalid_dashboard(self):
        (self.root/"5-monitoring/grafana/dashboard.json").write_text("broken")
        self.assertTrue(any("Invalid configuration" in e for e in validate(self.root)))

    def test_dashboard_panel_queries(self):
        self.assertEqual(validate_dashboard({"panels": [{"title": "CPU", "type": "graph", "targets": [{"expr": "up"}]}]}), [])
        self.assertIn("Grafana dashboard must contain panels", validate_dashboard({"panels": []}))
        self.assertIn("Grafana panel 1 query target must have an expression",
                      validate_dashboard({"panels": [{"title": "CPU", "type": "graph", "targets": [{"expr": " "}]}]}))

    def test_dashboard_rejects_empty_panel_targets(self):
        self.assertIn("Grafana panel 1 must contain query targets",
                      validate_dashboard({"panels": [{"title": "CPU", "type": "graph", "targets": []}]}))

    def test_bad_ingress(self):
        self.change("4-orchestration/ingress.yaml", lambda d: d["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"].update(name="wrong"))
        self.assertIn("Ingress backend does not match Service", validate(self.root))

    def test_ingress_requires_matching_tls_secret(self):
        self.change("4-orchestration/ingress.yaml", lambda d: d["spec"]["tls"][0].update(secretName=""))
        self.assertIn("Ingress TLS secretName must be non-empty", validate(self.root))

    def test_ingress_tls_host_matches_rule(self):
        self.change("4-orchestration/ingress.yaml", lambda d: d["spec"]["tls"][0].update(hosts=["other.example.com"]))
        self.assertIn("Ingress TLS hosts must include every rule host", validate(self.root))

    def test_hpa_targets_sample_deployment(self):
        self.change("4-orchestration/hpa.yaml", lambda d: d["spec"]["scaleTargetRef"].update(name="other"))
        self.assertIn("HPA must target the sample Deployment", validate(self.root))

    def test_hpa_replica_bounds(self):
        self.change("4-orchestration/hpa.yaml", lambda d: d["spec"].update(minReplicas=11, maxReplicas=10))
        self.assertIn("HPA replica bounds must be positive integers with maxReplicas >= minReplicas", validate(self.root))

    def test_hpa_minimum_preserves_pdb_disruption_room(self):
        self.change("4-orchestration/hpa.yaml", lambda d: d["spec"].update(minReplicas=2))
        self.assertIn("HPA minReplicas must exceed PDB minAvailable", validate(self.root))

    def test_hpa_requires_cpu_requests(self):
        def remove_request(d):
            d["spec"]["template"]["spec"]["containers"][0]["resources"]["requests"].pop("cpu")
        self.change("4-orchestration/deployment.yaml", remove_request)
        self.assertIn("CPU HPA requires a utilization target and requests on every container", validate(self.root))

    def test_hpa_requires_memory_requests(self):
        def remove_request(d):
            d["spec"]["template"]["spec"]["containers"][0]["resources"]["requests"].pop("memory")
        self.change("4-orchestration/deployment.yaml", remove_request)
        self.assertIn("MEMORY HPA requires a utilization target and requests on every container", validate(self.root))

    def test_resource_quantity_values(self):
        for value in ["250m", "256Mi", "1.5Gi", "1e3", "1", 2]:
            with self.subTest(value=value):
                self.assertTrue(positive_quantity(value))
        for value in [None, True, "", "0", "0m", "-1", "bad", "1foo"]:
            with self.subTest(value=value):
                self.assertFalse(positive_quantity(value))

    def test_hpa_rejects_zero_and_invalid_requests(self):
        for resource, value in [("cpu", "0m"), ("memory", None)]:
            with self.subTest(resource=resource):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["resources"]["requests"].update({resource: value}))
                self.assertIn(f"Container myapp {resource} request must be a positive quantity", validate(self.root))

    def test_hpa_requires_cpu_request_on_every_container(self):
        def add_sidecar(d):
            d["spec"]["template"]["spec"]["containers"].append({
                "name": "metrics-sidecar",
                "image": "example/metrics:1.0.0",
                "resources": {"requests": {"memory": "64Mi"}},
            })
        self.change("4-orchestration/deployment.yaml", add_sidecar)
        self.assertIn("CPU HPA requires a utilization target and requests on every container", validate(self.root))

    def test_hpa_requires_memory_request_on_every_container(self):
        def add_sidecar(d):
            d["spec"]["template"]["spec"]["containers"].append({
                "name": "metrics-sidecar",
                "image": "example/metrics:1.0.0",
                "resources": {"requests": {"cpu": "50m"}},
            })
        self.change("4-orchestration/deployment.yaml", add_sidecar)
        self.assertIn("MEMORY HPA requires a utilization target and requests on every container", validate(self.root))

    def test_boolean_budget(self):
        self.change("4-orchestration/pdb.yaml", lambda d: d["spec"].update(minAvailable=True))
        self.assertIn("PDB must leave room for a voluntary disruption", validate(self.root))

    def test_boolean_replicas(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"].update(replicas=True))
        self.assertIn("PDB must leave room for a voluntary disruption", validate(self.root))

    def test_bad_deployment_selector(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["selector"]["matchLabels"].update(app="wrong"))
        self.assertIn("Deployment selector does not match pod labels", validate(self.root))

    def test_container_image_must_have_immutable_style_tag(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0].update(image="registry.example.com/myapp:latest"))
        self.assertIn("Container image must use an explicit non-latest tag", validate(self.root))

    def test_container_disables_privilege_escalation(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["securityContext"].update(allowPrivilegeEscalation=True))
        self.assertIn("Container must disable privilege escalation", validate(self.root))

    def test_container_drops_linux_capabilities(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["securityContext"]["capabilities"].update(drop=[]))
        self.assertIn("Container must drop all Linux capabilities", validate(self.root))

    def test_automatic_service_account_token_mounting_is_disabled(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"].update(automountServiceAccountToken=True))
        self.assertIn("Deployment must disable automatic service account token mounting", validate(self.root))

    def test_pod_runs_as_non_root(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["securityContext"].update(runAsNonRoot=False))
        self.assertIn("Pod must run as a non-root user", validate(self.root))

    def test_pod_user_and_group_ids_must_be_non_root(self):
        for field in ["runAsUser", "runAsGroup"]:
            with self.subTest(field=field):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["securityContext"].update({field: 0}))
                self.assertIn(f"Pod {field} must be a positive non-root integer", validate(self.root))

    def test_invalid_rollout_settings(self):
        cases = [
            ("minReadySeconds", -1),
            ("minReadySeconds", True),
            ("progressDeadlineSeconds", 0),
            ("revisionHistoryLimit", -1),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"].update({field: value}))
                self.assertTrue(any(f"Deployment {field} must be an integer" in error for error in validate(self.root)))

    def test_rollout_deadline_exceeds_readiness_window(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"].update(minReadySeconds=300, progressDeadlineSeconds=300))
        self.assertIn("Deployment progressDeadlineSeconds must exceed minReadySeconds", validate(self.root))

    def test_rollout_requires_nonzero_update_capacity(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["strategy"]["rollingUpdate"].update(maxSurge="0%", maxUnavailable=0))
        self.assertIn("RollingUpdate maxSurge and maxUnavailable cannot both be zero", validate(self.root))

    def test_rollout_rejects_invalid_limits(self):
        for value in [True, -1, "bad", "101%"]:
            with self.subTest(value=value):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["strategy"]["rollingUpdate"].update(maxUnavailable=value))
                self.assertTrue(any("RollingUpdate" in error for error in validate(self.root)))

    def test_rollout_allows_large_surge_percentage(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["strategy"]["rollingUpdate"].update(maxSurge="200%"))
        self.assertEqual(validate(self.root), [])

    def test_bad_topology_spread_selector(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["topologySpreadConstraints"][0]["labelSelector"]["matchLabels"].update(app="wrong"))
        self.assertIn("Topology spread selector does not match pod labels", validate(self.root))

    def test_invalid_topology_spread_skew(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["topologySpreadConstraints"][0].update(maxSkew=0))
        self.assertIn("Topology spread maxSkew must be a positive integer", validate(self.root))

    def test_zone_topology_spread_required(self):
        self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"].update(topologySpreadConstraints=[d["spec"]["template"]["spec"]["topologySpreadConstraints"][0]]))
        self.assertIn("Deployment must spread pods across topology.kubernetes.io/zone", validate(self.root))

    def test_invalid_numeric_ports(self):
        # Keep references consistent: relational equality alone must not pass
        # invalid ports, including Python's True == 1 and 8080.0 == 8080.
        for value in [True, False, 0, -1, 65536, 8080.0, "8080", None]:
            with self.subTest(value=value):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["ports"][0].update(containerPort=value))
                self.change("4-orchestration/service.yaml", lambda d: d["spec"]["ports"][0].update(port=value, targetPort=value))
                self.change("4-orchestration/ingress.yaml", lambda d: d["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"].update(number=value))
                errors = validate(self.root)
                for field in ["containerPort", "Service port", "Service targetPort", "Ingress backend port"]:
                    self.assertIn(f"{field} must be an integer from 1 to 65535", errors)

    def test_numeric_port_boundaries(self):
        for value in [1, 65535]:
            with self.subTest(value=value):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["ports"][0].update(containerPort=value))
                self.change("4-orchestration/service.yaml", lambda d: d["spec"]["ports"][0].update(port=value, targetPort=value))
                self.change("4-orchestration/ingress.yaml", lambda d: d["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"].update(number=value))
                def update_probes(d):
                    c = d["spec"]["template"]["spec"]["containers"][0]
                    for name in ["startupProbe", "readinessProbe", "livenessProbe"]:
                        c[name]["httpGet"]["port"] = value
                self.change("4-orchestration/deployment.yaml", update_probes)
                self.assertEqual(validate(self.root), [])

    def test_probe_port_mismatch(self):
        for name in ["startupProbe", "readinessProbe", "livenessProbe"]:
            with self.subTest(probe=name):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0][name]["httpGet"].update(port=9090))
                self.assertIn(f"{name} port must match its container port", validate(self.root))

    def test_missing_probe(self):
        for name in ["startupProbe", "readinessProbe", "livenessProbe"]:
            with self.subTest(probe=name):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0].pop(name))
                self.assertIn(f"{name} must define an HTTP health check", validate(self.root))

    def test_invalid_probe_port(self):
        for value in [True, 0, 65536, "8080", 8080.0]:
            with self.subTest(port=value):
                self.change("4-orchestration/deployment.yaml", lambda d: d["spec"]["template"]["spec"]["containers"][0]["startupProbe"]["httpGet"].update(port=value))
                self.assertIn("startupProbe port must be an integer from 1 to 65535", validate(self.root))
