# OPS-021 · Why did Nginx get a reload request?

[Incident and acceptance criteria](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · Checkpoint 1 · Local practice

**Question.** A user reports HTTP 413 on a large inventory upload. Our example starts with a 1 MB limit. We want a 10 MB limit and a reload only when the file changes. We used a local preview file and a debug handler. Running Nginx, testing HTTP and recovering an EC2 service remain future checks.

## Read the playbook like an operator

1. The `web` group contains `localhost` with the local connection. The control machine and the target are the same Mac for this exercise.
2. The assertion checks the proposed limit. Our lab accepts integers from 1 to 20. Nginx accepts zero as a way to disable its request size check, so a syntax check alone would miss this policy violation.
3. The template module renders `client_max_body_size {{ upload_limit_mb }}m;` and compares the result and requested permissions with the target file.
4. If that task reports a change, `notify` queues the named handler for the affected host. The current handler uses `debug` to print a message. In a real deployment, we would validate the candidate configuration and control when the service reloads.

## What actually ran

We used Ansible Core 2.22.1 and an isolated copy of the learner's four local files. The syntax check passed. The preview already contained `10m`. The original files stayed unchanged.

| Test | Recap | Handler calls | Value on disk afterward |
| --- | --- | ---: | --- |
| Current file already matched | ok=2 changed=0 failed=0 | 0 | 10m |
| Check mode, starting from 1m | ok=3 changed=1 failed=0 | 1 | 1m |
| Apply the repair | ok=3 changed=1 failed=0 | 1 | 10m |
| Repeat the same play | ok=2 changed=0 failed=0 | 0 | 10m |
| Request zero | ok=0 changed=0 failed=1 | 0 | 10m |
| Manually drift to 1m and repair | ok=3 changed=1 failed=0 | 1 | 10m |
| Repeat after repair | ok=2 changed=0 failed=0 | 0 | 10m |

Check mode predicted the change, so the debug handler printed its message. The file stayed at 1m until the normal apply. The failing assertion stopped the zero-value run before the template could overwrite the good file.

In a separate temporary example, two different files changed, each task notified the same handler, and an ordinary debug task ran afterward. The handler printed **once**, after that ordinary task. Ansible combines repeated notifications per host until handlers run. An explicit `meta: flush_handlers` moves that point earlier and a later change can queue the handler again.

## Explain this in an interview

**How can Ansible work without its own agent?** The control node uses a connection plugin. On Linux it often connects over SSH, executes a module, usually via Python, and receives a structured result. Some actions run on the controller. Our local example used no SSH. An AWS Systems Manager connection requires the SSM Agent on EC2.

**What is a handler?** A task is one action. A handler is a task scheduled by a notification when the notifying task reports a change. The handler normally runs at the end of the task section. A later failure can prevent a pending handler from running on that host.

**Does changed=0 mean the site is healthy?** It means no executed task reported a change on that host. Check the recap for failures and skipped checks. A correct file can sit on a stopped server. Check the active service, then make a representative HTTP request through the path users take.

**Does idempotency guarantee safety?** An incorrect setting can be perfectly repeatable. Validate the candidate and policy, test one host, verify traffic, expand in batches, and retain a known-good rollback. After a reload failure, compare the file on disk with what the service actually loaded.

## Repeat the experiment

From the learner's local `ansible/ops-021` directory with the lab virtual environment active, start from 10m and predict the reload count on each run.

```bash
ansible-playbook -i inventory.ini site.yml --diff -e '{"upload_limit_mb":12}'
ansible-playbook -i inventory.ini site.yml --diff -e '{"upload_limit_mb":12}'
ansible-playbook -i inventory.ini site.yml --diff
```

Expect one simulated reload, then none, then one. Extra variables apply only to the invocation that supplies them. The last command returns the preview to 10m.

[Ansible handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html) · [Failure behavior](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html) · [Nginx request body limit](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size)
