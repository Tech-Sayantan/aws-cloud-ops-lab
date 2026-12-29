# OPS-021 · The upload failed before it reached the application

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](06-systems-manager-access.md) · [Learner playbook](../../ansible/ops-021/fix.yml) · [Lab setup](../../ansible/ops-021/ops021-setup.sh)

A customer can upload small inventory reports. A larger report returns HTTP 413, and the application team sees no corresponding request. Which component rejected the upload?

## Evidence from the lab

The request passed through a loopback-only Nginx reverse proxy in front of a Python receiver. The receiver returned 200 only after reading the full declared body. The lab sent raw bodies, so the size here is the HTTP body size. A multipart form also carries headers and boundaries.

| Stage | Evidence | Interpretation |
| --- | --- | --- |
| Reproduce | Nginx logged an oversized body of 2,097,152 bytes and HTTP 413. | The 2 MiB body exceeded the 1 MiB limit. |
| Fix | The learner reported HTTP 200 at 2 and 10 MiB. The Nginx and backend logs both showed two successful requests. | The allowed uploads reached the receiver. |
| Upper boundary | Nginx rejected 11,534,336 bytes with HTTP 413. | The 11 MiB negative test still enforced a limit. |
| Repeat | The learner reported `changed=0` on a second playbook run. | The file already matched the intended setting. Application behavior requires a separate test. |
| Roll back | Live inspection found `1m` again. A fresh 2 MiB upload returned 413. Nginx and Ansible syntax checks passed. | The rollback restored the original behavior. A check-mode run at `1m` reported zero changes. The default check-mode run proposed a return to `10m`. |

The rollback was deliberate. The server was still at the old limit during review. The review did not apply another fix. A real incident remains unresolved if customers still hit 413 at an approved size.

## How to explain this in an interview

**Where would you start?** Reproduce a small and a failing upload on the same endpoint. Correlate the time or request ID across the public entry point, proxy and service. A 413 can originate in several layers. Here the Nginx error log named the oversized body and the backend saw only successful uploads. Check the effective directive for the matched location, including any inherited values. Avoid increasing a global limit unnecessarily.

**What triggered the reload?** The Ansible task reports whether it changed the file. On change, `notify` queues the named handler for that host. Multiple notifications to the same handler normally result in one execution per flush. A rerun without a change skips the handler. The assertion restricts allowed values, and the module validates the complete candidate configuration with `nginx -t` before installation. A syntax check alone cannot tell you whether the upload policy is right.

**What if 100 machines report success and customers still fail?** Compare the inventory with the live load balancer targets. Confirm the active configuration and successful reload on affected hosts. Test through the public route and trace the responding layer. Compare error rates and latency with the pre-change baseline, halt the rollout if needed and roll back if the change introduced the failure.

**Why did the Terraform plan stay clean after rollback?** Ansible manages the local Nginx file. Terraform manages the EC2 and supporting infrastructure here. A clean infrastructure plan says nothing about this file's live value.

## Reproduce on a disposable Amazon Linux 2023 host

Use a regular Linux user with Nginx, Ansible Core, Python 3 and curl installed. From a checkout on that host, run the setup once. Run the playbook from the lab directory because it uses `playbook_dir` to find a standalone Nginx configuration. The playbook targets the current machine.

```bash
cd ansible/ops-021
export PATH="$PATH:/usr/sbin"
bash ops021-setup.sh
cp fix.yml "$HOME/ops021-413/"
cd "$HOME/ops021-413"
./upload 2
grep 'too large body' error.log
ansible-playbook -i localhost, fix.yml --check --diff
ansible-playbook -i localhost, fix.yml --diff
./upload 2
./upload 10
./upload 11
ansible-playbook -i localhost, fix.yml
ansible-playbook -i localhost, fix.yml -e upload_limit=1m
./upload 2
```

The rollback intentionally ends at 1 MiB. Reapply the default playbook if the server should continue accepting 10 MiB. Use `./stop-lab` when finished with these processes. EC2 and storage have a separate Terraform lifecycle.

In a shared Nginx configuration with multiple matching directives, the playbook's single-line search could update a different location. Manage a dedicated configuration fragment or template and validate the full configuration before reload.

[Request size limits](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size) · [Ansible handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_handlers.html) · [Terraform planning](https://developer.hashicorp.com/terraform/cli/commands/plan)
