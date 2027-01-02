# OPS-078 · Jenkins to GitHub Actions · All 126 tests passed. Why stop the release?

[Course index](../../README.md) · [OPS-078 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/79) · [Quick revision](../../interview/delivery.md#ops-078) · [Worked example](#4-rehearse-the-broken-and-corrected-releases) · [Interview practice](#7-interview-practice)

**Study only.** You are reviewing a fictional migration. The runnable example uses local Python. It never contacts Jenkins, SonarQube, GitHub or AWS. The workflow example lives outside the workflows folder and has no deployment job.

Imagine the release manager shows you two green test reports for the inventory service. She asks, “Can we switch off Jenkins tonight?” You scroll a little further.

| Evidence for revision r42 | Jenkins | GitHub Actions |
| --- | --- | --- |
| Unit tests | 126 passed | 126 passed |
| Analysis uploaded | Yes | Yes |
| SonarQube quality gate for that analysis | ERROR | ERROR |
| Next step | Release stopped | Waiting for production approval |

**Would you approve the migration?** I would pause it here. Both systems received the same warning. Only one of them prevented a release. Even if a careful reviewer catches this today, tomorrow's reviewer could be approving a change they reasonably believe passed every required check.

## 1. Start with the job the pipeline does

A pipeline is a set of decisions about a change. Can we build it? Does the program still work? Does it meet our quality rules? Which exact image did we approve? Who can put it in production? How do we get back if it breaks?

Follow a single revision through the old system before translating any code. In Jenkins, open **Build History → the build → Console Output**. Record the checked-out commit, agent image, build commands, test report locations, analysis task, published artifact and last stage executed. Read the Jenkinsfile **and** the version of any shared library it calls. A single call such as `releaseService()` can hide half the process.

Now open **GitHub → Actions → the matching run → each job**. Compare the checkout SHA, commands, job dependencies and the first difference in results. Read **Settings → Environments** for approvals and deployment restrictions. A YAML file can name an environment while the protection rules live in repository settings.

| What Jenkins did | Where to look in Actions | Mistake that can look successful |
| --- | --- | --- |
| Selected an agent with a JDK and tools installed | Runner, tool versions, container and working directory | Different Java versions or an old workspace cache change the build |
| Ran tests and collected JUnit XML | Test exit status, suite names, skipped tests and uploaded reports | Report uploaded even though the test error was ignored |
| Waited for the SonarQube result | Analysis step and dependencies of the release job | Submission succeeded before the verdict arrived |
| Passed one built image through environments | Registry, immutable digest and job outputs | A later build reused the same tag |
| Required a release manager | Protected environment, reviewers and allowed refs | Production job ran without the old restriction |
| Serialized releases | Concurrency group and the identity allowed to deploy | Both systems updated production at once |

Ask which events start the old job. A branch push, a pull request, a nightly scan and a release tag are four different permissions decisions. On a pull request one system may test a proposed merge while the other tests the source branch tip. Compare the actual checked-out commits before interpreting a test difference.

## 2. Find the missing decision

Unit tests exercise examples chosen by developers. SonarQube evaluates analysis results against a **quality gate**, a set of agreed conditions such as coverage on changed code. Suppose all existing tests pass but a new branch of logic has no tests. Both outcomes in the table can be correct.

Think of uploading the analysis like submitting a paper for grading. You get a submission receipt first. The grade comes later. Somewhere the pipeline must wait for that grade and act on it.

Here is the relevant fragment of a Jenkins declarative pipeline. It assumes a configured Jenkins SonarQube integration called `northstar`, an installed scanner and a project already configured for analysis.

```groovy
stage('Analysis') {
    steps {
        withSonarQubeEnv('northstar') {
            sh 'sonar-scanner'
        }
    }
}
stage('Quality gate') {
    steps {
        timeout(time: 10, unit: 'MINUTES') {
            waitForQualityGate abortPipeline: true
        }
    }
}
```

`withSonarQubeEnv` makes the configured server available and associates the submitted task with this run. `waitForQualityGate` waits for that analysis result. `abortPipeline: true` stops the pipeline on rejection. `timeout` puts a limit on the wait. For this [Jenkins integration](https://www.jenkins.io/doc/pipeline/steps/sonar/) verify the SonarQube webhook points to the Jenkins URL ending in `/sonarqube-webhook/`, including the trailing slash. If this stage hangs, check task processing and webhook delivery before assuming the code failed the gate.

One approach on a trusted Actions job with a configured scanner is to ask the scanner itself to wait. This is a fragment from an example integration design. The local exercise below needs no scanner or tokens.

```bash
sonar-scanner \
  -Dsonar.qualitygate.wait=true \
  -Dsonar.qualitygate.timeout=300
```

The first flag makes the scanner check the result for its own analysis. The second bounds the wait in seconds. Let a failure end this required step. A processing timeout and a quality rejection need different investigations. Both block release until you have a pass. See [SonarQube scanner parameters](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/analysis-parameters/parameters-not-settable-in-ui).

If you use a separate gate action, give it the task metadata from this run. Looking up the latest result by project name can accidentally approve r42 using r43's result.

## 3. Read the dependency in the YAML

Open [parity.yml.example](parity.yml.example). It uses a made-up verdict so you can concentrate on the control flow. A user-selected result is appropriate only in this rehearsal. In production the trusted analysis step supplies the decision.

```yaml
  would-request-approval:
    needs: verify
    runs-on: ubuntu-latest
    steps:
      - run: echo "The rehearsal reached the approval boundary"
```

- `would-request-approval` is a job name. It prints a message. It never opens a real approval or deploys.
- `needs: verify` makes it wait for the verification job. With the normal [job success condition](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idneeds), failure or a skipped dependency prevents this job from running. Without the dependency, jobs can start in parallel.
- `runs-on` selects a runner. A new job can run on a different machine. Pass a report or a digest explicitly when another job needs it.
- The earlier `verify` step exits with status 1 unless the result is exactly `OK`. Check for `continue-on-error`, shell logic swallowing failures and conditions like `always()` that change how failures propagate. Uploading diagnostic reports after a failure is useful. Advancing the release would be a defect.

**One detail that matters in a real migration.** An environment approval is evaluated before that environment's job runs. If you put the gate check inside the production job, the reviewer can be asked to approve before the check executes. Put the check upstream and require it in `needs`.

## 4. Rehearse the broken and corrected releases

From the repository root, run the example if you want to follow the decisions. You can also just read the table.

```bash
cd study/ops-078
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

| What changes in [demo.py](demo.py) | Expected output | Why it matters |
| --- | --- | --- |
| r42 reaches approval in Actions | `DEFECT` | The migration weakened the release rule. |
| Fix the dependency and replay r42 | `EXPECTED BLOCK` | The pipeline fix works even though the code still fails the gate. |
| A corrected r43 passes in both systems | `PARITY` | They agree that the revision can go for review. |
| The deploy job presents a different image digest | `BLOCK` | The candidate changed after testing. |
| Trusted, approved job, one writer, exact tested digest | `ELIGIBLE` | You still have to verify what actually ran. |

`Report` groups the facts from one run. `replace` copies a report while changing one field so you can see exactly which fact changed the decision. `compare` checks the commit and the sorted test names. Sorting ignores execution order. If one job silently drops `pay` and adds `logout`, the total can still be 126. The [test for two different suites](test_demo.py) demonstrates that trap.

`release` asks a second question. Can the new system deploy this candidate after cutover? It checks evidence from one report plus approval, trust, the active deployment owner and the digest. These are supplied facts in the exercise. Real systems establish them from protected settings, reviewed build outputs and cloud identity. A Python Boolean written by a contributor cannot prove their authorization.

## 5. Give each job only the access it needs

An untrusted pull request can change a build script. Running it on a machine that can reach production can give that code the same access as the machine. Use a clean hosted runner for untrusted tests, read-only repository access where needed and no production credentials. Avoid checking out untrusted code in a privileged workflow.

A trusted job might need to call an internal SonarQube server. For a self-hosted runner, restrict the runner group to trusted repositories and workflows, isolate network access, use a fresh environment for each job and destroy it afterward. Check that logs are retained safely and caches cannot carry untrusted files into a privileged job. A label such as `private` selects a runner. Access controls decide who may use it. See [GitHub's runner guidance](https://docs.github.com/en/actions/reference/security/secure-use).

For AWS, OpenID Connect (OIDC) lets a GitHub job present a signed identity to AWS and request temporary credentials. This job fragment shows where deployment permissions belong. It omits the role assumption and deployment implementation.

```yaml
deploy:
  needs: [verify, build-and-test-image]
  if: github.ref == 'refs/heads/main' && github.event_name == 'push'
  environment: production
  runs-on: ubuntu-latest
  permissions:
    contents: read
    id-token: write
```

`id-token: write` allows this job to request an identity token. AWS still needs to trust the issuer, the audience and the subject. For the standard AWS integration the audience is normally `sts.amazonaws.com`. With the traditional subject format, `repo:ORG/REPO:environment:production` describes a job using that environment. A rule expecting `repo:ORG/REPO:ref:refs/heads/main` describes a different context.

Check the repository's actual subject format, including immutable owner and repository IDs where enabled. In **IAM → Roles → deploy role → Trust relationships**, compare the conditions with the expected identity. In **GitHub → Settings → Environments → production**, confirm allowed branches and reviewers. Keep the trust narrow. Never print a raw token to debug a failed login. See [AWS federation from GitHub](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) and [GitHub environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).

If assumption succeeds but a deployment API denies the request, check the role's permissions for that operation and resource. An identity that can assume a role may still be unable to update the service.

## 6. Prove which image reached customers

During comparison keep Jenkins as the only deployer. Actions can produce a candidate and record what it would have deployed. Save the commit, test results, scanner task and digest together. After cutover build the candidate once, test that exact image and promote it by digest.

For an authorized existing single-platform ECS deployment, compare **ECR → inventory → Images → image digest** with the tested digest recorded by CI. Then open **ECS → cluster → service → running task → container**. Inspect the running digest. These read-only commands assume your usual authorized AWS profile and the Mumbai Region.

```bash
printf 'Tested digest including sha256 prefix: '
read -r DIGEST
printf 'Cluster name: '
read -r CLUSTER
printf 'Running task ARN: '
read -r TASK

aws ecr describe-images --repository-name inventory --region ap-south-1 \
  --image-ids "imageDigest=$DIGEST" \
  --query 'imageDetails[].{Digest:imageDigest,Tags:imageTags}'
aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK" --region ap-south-1 \
  --query 'tasks[].containers[].{Name:name,Running:imageDigest,Status:lastStatus}'
```

The [ECR lookup](https://docs.aws.amazon.com/cli/latest/reference/ecr/describe-images.html) proves the candidate exists. Compare the [running application container](https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_Container.html) separately from sidecars. Check every replacement task after rollout. With multi-platform images distinguish the image index from the platform-specific manifest and verify their relationship before declaring a mismatch.

**Switch over.** Compare a rejected run, a passing run and an unauthorized context. Require the first to stop before approval and the unauthorized job to fail to obtain deployment privileges. Freeze releases, let active jobs finish, disable Jenkins deployment and then enable the protected Actions job. GitHub concurrency cannot serialize an independent Jenkins writer. Pin third-party actions to reviewed full commit SHAs.

**Recover.** If customers see errors, stop further changes and use the authorized release path to restore the last known good compatible digest. Check database compatibility first. Confirm running tasks, a real inventory read and error rate. If the pipeline itself is defective, disable Actions deployment and drain active jobs before restoring Jenkins as the only writer. Verify its credentials and artifact access still work.

## 7. Interview practice

**“Both builds passed. Why spend time testing a failed build?”**

“I need to show the new pipeline rejects changes the old one rejected. I'd run a known failed gate through both and confirm no approval or deployment starts. Then I'd use a passing revision to prove the successful path too.”

**“The gate timed out. Should I rerun all the tests?”**

“I'd inspect the analysis task for this run, server queue and connectivity. With Jenkins I'd check webhook delivery. Until I have a verified pass the release stays blocked. A timeout gives me no quality verdict.”

**“Could we just move the Jenkins AWS access key into GitHub Secrets?”**

“I'd use a restricted deployment job with OIDC and short-lived credentials. I'd verify an approved job can assume the role and a pull request cannot. I'd retire the old key after confirming the fallback path.”

**“Why do two builds of the same commit have different digests?”**

“Check mutable base tags, resolved dependencies, build metadata and target platforms. I'd investigate reproducibility separately and release the exact artifact we tested. Rebuilding at approval can introduce new content.”

**“Would you run a pull request on the private runner if it needs an internal dependency?”**

“I'd check who controls that code and what the runner can reach. I'd look for a sanitized fixture or a narrowly isolated test service. A trusted post-review job can run the internal check before deployment.”

**Try it aloud.** A rejected commit reaches the approval screen but nobody clicks approve. What failed? The required check ran too late or its failure was ignored. A pending approval only tells you that the release has yet to proceed. You still need evidence that the pipeline will stop it next time.
