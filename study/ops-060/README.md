# OPS-060 · Argo CD and Helm · Why do users see 503 when the release is Synced?

[Course index](../../README.md) · [OPS-060 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/61) · [Quick revision](../../interview/delivery.md#ops-060) · [Helm](#3-find-the-one-changed-instruction) · [Worked example](#5-predict-the-endpoint-count-in-python) · [Interview practice](#7-interview-practice)

**Interview study.** This staging incident and all application responses are simulated. You can render the chart and run the small Python experiment offline. The image is fictional. Keep live cluster practice in the separate EKS course.

A tester opens the inventory page after the latest deployment. The proxy sends back HTTP 503. You open Argo CD and see two messages on the same application.

```text
Sync status       Synced
Health            Degraded
Deployment        ProgressDeadlineExceeded
Pods              2 Running, 0 Ready, 0 restarts
```

Someone asks you to click Sync again. Before you do, try explaining **what you expect the second sync to change**. That single question separates a delivery problem from a bad instruction that was delivered successfully.

## 1. Learn what each status actually measures

Start with a plain instruction. “Run two copies of the inventory API. Each one listens on 8080. Before sending customers there, check that its URL responds successfully.”

A Kubernetes **Deployment** describes the desired copies and their Pod template. It manages ReplicaSets, which maintain Pods for a particular template. Each Pod here runs one API container. If we change the probe in the Pod template, the Deployment rolls out new Pods even if we keep the same image.

A **Helm chart** is a collection of templates and default settings. A team can reuse the template across environments by supplying different values. In our example the team stores the readiness URL in a setting named `readinessPath`. Helm substitutes the effective setting into the YAML.

**Argo CD** watches the desired configuration in Git. For a Helm source, it [renders the chart](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/) and compares the resulting Kubernetes objects with live objects. A sync brings the two into agreement. The [sync status](https://argo-cd.readthedocs.io/en/stable/core_concepts/) answers “does the live configuration match the desired one under our comparison rules?” A [health assessment](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/) asks “are the resources progressing and becoming available?”

A wrong URL is a valid string. It can pass template rendering, get accepted by Kubernetes and appear in both Git and the live Deployment. That earns a perfectly reasonable `Synced`. After the Deployment spends too long without progress, Kubernetes reports `ProgressDeadlineExceeded`. Argo CD can then show `Degraded`. The deadline reports stalled progress. Kubernetes does not [automatically roll the Deployment back](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) because that deadline expired.

## 2. Trace two HTTP requests

Here is the part people often find confusing. Two different callers are making requests.

```text
Customer → staging proxy → inventory Service port 80 → eligible Pod port 8080 → /inventory

Node's kubelet → Pod IP port 8080 → /health
```

The **Service** gives callers a stable destination even as Pods come and go. Its selector finds Pods whose labels match `app: inventory`. `port: 80` is the port callers use on the Service. `targetPort: 8080` tells it which port to reach on a Pod.

The **kubelet** is the agent on each node. It checks the Pod directly using the configured probe, normally against the Pod IP. A readiness check does not go through the Service mapping. If somebody sets the probe port to 80 because “the Service is on 80,” the probe may be asking a port where nothing listens.

Three [probe types](https://kubernetes.io/docs/concepts/workloads/pods/probes/) answer different questions.

| Check | Question | Consequence of repeated failures |
| --- | --- | --- |
| Startup | Has this slow process finished starting? | The kubelet restarts the container under the usual Deployment restart policy. Liveness and readiness wait for startup to succeed. |
| Liveness | Is the process stuck badly enough that restarting could help? | The kubelet restarts the failing container under that policy. |
| Readiness | Can this Pod accept customer traffic now? | The Pod stays unready and is excluded from normal Service traffic. The checks continue. |

`Running` tells us the Pod reached the running phase. The process can happily keep returning a 404 to the wrong path. This explains zero restarts alongside zero ready Pods.

Kubernetes publishes Service backends in [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/). With this ordinary selector-based Service, two matching Pods can still appear as endpoints with `ready: false`. Our simulated proxy returns 503 when no ready backend remains. Other proxies can handle that differently. Seeing a 503 alone would never tell us who produced it.

## 3. Find the one changed instruction

In the Argo CD application view, open the resource tree and select the Deployment. Read its conditions and compare desired and live manifests. Check the deployed Git revision in the application history. Identify the last healthy revision. Record the chart revision, values files in order, inline values and parameter overrides for staging.

Why all that effort? Imagine you open the chart and see `readinessPath: /ready`. You might immediately rule it out. A staging values file can override it, and an explicit Argo CD Helm parameter can override that file. The rendered manifest shows the result. Today's Git branch may also have advanced since the failed deployment.

Look at the relevant part of our [template](chart/templates/workload.yaml).

```gotemplate
readinessProbe:
  httpGet:
    path: {{ .Values.readinessPath | quote }}
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
```

The braces tell Helm to evaluate an expression. `.Values.readinessPath` reads the final value. The pipe sends that value through `quote` so the rendered path is a YAML string. The probe normally runs every five seconds. Three consecutive failures mark an already ready container unready. A new container starts out unready until it passes. An unready container may be checked more often.

If you have Helm, run this optional comparison from the repository root. The [default values](chart/values.yaml) stand for the last healthy release. The [staging override](broken.yaml) reproduces the failing one. These [template commands](https://helm.sh/docs/helm/helm_template/) render locally. Do not install the chart.

```bash
cd study/ops-060
helm lint ./chart -f broken.yaml
helm template inventory ./chart --namespace staging -f broken.yaml
helm template inventory ./chart --namespace staging
```

Even the broken settings pass lint. Look for the only change between the generated workloads.

```diff
-              path: "/health"
+              path: "/ready"
```

The image stays `registry.example/inventory:v42`. The selector, target port and replicas are identical. The chart deliberately uses `Recreate` to explain why both old copies disappear in this staging example. A healthy rolling deployment with availability safeguards could keep old Pods serving while the new ones fail. Always check which ReplicaSet owns the endpoints before predicting customer impact.

## 4. Prove the diagnosis from a running system

The following read-only commands illustrate an authorized environment. The context and namespace names are fictional. Confirm the intended cluster before substituting a real context. In the EKS console you can inspect **Cluster → Resources → Workloads** and the Service. The commands below make it easier to compare individual conditions, labels and events.

```bash
kubectl config current-context
ctx=inventory-staging
ns=staging
kubectl --context "$ctx" -n "$ns" describe deployment inventory
kubectl --context "$ctx" -n "$ns" get pods -l app=inventory -o wide --show-labels
kubectl --context "$ctx" -n "$ns" describe service inventory
kubectl --context "$ctx" -n "$ns" get endpointslices \
  -l kubernetes.io/service-name=inventory -o yaml
```

Check which Pod names and addresses appear, whether `conditions.ready` is true, and which backend port is published. Choose a new Pod from the second command and paste its name at the prompt.

```bash
read -r pod
kubectl --context "$ctx" -n "$ns" describe pod "$pod"
kubectl --context "$ctx" -n "$ns" logs "$pod" -c api --tail=30
```

In the simulated evidence the Pod events report repeated HTTP 404s for readiness. Application access logs show requests to `/health`. From an approved in-cluster diagnostic environment with access to the example Pod IP, a teammate compared two safe GET requests.

```bash
curl -i --max-time 3 http://10.0.4.23:8080/health
curl -i --max-time 3 http://10.0.4.23:8080/ready
```

The first returned 404. The second returned 200. We kept the Pod and port constant and changed only the path. Something answered HTTP on that port. A connection timeout would send us down a different path. Confirm the responder really is the inventory app, especially when a proxy sidecar is present, and check that `/ready` genuinely signals readiness for this release.

## 5. Predict the endpoint count in Python

From `study/ops-060`, run [demo.py](demo.py) and its [tests](test_demo.py). No Helm installation is needed for this part.

```bash
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

```text
path=/health app=inventory matched=2 codes=[404, 404] ready=0
path=/ready app=inventory matched=2 codes=[200, 200] ready=2
path=/ready app=old matched=0 codes=[] ready=0
```

The function first checks every label required by the Service selector. For each matching Pod it looks up a simulated HTTP result by port and path. It counts successful responses under steady conditions, with one container per Pod and no other readiness gates. It skips timing and redirect handling.

**Self-check.** Compare the first and third lines. Both give you zero ready backends. Which one would you fix by changing the probe? Only the first. On the third line the selector found no Pods. You could spend all day perfecting the readiness URL and the Service would still have nobody to send traffic to.

## 6. Restore service and check the next release

Revert the offending Git change or correct the effective staging value to `/ready` after checking the application contract. Render the exact proposed revision with all overrides and review the diff. Let the approved sync process reconcile it. A manual live patch can be overwritten when [self-healing](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) is enabled. If the change introduces another failure, restore the last known healthy Git revision and effective values through the same process.

Check the reconciled commit, two updated and available replicas, Pod readiness and the ready EndpointSlice addresses. Then test the ordinary inventory URL through the proxy, verify the expected data and monitor the 503 rate. If Pods recover while users still see failures, move outward to proxy routing, upstream health and the client path.

For prevention, have CI render staging overrides and make a smoke test call the rendered probe path against the candidate image. Lint can catch malformed templates. Only a responding application can tell you whether that URL behaves as intended.

## 7. Interview practice

**1. Would another sync or Pod restart fix this?**

“Both would reuse the same bad probe. I'd compare the healthy and failing rendered manifests, confirm the 404 on the configured path and correct the value in Git. I'd verify the revised workload and the customer path.”

**2. Could the new Pods fail readiness without affecting customers?**

“Yes. If healthy old replicas remain available and can handle the load, customers may still get good responses. I'd check rollout strategy, ReplicaSets and each endpoint's owning Pod. Here Recreate removed that fallback.”

**3. What if restart counts climb instead?**

“I'd check the last termination reason and events for a liveness failure, memory kill or application exit. I'd use `kubectl logs` with `--previous` for the affected container when available. Readiness failure by itself doesn't restart it.”

**4. The database is briefly unavailable. Should the liveness check fail?**

“I'd ask whether restarting the application can repair the dependency. Restarting every replica during a database outage could make recovery harder. I'd keep liveness focused on the process and design readiness around which requests the instance can still safely serve. I'd alert separately on the database.”

**5. Every Pod is Ready, yet users still see 503. What next?**

“I'd trace one request and identify which component returned 503. I'd check selector matches, ready endpoint addresses and ports, then the proxy's backend configuration and logs. A readiness URL can succeed even while the actual inventory operation fails, so I'd test that operation too.”
