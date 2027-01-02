# OPS-090 · EKS scaling · Why are two replicas Pending when CPU is only 25%?

[Course index](../../README.md) · [OPS-090 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/92) · [Quick revision](../../interview/delivery.md#ops-090) · [Worked example](#5-try-one-capacity-change-offline) · [Interview practice](#7-interview-practice)

**Interview study.** All metrics, events and resource names are simulated. The Python exercise works offline. Live scaling practice belongs to the separate EKS course. You can solve this case without creating another cluster.

At lunch a promotion sends more traffic to inventory. Some requests time out. The dashboard shows 25% CPU across the worker nodes. An engineer says, “The cluster has loads of space. Why isn't autoscaling working?”

Start with impact. Compare the same route before and during the promotion, and line up the deployment and scaling timestamps. In our example the Pod template has been unchanged since yesterday.

| Window | Requests per second | p95 latency | Timeout rate |
| --- | ---: | ---: | ---: |
| Before promotion | 40 | 180 ms | 0.1% |
| During promotion | 90 | 1,800 ms | 4% |

Here p95 is the time within which 95% of measured requests finish. The slowdown coincides with increased demand. Let's check whether more copies of the application actually came online.

```text
Deployment        4 desired, 2 available
inventory-a       Running   Ready   node-a
inventory-b       Running   Ready   node-b
inventory-c       Pending           <none>
inventory-d       Pending           <none>
Event             FailedScheduling ... Insufficient cpu
```

Start with the empty node column. What does that tell us about the chance that restarting the inventory process would help? Those two new processes haven't even been assigned a machine.

## 1. Separate the decisions behind one scale out

Amazon EKS runs the Kubernetes control plane for us. In this case the workers are EC2 instances in an EKS managed node group. A **node** is one of those workers. A **Pod** is a unit Kubernetes places on one node. A **replica** here means one copy of the inventory Pod, with one application container inside.

Imagine one order getting slower as traffic grows. Several components have to agree before one more copy can answer it.

```text
Metrics show busy application Pods
   ↓
HPA updates the Deployment's desired replica count
   ↓
Deployment and ReplicaSet controllers create additional Pods
   ↓
Scheduler searches for one suitable node per Pod
   ↓
Node starts the container → readiness passes → Service can send traffic
```

The **Horizontal Pod Autoscaler**, or HPA, works on the first part. It changes how many copies the workload should have. The **scheduler** works on placement. If no existing node fits, the Pod waits. In this cluster a separate component called **Cluster Autoscaler** can ask an eligible node group for more EC2 capacity. That depends on its configuration, limits and whether a new node would actually help. The scheduler can try again as capacity becomes available.

We asked for four replicas and can see four Pods. The scale request reached the workload. Two Pods have no assigned node and scheduling warnings. The next useful question is **why can't the scheduler place even one of them?**

## 2. Explain how 25% and 80% can both be true

A CPU unit of `1000m` means one CPU core's worth of time. The `m` stands for millicores. A request of `600m` means 0.6 CPU. A **request** tells Kubernetes how much CPU to account for when deciding where a Pod fits. A CPU **limit**, if configured, can throttle the container's CPU consumption. CPU usage measures what it actually consumed during an observation window. These numbers can all differ.

Here is the relevant fragment from a fictional Deployment. The settings sit under the application's entry in `spec.template.spec.containers`.

```yaml
resources:
  requests:
    cpu: 600m
  limits:
    cpu: 1000m
```

Our two running inventory Pods each averaged `480m` over the example window. Other workloads consumed about `20m` on each node during that quiet interval. Each node therefore used about `500m` out of the `2000m` shown as the denominator on this particular dashboard. That is 25%.

The HPA in this example looks specifically at inventory CPU relative to inventory **requests**. Each inventory Pod is using `480 ÷ 600 = 80%` of its request. The other workloads' usage is irrelevant to that utilization calculation. Ask which resource, time range, aggregation and denominator a chart uses before comparing two percentages.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inventory
  namespace: staging
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inventory
  minReplicas: 2
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 45
```

`scaleTargetRef` identifies the workload to resize. The minimum and maximum bound the replica count. `Utilization` and `averageUtilization` set the target at 45% of requested CPU. A common interview mistake is to plug the node's 25% into the HPA calculation.

Take the first scale decision while both existing Pods have valid measurements, before the new ones exist. The [HPA algorithm](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) starts with a ratio and rounds up.

```text
current replicas × current utilization / target utilization
2 × 80 / 45 = 3.56 → round up to 4 → within the bounds
```

This simplified result assumes no tolerance, stabilization or scaling policy changes the recommendation. Later decisions can be different because the new Pods lack metrics or are still starting. Check the HPA's conditions and events before reconstructing a past action from today's graph.

## 3. Do the scheduler's arithmetic one node at a time

**Allocatable** is the capacity Kubernetes makes available for Pods after node reservations. Read it from the Node object. The advertised EC2 vCPU count alone can overstate usable capacity. The scheduler compares allocatable resources with [requests already committed](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/), including other workloads.

| Eligible node | Allocatable | Already requested | Left for placement | Can a 600m Pod fit? |
| --- | ---: | ---: | ---: | --- |
| node-a | 2000m | 1600m | 400m | No |
| node-b | 2000m | 1600m | 400m | No |

Each `1600m` already includes one running inventory Pod at `600m` plus `1000m` requested by other Pods. Those other Pods can be almost idle and still have requests. Kubernetes must allow for them becoming busy again.

Add both remaining amounts and you get `800m`. That sounds like enough for one `600m` Pod. Try assigning that Pod to an actual node. Each one is short by `200m`. A Pod cannot use `400m` from node-a and `200m` from node-b. This is a concrete example of **fragmentation**. There are two pending copies and neither fits.

In production also check memory, pod count limits, taints, affinity rules and storage location. This particular case assumes both nodes meet the other requirements. A machine with spare CPU can be ineligible for a completely different reason.

## 4. Collect the evidence before touching capacity

Use these read-only examples only with an authorized environment. The context, cluster, node and Pod names are fictional. Check the current context first and supply the correct one explicitly. In the **EKS console → Cluster → Resources → Workloads**, compare the Deployment with the pending Pods. Under **Compute**, find the actual node group and capacity settings.

```bash
kubectl config current-context
ctx=inventory-staging
ns=staging
kubectl --context "$ctx" -n "$ns" describe hpa inventory
kubectl --context "$ctx" -n "$ns" get deployment inventory
kubectl --context "$ctx" -n "$ns" get pods -l app=inventory -o wide
kubectl --context "$ctx" -n "$ns" describe pod inventory-c
```

Read the HPA target, bounds, scaling events and conditions. Check the Deployment's desired and available counts. In the Pod details look for `PodScheduled=False`, the effective requests and recent `FailedScheduling` messages. Read events for both pending Pods. Several constraints can appear in a single message.

If a node is already assigned, follow the next [Pod lifecycle event](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/). `ImagePullBackOff` points toward the image, identity or registry path. `FailedCreatePodSandBox` may require investigation of the network plugin and available Pod IPs. An assigned, running Pod that fails readiness belongs to the [readiness investigation](../ops-060/README.md). `Pending` by itself cannot distinguish these cases.

```bash
kubectl --context "$ctx" describe node node-a
kubectl --context "$ctx" describe node node-b
kubectl --context "$ctx" top nodes
kubectl --context "$ctx" -n "$ns" top pods -l app=inventory
```

Compare **Allocatable** with the CPU **Requests** in each node's **Allocated resources** table. The `top` commands report recent consumption and require a working metrics API. If those commands fail, investigate metrics separately. You can still inspect the scheduling event and CPU requests.

Now check what Cluster Autoscaler could do. For this example it runs as a Deployment named `cluster-autoscaler` in `kube-system`. Use the real controller name for your environment.

```bash
kubectl --context "$ctx" -n kube-system logs deployment/cluster-autoscaler --since=15m
aws eks describe-nodegroup --profile sandbox --region ap-south-1 \
  --cluster-name inventory-staging --nodegroup-name apps \
  --query 'nodegroup.{Limits:scalingConfig,Issues:health.issues,State:status}'
```

Here the log reports that the eligible group is at its maximum. The group shows `desiredSize=2` and `maxSize=2`. That is the second piece of evidence. The HPA can request four **Pods**, while the group's limit permits only two **nodes**. Those limits count different things.

## 5. Try one capacity change offline

From the repository root, run [the Python model](demo.py) and its [tests](test_demo.py). They use only the standard library.

```bash
cd study/ops-090
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

```text
HPA recommendation: 4 replicas
before: placed=[] pending=2 spare_m={'a': 400, 'b': 400}
after: placed=['c', 'c'] pending=0 spare_m={'a': 400, 'b': 400, 'c': 600}
```

`desired` rounds and bounds the recommendation. `place` subtracts existing requests on each node. For every new copy it looks for a single node with sufficient room and subtracts the request immediately. Otherwise two Pods could accidentally be assigned the same remaining CPU.

The third node has `2000m` allocatable. DaemonSets, which run agents on matching nodes, request `200m` there. That leaves `1800m`. Two new copies take `1200m` and leave `600m`. The model checks CPU fit only. It assumes eligible nodes and skips Kubernetes scoring, spread rules, provisioning and readiness.

**Self-check.** Suppose the third node arrives with `1000m` already requested. How many inventory Pods will still be waiting? One. After placing the first copy, the remaining `400m` on that node creates exactly the original problem again.

## 6. Decide what to change and how to back out

First compare the deployed request with Git and measured demand during comparable peaks. An accidental change from `600m` to `6000m` calls for a configuration correction. In our case `600m` is intentional. Reducing it to `400m` just to fit would put two copies that each used `480m` on nodes with less CPU protected for them. It also changes the HPA's utilization denominator.

Here we would review cost and approve raising the eligible group's maximum from two to three through infrastructure code. That permits a scale out. It cannot guarantee an instance will launch. Check the [Cluster Autoscaler decision](https://docs.aws.amazon.com/eks/latest/best-practices/cas.html), scaling activity, instance capacity, AWS quotas and subnet IP space. If the cluster uses Karpenter or [EKS Auto Mode](https://docs.aws.amazon.com/eks/latest/userguide/automode.html), inspect that provisioner's NodePools, limits and events instead.

Follow the new node to Ready, confirm all four Pods are assigned and ready, and check Service endpoints. Test the real operation again. At 90 requests per second, suppose p95 falls to 210 ms and timeouts to 0.1%. That is stronger evidence of recovery than good results after traffic drops to 40. Four Ready Pods with equally slow inventory calls still leave a customer problem.

For rollback, revert an incorrect workload change through Git. If the extra capacity was temporary, wait for reduced demand and safe rescheduling. Check disruption budgets and storage constraints. Let the [node autoscaler](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/) remove unneeded capacity safely before restoring the old ceiling. Forcing a smaller group while the extra replicas still need that node can recreate the incident.

## 7. Interview practice

**1. Did the HPA fail here?**

“It requested four copies and the Deployment created them. The two waiting Pods had no node assignment. I'd use their scheduling events and per-node requests to explain why they couldn't start, then check the node autoscaler's decision.”

**2. Would increasing the HPA maximum to eight help?**

“It would permit more desired Pods. The current two additional Pods already have nowhere to go. I'd solve placement first and then check whether four replicas handle peak traffic within our latency target.”

**3. What if the HPA reports unknown CPU instead?**

“I'd check its conditions, whether the resource metrics API is available and whether the selected containers have CPU requests. Without the relevant requests, a utilization target lacks its denominator. I'd fix the metrics or workload configuration before tuning thresholds.”

**4. The node group is below its maximum, but no node appears. What next?**

“I'd read the autoscaler events. If it skipped scaling, I'd check group discovery, Pod constraints and whether a fresh node would fit. If it tried and failed, I'd inspect AWS scaling activity for permissions, capacity, limits or subnet problems. A launched instance that never joins needs a separate startup investigation.”

**5. All four Pods are Ready and the API is still slow. Do you add more?**

“I'd compare request traces before and after scaling. A saturated database connection pool or a slow dependency can keep latency high while application CPU stays low. More replicas might increase pressure on that dependency. I'd identify the bottleneck before changing capacity again.”
