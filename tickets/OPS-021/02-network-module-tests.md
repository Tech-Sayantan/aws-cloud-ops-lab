# OPS-021 · What does the network module promise?

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](01-ansible-handlers.md)

A developer changes a VPC name. Terraform accepts the configuration, but the test fails. Which check should we trust? Both checks worked. The configuration was valid, and the name still broke the naming convention that the test was written to protect.

## What the checks proved

We tested a temporary copy of the local network module using Terraform 1.17.2, the AWS provider schema at 6.74.0 and Checkov 3.4.17. All three Terraform runs used a mocked AWS provider and plan mode. We made no AWS deployment.

| Check | Evidence |
| --- | --- |
| Formatting and validation | Both passed. |
| `dev_network` | The corrected VPC name was `ops021-dev` and the web subnet was `10.21.1.0/24`. The original name `ops-dev` had failed the naming assertion. |
| `reject_typo` | The test passed because input validation rejected `prdo`. |
| `verify_subnet_security` | The default prevented automatic public IPv4 assignment. |
| Checkov `CKV_AWS_130` | This specific subnet policy passed. We did not run a full policy scan. |

In a separate copy, setting `map_public_ip_on_launch` to `true` failed both the security assertion and the Checkov policy. The two unrelated tests still passed. Restoring `false` returned the Terraform suite to three passes. The original module stayed unchanged.

## Why the distinction matters in an interview

**Validation vs. behavior.** A valid expression can produce the wrong subnet range or name. Write tests that describe the behavior the application team depends on. Mocked tests cannot establish AWS IAM permissions, quotas or actual connectivity.

**Routing vs. address assignment.** A direct route to an internet gateway makes a subnet public. Automatic public IP assignment is a separate setting. A disabled default alone cannot establish that a host is unreachable from the internet.

**Why expose only subnet IDs?** A caller needs a stable way to select where an instance launches. The current module has one subnet, so `subnet_id` is a single string. An internal resource rename can preserve the same output. If placement across zones matters, expose a map of IDs keyed by zone. The caller can select a zone without relying on list order or the full AWS resource schema. Renaming an existing resource also requires handling its Terraform state address.

**A useful rule.** Inputs describe what callers can choose. Outputs describe what callers can depend on.

## Repeat locally

From `terraform/ops-021/modules/network` with the provider initialized, run the following.

```bash
terraform fmt -check -recursive
terraform validate
terraform test
uvx --python 3.12 checkov@3.4.17 -f main.tf --framework terraform --check CKV_AWS_130 --skip-download
```

[Terraform tests](https://developer.hashicorp.com/terraform/language/tests) · [Module outputs](https://developer.hashicorp.com/terraform/language/values/outputs) · [AWS subnet routing](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html) · [Checkov policy index](https://www.checkov.io/5.Policy%20Index/terraform.html)
