# When a release goes wrong

These five simulated interviews follow a release from Terraform to a customer request. In each one, the first clue sounds convincing. The next check tells you whether it explains the failure.

## OPS-054

[Full study guide](../study/ops-054/README.md) · [Runnable example](../study/ops-054/demo.py)

### Someone cancelled an apply. Can we clear the lock?

At 10:02 the staging workflow printed “security group created.” At 10:03 someone cancelled it. At 10:05 the next run reports a state lock. AWS shows the new group, but the latest saved Terraform state has no entry for it.

State connects a Terraform address to a real AWS object. A lock gives one writer the chance to update that record safely. Clearing a lock does nothing to stop the process holding it.

**First check.** Match the lock's backend, state path, workspace, owner and timestamp to the cancelled job. Check the runner process and other pipelines that share this state. If you cannot establish that the writer exited, pause and contact the owner.

**Would you force-unlock after five minutes?** “Time alone tells me very little. Once the owning team proves its writer stopped and automatic release failed, the owner can review [force-unlock](https://developer.hashicorp.com/terraform/language/state/locking) using that exact lock ID. I would keep other writers paused during recovery.”

**What if the next plan wants to create the group again?** “I'd match the AWS ID to the run log and check every potential state owner. If it's genuinely untracked, I'd review an [import](https://developer.hashicorp.com/terraform/language/import) into the intended address. Then I'd verify the same ID and a fresh plan with no duplicate or unintended replacement.”

Group workflows in the same repository by [shared state identity](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency). Queue competing applies and keep backend locking for writers elsewhere.

## OPS-078

[Full study guide](../study/ops-078/README.md) · [Runnable example](../study/ops-078/demo.py)

### The Jenkins migration passed every test. Why block the release?

For the same commit, Jenkins and GitHub Actions each report 126 passing tests. SonarQube rejects the change in both. Jenkins stops. Actions asks for production approval.

**First check.** Read the Jenkins shared library alongside the new job dependencies. Jenkins waited for the analysis verdict. The new workflow treated uploading the analysis as success. SonarQube can receive code successfully and still reject its quality.

**How would you prove the migration is safe?** “I would run both systems on the same revision, with only one allowed to deploy. Compare runtime versions, triggers, reports and artifacts. Make promotion depend on the [SonarQube quality gate](https://github.com/SonarSource/sonarqube-quality-gate-action). A rejected revision must stop before approval. For a passing revision, verify the approved environment runs the exact tested ECR image digest. Keep Jenkins available for rollback and disable the new deploy trigger before switching back.”

**Tests pass, but AWS denies the deploy role. Why?** “Tests may need no AWS access. I'd check the deploy job's `id-token: write` permission and the [AWS role's OIDC trust](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws). GitHub identifies the job. AWS checks the audience, normally `sts.amazonaws.com`, and the subject before issuing temporary credentials. A job using a protected environment usually identifies its repository and environment in the subject. A trust rule expecting a branch can reject it.”

Keep untrusted pull requests on [isolated hosted runners](https://docs.github.com/en/actions/reference/security/secure-use) without deploy permissions. Reserve disposable private runners for trusted jobs needing internal access. Verify an unapproved job cannot assume the role.

## OPS-038

[Full study guide](../study/ops-038/README.md) · [Runnable example](../study/ops-038/demo.py)

### Fargate stopped the task before the first application log

Revision 41 still serves customers. Revision 42 stops with `CannotPullContainerError`. The candidate changed both the image and subnet. Someone suggests giving the application role administrator access.

**First check.** Open the stopped task in ECS and read the full reason. Here it says the requested image manifest could not be found. The task definition points to `inventory:release-42`, but the ECR repository in the same Region contains only `inventory:build-42` for this build. A tag is a label. A digest identifies the image content.

**Which role should you check if the error says access denied?** “The [task execution role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html) lets the Fargate agent pull the image before my application starts. The task role gives the running application access to services such as S3. I'd check execution-role permissions and the ECR repository policy. Changing the application role cannot fix this pull.”

**What if the error says timeout?** “I'd follow the new subnet's path to the registry. For private Fargate Linux 1.4 or later without internet egress, check DNS, HTTPS access to both [ECR interface endpoints](https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html) and the S3 gateway endpoint route for image layers.”

For this case, compare the build's recorded digest with ECR before correcting the reference. Register a revision pinned to the approved digest. Keep 41 serving until the replacement runs that digest, passes health checks and returns the expected inventory response.

## OPS-060

[Full study guide](../study/ops-060/README.md) · [Runnable example](../study/ops-060/demo.py)

### Argo CD says Synced. Customers see 503.

After a staging rollout, Argo CD shows `Synced` and `Degraded`. The Deployment exceeded its progress deadline. Both Pods are running, neither is Ready, and each has zero restarts. Pod events show repeated HTTP 404 responses to the readiness check.

**How can both statuses be true?** “Argo CD's [sync status](https://argo-cd.readthedocs.io/en/stable/core_concepts/) tells me whether the cluster matches Git. Health tells me whether the workload is succeeding. Git can contain a perfectly valid instruction to probe the wrong URL.”

**First check.** Compare the rendered Helm manifests at the last healthy revision and the failing revision using the staging values. The image is unchanged. The probe moved from `/ready` to `/health`. A direct check on Pod port 8080 returns 200 for `/ready` and 404 for `/health`.

Trace a customer request. The Service maps port 80 to target port 8080. Its selectors match, but the [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) show no ready backends. The failed [readiness check](https://kubernetes.io/docs/concepts/workloads/pods/probes/) keeps these running Pods out of normal traffic.

**Would you restart the Pods?** “They would come back with the same probe. I'd correct the path in Git, review the rendered change, then verify the reconciled revision, Ready Pods, ready endpoints and a customer request through the normal URL.”

If restart counts were rising, previous container logs and termination reasons would help distinguish an application crash from a liveness failure.

## OPS-090

[Full study guide](../study/ops-090/README.md) · [Runnable example](../study/ops-090/demo.py)

### Four replicas requested, only two Ready, CPU looks low

An EKS dashboard shows 25% CPU. The Horizontal Pod Autoscaler (HPA) has requested four replicas. Two Pods are Ready, two are Pending. The event on one Pending Pod reads `FailedScheduling` with `Insufficient cpu`. Its node name is empty.

**Do the arithmetic before changing the cluster.** In this simulated example, each of the two eligible nodes has 2,000 millicores allocatable. Existing Pods have requested 1,600 on each. Each new Pod needs 600. That leaves 400 on each node. A single Pod cannot combine spare capacity from two machines.

The [HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) changes the number of replicas the workload should have. The [scheduler](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) tries to place each Pod using resource requests and placement rules. A [node autoscaler](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/) can add a suitable machine if its configuration and limits permit. A low CPU reading says little about capacity already promised.

**Interviewer — Would you lower the CPU request?**

“I'd check the last deployment and compare the new request with measured demand. If a typo raised it, I'd correct that in Git. If 600 is justified, I'd check whether the node pool can add an eligible node and whether its maximum or a quota blocked it. I'd verify four Ready replicas, Service endpoints and a successful user request under comparable traffic.”

**What if the Pod already had a node?** Placement succeeded. Read the next event. An image pull error or a network sandbox failure sends you to a different part of startup. Adding nodes may repeat the same failure.

The separate EKS project owns the live scaling practice. No second cluster is needed here.
