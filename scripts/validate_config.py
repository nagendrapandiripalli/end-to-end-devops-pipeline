"""Offline consistency checks for this repository's example configuration."""
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
import sys
import yaml

_QUANTITY = re.compile(
    r"(?P<number>(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))"
    r"(?:[eE][+-]?[0-9]+|[numkMGTPE]|[KMGTPE]i)?"
)

def positive_quantity(value):
    """Check a positive Kubernetes resource quantity used by this example."""
    if type(value) not in (str, int, float):
        return False
    match = _QUANTITY.fullmatch(str(value))
    if not match:
        return False
    try:
        return Decimal(match.group("number")) > 0
    except InvalidOperation:
        return False

def validate_dashboard(dashboard):
    """Check the panel structure used by the example Grafana dashboard."""
    if not isinstance(dashboard, dict):
        return ["Grafana dashboard must be an object"]
    panels = dashboard.get("panels")
    if not isinstance(panels, list) or not panels:
        return ["Grafana dashboard must contain panels"]
    errors = []
    for index, panel in enumerate(panels):
        label = f"Grafana panel {index + 1}"
        if not isinstance(panel, dict):
            errors.append(f"{label} must be an object")
            continue
        for field in ("title", "type"):
            if not isinstance(panel.get(field), str) or not panel[field].strip():
                errors.append(f"{label} must have a {field}")
        targets = panel.get("targets")
        if not isinstance(targets, list) or not targets:
            errors.append(f"{label} must contain query targets")
            continue
        for target in targets:
            if not isinstance(target, dict) or not isinstance(target.get("expr"), str) or not target["expr"].strip():
                errors.append(f"{label} query target must have an expression")
    return errors

