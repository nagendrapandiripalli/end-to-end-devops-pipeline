# Application health checks

The application must serve HTTP `/healthz` on port 8080. Replace the placeholder
image in `deployment.yaml` before deploying to your own test cluster. Use an
explicit release tag instead of `latest`; Jenkins replaces this sample tag with
the build number and source revision.

The Ingress serves `myapp.example.com` using the pre-created `myapp-tls` Secret.
Create that Secret through cert-manager or a trusted certificate process in the
same namespace before applying the Ingress. Keep private keys out of this repo.

The Deployment waits for each pod to stay ready for 10 seconds before counting
it as available, fails a stalled rollout after 300 seconds, and retains five
old ReplicaSets for rollback inspection. Tune these values to the application's
startup and rollout behavior.

Pods use hostname and zone topology spread constraints with `ScheduleAnyway`.
Kubernetes tries to distribute replicas across nodes and availability zones
while allowing a rollout to proceed when the cluster has too few eligible
domains to meet the ideal spread. The zone constraint depends on nodes carrying
the standard `topology.kubernetes.io/zone` label.

The pod uses the `RuntimeDefault` seccomp profile. The container cannot elevate
privileges and drops all Linux capabilities; use an image that does not require
additional capabilities before deploying this baseline.
The pod also runs as UID/GID 10001. Ensure the image can read its application
files and write only to explicitly mounted writable paths as that user.
Automatic service-account token mounting is disabled because this sample
application does not call the Kubernetes API. Enable a dedicated service account
only if the workload needs API access, and grant it only the required RBAC.

`hpa.yaml` scales the Deployment from three to ten replicas at 70% average CPU
or 80% average memory utilization. It requires the Kubernetes metrics server
and a matching request for every application container. Scale-down waits five
minutes to reduce churn;
tune the bounds and targets to observed load and cluster capacity. Scale-up
allows at most a doubling or four additional pods per minute. The minimum stays
above the PDB's two-pod availability floor so voluntary disruptions retain room
to proceed.

The startup probe allows approximately 150 seconds (30 attempts, five seconds
apart) for initialization. Kubernetes delays readiness and liveness probes until
startup succeeds, avoiding premature liveness restarts during initialization.
An application that never becomes healthy is restarted after the startup budget
is exhausted. Adjust this budget using measured startup times.

Readiness controls whether a pod receives Service traffic. Liveness detects an
unhealthy running process. The shared endpoint should check local application
health; a temporary external database outage should not trigger restart loops.
Applications with separate readiness and liveness endpoints should configure
those endpoints accordingly.

## Verify in a test cluster

After configuring your own image and Kubernetes context:

```sh
kubectl apply --dry-run=server -f 4-orchestration/deployment.yaml
kubectl apply -f 4-orchestration/deployment.yaml
kubectl rollout status deployment/myapp-deployment --timeout=300s
kubectl get pods -l app=myapp
kubectl describe pods -l app=myapp
```

Test a deliberately slow-starting application: it should remain unready during
initialization without liveness-triggered restarts, then become ready after
`/healthz` succeeds. Also test an application that never returns success: it
should restart after the startup budget. These require a running test cluster;
manifest parsing alone does not verify runtime behavior.

CI also checks the manifests against Kubernetes API schemas with kubeconform.
Run the same pinned schema validator locally from the repository root:

```sh
docker run --rm \
  -v "$PWD/4-orchestration:/manifests:ro" \
  ghcr.io/yannh/kubeconform@sha256:faffaf43f95aa6425306e1ab8d6fcad72acb9049158f38e574c085ea1ec0f64e \
  -strict -summary /manifests/*.yaml
```

The validator image is pinned to the published digest for kubeconform v0.8.0
so repeated runs use the same image contents.

Schema validation catches unsupported fields and types but cannot check cluster
admission policies, installed ingress controllers, or runtime dependencies.

## Voluntary disruption protection

Apply `pdb.yaml` in the same namespace as the Deployment to require two ready
replicas during voluntary evictions such as a node drain. The example has
three replicas. Revisit the budget before scaling below three: with only two
healthy replicas, voluntary eviction is blocked. A PDB does not prevent node
failures or govern Deployment rolling updates.

```sh
kubectl apply --dry-run=server -f 4-orchestration/pdb.yaml
kubectl apply -f 4-orchestration/pdb.yaml
kubectl get pdb myapp-pdb
```

With three healthy matching pods, expect one allowed disruption. Validate
evictions only in a disposable cluster; never drain shared production nodes
for this demonstration.
