# Jenkins operations

The sample pipeline requires a Maven application with a Dockerfile, a Jenkins
username/password credential with ID `docker-registry-credentials`, and an
authorized Kubernetes context. Set the registry host and replace the example
repository before running it. The credential is passed to `docker login` on
stdin and the pipeline logs out when the build/push shell exits. For Amazon ECR,
replace the generic registry login with the AWS ECR authentication flow.
The pushed image tag combines the Jenkins build number with the checked-out
12-character Git revision so a deployed image can be traced to its source.

Deployment waits up to 300 seconds for the Kubernetes rollout. An image update
alone does not prove a deployment is healthy. On a failed or timed-out rollout,
the pipeline requests a rollback and waits up to 300 seconds for the previous
revision to become healthy. The Jenkins stage still fails after rollback so the
failure remains visible. If rollback does not complete, inspect pod events and
logs and restore a known-good image manually.

Before deployment, a Jenkins user must approve the exact image tag within ten
minutes. A timeout or rejection stops the pipeline before `kubectl` changes the
deployment. Configure Jenkins submitter restrictions on the job to limit who
can approve production releases.

Validate in a test environment with a healthy image and then a deliberately
invalid image. The healthy rollout should succeed; the invalid image should
trigger rollback and fail the stage after the previous revision is restored.
This requires Jenkins and a test cluster.

## Execution controls

Builds for this Jenkins job run sequentially to avoid overlapping deployments
to the same target. Other jobs are not covered by this lock. A 30-minute
pipeline timeout bounds stalled work after the top-level agent is allocated.
Adjust it to measured build times. To verify, trigger two builds and confirm
the second queues; use a disposable test job to exercise the timeout.