def rolling_update_value(value):
    """Return the numeric part of a Kubernetes rollout count or percentage."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+%", value):
        return int(value[:-1])
    return None

def validate_scrape_jobs(config):
    """Check the example scrape jobs referenced by the availability alerts."""
    jobs = config.get("scrape_configs") if isinstance(config, dict) else None
    if not isinstance(jobs, list) or not jobs:
        return ["Prometheus must define scrape jobs"]
    errors, names = [], set()
    for job in jobs:
        if not isinstance(job, dict):
            errors.append("Prometheus scrape job must be an object")
            continue
        name = job.get("job_name")
        if not isinstance(name, str) or not name.strip():
            errors.append("Prometheus scrape job must have a name")
            continue
        if name in names:
            errors.append(f"Duplicate Prometheus scrape job: {name}")
        names.add(name)
        static = job.get("static_configs", [])
        if not isinstance(static, list):
            errors.append(f"Prometheus job {name} static_configs must be a list")
            continue
        for group in static:
            targets = group.get("targets") if isinstance(group, dict) else None
            if not isinstance(targets, list) or not targets or any(
                not isinstance(target, str) or not target.strip() for target in targets
            ):
                errors.append(f"Prometheus job {name} must have nonempty static targets")
    for required in ("application", "node_exporter"):
        if required not in names:
            errors.append(f"Prometheus example job missing: {required}")
    return errors

def validate_probe_timing(name, probe):
    """Check timing fields for the sample Kubernetes HTTP probes."""
    errors = []
    for field, minimum in (
        ("initialDelaySeconds", 0), ("periodSeconds", 1),
        ("timeoutSeconds", 1), ("failureThreshold", 1), ("successThreshold", 1),
    ):
        if field in probe and (type(probe[field]) is not int or probe[field] < minimum):
            errors.append(f"{name} {field} must be an integer >= {minimum}")
    if name in ("startupProbe", "livenessProbe") and probe.get("successThreshold", 1) != 1:
        errors.append(f"{name} successThreshold must be 1")
    return errors

def validate_scaling_behavior(behavior):
    """Validate the explicit scaling policies used by the sample HPA."""
    errors = []
    if not isinstance(behavior, dict):
        return ["HPA behavior must be an object"]
    for direction in ("scaleUp", "scaleDown"):
        config = behavior.get(direction)
        if not isinstance(config, dict):
            errors.append(f"HPA {direction} behavior must be an object")
            continue
        window = config.get("stabilizationWindowSeconds")
        if type(window) is not int or not 0 <= window <= 3600:
            errors.append(f"HPA {direction} stabilization window must be an integer from 0 to 3600")
        if config.get("selectPolicy", "Max") not in ("Max", "Min", "Disabled"):
            errors.append(f"HPA {direction} selectPolicy is invalid")
        policies = config.get("policies")
        if not isinstance(policies, list) or not policies:
            errors.append(f"HPA {direction} must define scaling policies")
            continue
        for policy in policies:
            if not isinstance(policy, dict) or policy.get("type") not in ("Pods", "Percent"):
                errors.append(f"HPA {direction} policy type must be Pods or Percent")
                continue
            value, period = policy.get("value"), policy.get("periodSeconds")
            if type(value) is not int or value < 1:
                errors.append(f"HPA {direction} policy value must be a positive integer")
            if type(period) is not int or not 1 <= period <= 1800:
                errors.append(f"HPA {direction} policy period must be an integer from 1 to 1800")
    return errors

def validate(root):
    root = Path(root)
    errors = []
    def load(path):
        return yaml.safe_load((root / path).read_text(encoding="utf-8"))
    def check_port(value, field):
        if type(value) is not int or not 1 <= value <= 65535:
            errors.append(f"{field} must be an integer from 1 to 65535")

    try:
        d = load("4-orchestration/deployment.yaml")["spec"]
        s = load("4-orchestration/service.yaml")
        ingress = load("4-orchestration/ingress.yaml")
        pdb = load("4-orchestration/pdb.yaml")["spec"]
        hpa = load("4-orchestration/hpa.yaml")["spec"]
        labels = d["template"]["metadata"]["labels"]
        for name, selector in [("Deployment", d["selector"]["matchLabels"]), ("Service", s["spec"]["selector"]), ("PDB", pdb["selector"]["matchLabels"])]:
            if not selector or any(labels.get(k) != v for k, v in selector.items()):
                errors.append(f"{name} selector does not match pod labels")
        for field, minimum in [("minReadySeconds", 0), ("progressDeadlineSeconds", 1), ("revisionHistoryLimit", 0)]:
            value = d.get(field)
            if type(value) is not int or value < minimum:
                errors.append(f"Deployment {field} must be an integer >= {minimum}")
        if (type(d.get("minReadySeconds")) is int and
                type(d.get("progressDeadlineSeconds")) is int and
                d["progressDeadlineSeconds"] <= d["minReadySeconds"]):
            errors.append("Deployment progressDeadlineSeconds must exceed minReadySeconds")
        strategy = d.get("strategy", {})
        if strategy.get("type") != "RollingUpdate":
            errors.append("Deployment must use the example RollingUpdate strategy")
        else:
            update = strategy.get("rollingUpdate", {})
            surge = rolling_update_value(update.get("maxSurge"))
            unavailable = rolling_update_value(update.get("maxUnavailable"))
            if surge is None or unavailable is None:
                errors.append("RollingUpdate limits must be nonnegative counts or percentages")
            elif isinstance(update.get("maxUnavailable"), str) and unavailable > 100:
                errors.append("RollingUpdate maxUnavailable percentage must not exceed 100")
            elif surge == 0 and unavailable == 0:
                errors.append("RollingUpdate maxSurge and maxUnavailable cannot both be zero")
        pod_spec = d["template"]["spec"]
        if pod_spec.get("automountServiceAccountToken") is not False:
            errors.append("Deployment must disable automatic service account token mounting")
        pod_security = pod_spec.get("securityContext", {})
        if pod_security.get("runAsNonRoot") is not True:
            errors.append("Pod must run as a non-root user")
        for field in ["runAsUser", "runAsGroup"]:
            value = pod_security.get(field)
            if type(value) is not int or value <= 0:
                errors.append(f"Pod {field} must be a positive non-root integer")
        seccomp = pod_spec.get("securityContext", {}).get("seccompProfile", {}).get("type")
        if seccomp != "RuntimeDefault":
            errors.append("Pod seccomp profile must use RuntimeDefault")
        spread_constraints = pod_spec.get("topologySpreadConstraints", [])
        if not spread_constraints:
            errors.append("Deployment must define pod topology spread constraints")
        topology_keys = set()
        for constraint in spread_constraints:
            if type(constraint.get("maxSkew")) is not int or constraint["maxSkew"] < 1:
                errors.append("Topology spread maxSkew must be a positive integer")
            if not isinstance(constraint.get("topologyKey"), str) or not constraint["topologyKey"].strip():
                errors.append("Topology spread topologyKey must be non-empty")
            else:
                topology_keys.add(constraint["topologyKey"])
            if constraint.get("whenUnsatisfiable") not in {"DoNotSchedule", "ScheduleAnyway"}:
                errors.append("Topology spread whenUnsatisfiable is invalid")
            selector = constraint.get("labelSelector", {}).get("matchLabels", {})
            if not selector or any(labels.get(k) != v for k, v in selector.items()):
                errors.append("Topology spread selector does not match pod labels")
        for topology_key in ["kubernetes.io/hostname", "topology.kubernetes.io/zone"]:
            if topology_key not in topology_keys:
                errors.append(f"Deployment must spread pods across {topology_key}")
        for container in pod_spec["containers"]:
            security = container.get("securityContext", {})
            if security.get("allowPrivilegeEscalation") is not False:
                errors.append("Container must disable privilege escalation")
            if "ALL" not in security.get("capabilities", {}).get("drop", []):
                errors.append("Container must drop all Linux capabilities")
            image = container.get("image")
            image_name = image.rsplit("/", 1)[-1] if isinstance(image, str) else ""
            image_tag = image_name.rsplit(":", 1)[-1] if ":" in image_name else ""
            if not image_tag or image_tag == "latest":
                errors.append("Container image must use an explicit non-latest tag")
            for port in container.get("ports", []):
                check_port(port["containerPort"], "containerPort")
            container_ports = [p["containerPort"] for p in container.get("ports", [])]
            for name in ["startupProbe", "readinessProbe", "livenessProbe"]:
                probe = container.get(name)
                if not probe or "httpGet" not in probe:
                    errors.append(f"{name} must define an HTTP health check")
                    continue
                errors.extend(validate_probe_timing(name, probe))
                port = probe["httpGet"]["port"]
                check_port(port, f"{name} port")
                if port not in container_ports:
                    errors.append(f"{name} port must match its container port")
        ports = {p["containerPort"] for c in d["template"]["spec"]["containers"] for p in c.get("ports", [])}
        for port in s["spec"]["ports"]:
            check_port(port["port"], "Service port")
            check_port(port["targetPort"], "Service targetPort")
            if port["targetPort"] not in ports:
                errors.append("Service targetPort is not an exposed container port")
        ingress_rules = ingress["spec"]["rules"]
        ingress_hosts = {rule.get("host") for rule in ingress_rules if rule.get("host")}
        tls_entries = ingress["spec"].get("tls", [])
        if not tls_entries:
            errors.append("Ingress must configure TLS for its application host")
        tls_hosts = set()
        for tls in tls_entries:
            secret_name = tls.get("secretName")
            if not isinstance(secret_name, str) or not secret_name.strip():
                errors.append("Ingress TLS secretName must be non-empty")
            tls_hosts.update(host for host in tls.get("hosts", []) if isinstance(host, str))
        if ingress_hosts and not ingress_hosts.issubset(tls_hosts):
            errors.append("Ingress TLS hosts must include every rule host")
        for rule in ingress_rules:
            for path in rule["http"]["paths"]:
                backend = path["backend"]["service"]
                check_port(backend["port"]["number"], "Ingress backend port")
                if backend["name"] != s["metadata"]["name"] or backend["port"]["number"] not in {p["port"] for p in s["spec"]["ports"]}:
                    errors.append("Ingress backend does not match Service")
        if type(d["replicas"]) is not int or type(pdb["minAvailable"]) is not int or not 0 < pdb["minAvailable"] < d["replicas"]:
            errors.append("PDB must leave room for a voluntary disruption")
        scale_target = hpa["scaleTargetRef"]
        errors.extend(validate_scaling_behavior(hpa.get("behavior")))
        if scale_target.get("apiVersion") != "apps/v1" or scale_target.get("kind") != "Deployment" or scale_target.get("name") != "myapp-deployment":
            errors.append("HPA must target the sample Deployment")
        minimum, maximum = hpa.get("minReplicas"), hpa.get("maxReplicas")
        if type(minimum) is not int or minimum < 1 or type(maximum) is not int or maximum < minimum:
            errors.append("HPA replica bounds must be positive integers with maxReplicas >= minReplicas")
        elif type(pdb.get("minAvailable")) is int and minimum <= pdb["minAvailable"]:
            errors.append("HPA minReplicas must exceed PDB minAvailable")
        containers = pod_spec["containers"]
        for resource in ["cpu", "memory"]:
            targets = [metric.get("resource", {}).get("target", {}) for metric in hpa.get("metrics", []) if metric.get("type") == "Resource" and metric.get("resource", {}).get("name") == resource]
            missing_requests = [
                container.get("name", "<unnamed>")
                for container in containers
                if resource not in container.get("resources", {}).get("requests", {})
            ]
            if not targets or missing_requests:
                errors.append(f"{resource.upper()} HPA requires a utilization target and requests on every container")
            elif any(target.get("type") != "Utilization" or type(target.get("averageUtilization")) is not int or not 1 <= target["averageUtilization"] <= 100 for target in targets):
                errors.append(f"HPA {resource} averageUtilization must be an integer from 1 to 100")
            for container in containers:
                requests = container.get("resources", {}).get("requests", {})
                if resource in requests and not positive_quantity(requests[resource]):
                    errors.append(f"Container {container.get('name', '<unnamed>')} {resource} request must be a positive quantity")
        config_path = root / "5-monitoring/prometheus/prometheus.yml"
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        errors.extend(validate_scrape_jobs(config))
        for pattern in config.get("rule_files", []):
            matches = list(config_path.parent.glob(pattern))
            if not matches:
                errors.append(f"Prometheus rule file missing: {pattern}")
            for match in matches:
                rules = yaml.safe_load(match.read_text(encoding="utf-8"))
                if not isinstance(rules.get("groups"), list):
                    errors.append(f"Rule file has no groups: {match.name}")
        dashboard = json.loads((root / "5-monitoring/grafana/dashboard.json").read_text(encoding="utf-8"))
        errors.extend(validate_dashboard(dashboard))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        errors.append(f"Invalid configuration: {exc}")
    return errors

if __name__ == "__main__":
    errors = validate(Path(__file__).resolve().parents[1])
    for error in errors:
        print(error, file=sys.stderr)
    print("Configuration checks failed" if errors else "Configuration consistency checks passed")
    sys.exit(bool(errors))
