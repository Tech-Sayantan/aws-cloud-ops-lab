# OPS-038 · ECS on Fargate · Why did our new task stop before the first application log?

[Course index](../../README.md) · [OPS-038 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/39) · [Quick revision](../../interview/delivery.md#ops-038) · [Worked example](#4-make-the-release-decision-in-python) · [Interview practice](#7-interview-practice)

**Interview study.** The incident, logs and release records are simulated. The Python example works offline. You can work through the investigation without creating anything in AWS.

Customers can still open the inventory page. The deployment screen looks terrible. Revision 41 is serving traffic while every new task for revision 42 stops with `CannotPullContainerError`. The release changed both the image and the subnet. A colleague offers to give the application administrator access “just for five minutes.”

Before anyone changes permissions, ask **how far did this particular task get?** The answer tells us whose credentials matter, which screen to open and whether the application had any chance to write a log.

## 1. Follow the release from a build to a running process

Imagine you wrote the inventory API. You need the same program, Python version and dependencies on every machine. The build bundles those files into a container **image**. Amazon Elastic Container Registry (ECR) stores it in a repository called `inventory`. Think of the repository as the collection of builds for this application.

Amazon Elastic Container Service (ECS) coordinates the running copies. In this case **Fargate** provides the compute for each task. We choose CPU, memory, networking and permissions. AWS operates the underlying hosts.

| Term | What you would point to during this incident |
| --- | --- |
| Cluster | The ECS location where our staging services are grouped |
| Task definition | A versioned recipe with image reference, roles, ports, resource requirements and logging configuration |
| Task | One attempt to run that recipe. It has its own ID and can include several containers |
| Service | The controller trying to maintain the desired number of healthy tasks across deployments |

`inventory:42` as a **task definition** means revision 42 of a recipe. `inventory:release-42` as an **image** means a repository and a tag. The names happen to resemble each other. ECS has no rule that turns a revision number into an image tag. The deployment pipeline supplies that string.

```text
Build pushes image → ECR stores manifest and layers
Release selects task definition → ECS service starts a replacement task
Fargate gets credentials → reads the manifest → downloads the layers
Container starts → application listens → health checks pass → traffic arrives
```

A **manifest** describes the image and points to its components. The **layers** contain the files. A **tag** is a human-readable label that can point to a manifest. A **digest** identifies the content. In a repository that allows tag changes, the same tag can point to different content tomorrow. That is why we retain the full digest in the approved release record. AWS shows both reference formats in the [task definition image settings](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_definition_parameters.html).

For this failure the inventory container never started. Empty application logs make sense. Empty logs alone would also fit broken log delivery, so we still need the stopped task's reason.

## 2. Read the evidence from the failed attempt

Open **ECS → Clusters → the staging cluster → Services → inventory → Events**. Check how many healthy tasks remain and whether the service is repeatedly trying to replace them. Under **Tasks**, include stopped tasks, choose a recent failure and record its task definition, stop reason and the individual container's reason. Capture these while the failed attempt is still visible. A sidecar container can fail its own pull too.

For an authorized environment, the read-only CLI equivalent below uses example service names and the Mumbai lab profile. Substitute the actual names first. Run the blocks in one terminal. Confirm the account before interpreting an empty result.

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1
cluster=staging
service=inventory
aws sts get-caller-identity --query Account --output text
aws ecs describe-services --cluster "$cluster" --services "$service" \
  --query 'services[].deployments[].{Definition:taskDefinition,Running:runningCount,State:rolloutState}'
aws ecs list-tasks --cluster "$cluster" --service-name "$service" \
  --desired-status STOPPED --query taskArns
```

The service view tells you which deployments still have running tasks. Running counts alone cannot establish customer health. Choose a stopped task from the affected deployment window. Paste its ARN at the prompt, then confirm the returned revision and timestamp.

```bash
read -r task_arn
aws ecs describe-tasks --cluster "$cluster" --tasks "$task_arn" \
  --query 'tasks[].{When:stoppedAt,Definition:taskDefinition,Why:stoppedReason,Containers:containers[].{Name:name,Image:image,Reason:reason,Digest:imageDigest}}'
```

A shortened version of our evidence reads like this.

```text
Definition      inventory:42
Container       web
Image           123456789012.dkr.ecr.ap-south-1.amazonaws.com/inventory:release-42
Reason          CannotPullContainerError ... requested manifest ... not found
```

The top-level error names the operation. The words after it narrow the search. Here the registry returned a meaningful answer about a particular reference. Changing a subnet first would leave that reference untouched. [AWS lists several causes for image pull errors](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_cannot_pull_image.html).

## 3. Compare what was requested with what was published

Open the exact task definition revision in ECS and the matching **ECR → Private repositories → inventory → Images** page. Compare account, Region and repository before looking at tags. A developer may be showing you the right image in a different account.

```bash
aws ecs describe-task-definition --task-definition inventory:42 \
  --query 'taskDefinition.{Agent:executionRoleArn,App:taskRoleArn,Platform:runtimePlatform,Images:containerDefinitions[].image}'
aws ecr describe-images --repository-name inventory \
  --image-ids imageTag=release-42 --query 'imageDetails[].imageDigest'
aws ecr describe-images --repository-name inventory \
  --image-ids imageTag=build-42 --query 'imageDetails[].{Tags:imageTags,Digest:imageDigest}'
```

In this example the first ECR lookup returns `ImageNotFoundException`. The second succeeds. CI published `build-42` while the release job constructed `release-42`. If your own lookup returns `AccessDeniedException`, the tag's existence remains unknown. Your terminal is using your profile. The task has a separate identity.

The build job saved the approved digest. For our single-platform image it matches the digest under `build-42` exactly. A similar tag name or a recent upload time would be weak evidence. Also check the operating system and CPU architecture. A multi-platform image may have an index digest and separate child manifest digests for ARM64 and x86-64. Follow the approved index to the matching platform before comparing a platform-specific digest.

## 4. Make the release decision in Python

From the repository root, run the optional [example](demo.py) and its [tests](test_demo.py). They use only Python's standard library.

```bash
cd study/ops-038
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

```text
:release-42    -> REFERENCE_MISSING
:release-41    -> WRONG_ARTIFACT
:build-42      -> APPROVED_DIGEST_FOUND
@sha256:aaaaaa -> APPROVED_DIGEST_FOUND
```

Read `assess` from the top. It separates the repository from the requested tag or digest. It walks through an invented ECR response and adds matching digests to a Python set. A set keeps each distinct value once. Zero matches explains our failure. Two different matches for one tag would be contradictory evidence, so the function asks for another snapshot. One match still has to equal the approved digest.

Notice the second line. Switching blindly to an existing tag could make the deployment green while quietly shipping yesterday's feature. The old image is useful for a deliberate rollback. It fails today's release check. The final line shortens the digest for display only. The comparison uses all of it.

This would be one useful check between publishing and deploying. A real pipeline also verifies approval, platform and provenance. This exercise cannot establish whether Fargate can reach the registry or authenticate.

## 5. Change one symptom and follow the new evidence

**If the reason says access denied**, first identify the denied action and principal. The [task execution role](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html) lets the Fargate agent do startup work. For private ECR pulls check `ecr:GetAuthorizationToken` and the repository actions `ecr:BatchGetImage`, `ecr:GetDownloadUrlForLayer` and `ecr:BatchCheckLayerAvailability`. Check the repository policy, especially for a cross-account pull, and applicable explicit denies. Narrow any fix to the required access.

The **task role** supplies credentials to the running inventory code. If the app starts, reads a report from S3 and receives an S3 denial, that is when this role becomes interesting. An administrator grant to this role would expand what the application can do while leaving our failed pull unchanged.

**If the reason says timeout**, find the new task's subnet and security groups. A private subnet can use correctly routed NAT egress. In a private-only design for Linux Fargate 1.4.0 or later pulling from private ECR, trace three destinations through the [ECR endpoint requirements](https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html).

1. The ECR API endpoint handles operations such as authorization. Check DNS resolution and private DNS settings.
2. The ECR Docker registry endpoint serves registry requests. For both interface endpoints check task egress and inbound HTTPS on the endpoint security group from the task's security group.
3. ECR stores image layers in S3. Check the S3 gateway endpoint association with the task subnet's route table and whether the endpoint policy permits the required layer objects.

Logging and secrets may need their own paths. A working registry connection proves only part of startup. The [PrivateLink guide](../ops-094/README.md) helps you trace the interface endpoint side.

## 6. Recover without sacrificing the working tasks

Keep the healthy tasks running revision 41 in service. Check capacity and deployment settings before replacing them. Register a new task definition revision with the verified full `repository@sha256:<64-hex-digits>` image reference through the release workflow. Revisions are immutable. Suppose the next one is 43.

Follow a task running revision 43 through startup. Inspect its container digest using the earlier `describe-tasks` query with a running task ARN. Check service stability, healthy load balancer targets and a normal inventory request returning the expected `keyboard,12` row. Confirm which revision handled the request using a trace or release identifier. Otherwise 41 could be answering every test.

If new tasks fail again, halt the rollout or return the service to the last healthy revision and known working network configuration. Check that the old image is still retrievable before depending on fresh tasks running revision 41. The [ECS deployment circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html) can automate rollback for supported rolling deployments when configured and a completed deployment exists. Verify recovery even after automatic rollback.

**Self-check.** Would fixing the image guarantee success in the new subnet? No. We established one definite defect. A later layer download timeout could reveal a second problem. Keep following the next failed operation.

## 7. Interview practice

**1. The old tasks are healthy. Does that prove ECR is reachable?**

“No. They may have started hours before the change and can keep serving from their running containers. I'd identify the new task's subnet and read its pull error. A fresh successful pull under the same conditions is much stronger evidence.”

**2. The developer can pull the tag from a laptop. Why does the task fail?**

“I'd compare the complete registry URI and requested platform first. The developer and Fargate use different credentials and network paths. For access denied I'd check the execution role and repository policy. For a timeout I'd trace the task's actual route and DNS.”

**3. Why care about S3 if the image lives in ECR?**

“The registry provides the image description. The layers are stored in S3. The task can authenticate and still fail while downloading those files. In an endpoint-only subnet I'd check the S3 route table association and endpoint policy before widening any application permissions.”

**4. Someone proposes recreating the missing tag immediately. What would you say?**

“I'd recover the approved build digest and compare it with the published artifact. I'd use the approved release process to deploy that exact content and fix the mismatch between the build and release jobs. A quick retag without that check might deploy the wrong code.”

**5. What evidence would you put in the ticket before closing it?**

“I'd attach the failed revision, requested reference, manifest error and the verified build digest. I'd record the corrected revision, fresh task digest, target health and a successful inventory response traced to the new release. I'd include the pipeline check that prevents a repeat.”
