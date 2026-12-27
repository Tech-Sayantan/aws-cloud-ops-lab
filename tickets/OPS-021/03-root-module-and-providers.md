# OPS-021 · How does the network module know where to run?

[Ticket 22](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/22) · [Previous checkpoint](02-network-module-tests.md)

The development root module passes the environment label to the network module. The AWS region reaches it through a different mechanism. Follow those two values when debugging a deployment.

| Value | Where it comes from | How the network module receives it |
| --- | --- | --- |
| `dev` | Local `terraform.tfvars` | The caller passes `environment = var.environment` explicitly. |
| `ap-south-1` | The default on the root variable `aws_region` | The root configures its default AWS provider. The network module inherits that configuration. |

## Interview questions

**Why declare provider requirements twice?** Each module states which provider source it needs and which versions work. During initialization, Terraform picks a single compatible version per provider source for the configuration. Both modules currently pin `hashicorp/aws` to 6.74.0. The root supplies the settings for connecting to AWS. A child can inherit those default settings even though it declares its own requirements.

**Why did the pipeline choose dev when I supplied stage?** For the CLI, inspect these sources from lowest to highest priority. Start with the variable default, then `TF_VAR_*`, then `terraform.tfvars`, then `terraform.tfvars.json`, then automatic variable files in lexical order. Explicit `-var` and `-var-file` arguments come last, in command-line order. The root's local values file is ignored by Git, so a clean CI checkout must supply its own required environment input.

**How do I use the same module in Mumbai and Singapore?** Define a second provider configuration with an alias. Call the module again under a different name and pass the alias through the module's `providers` argument. A setting such as `providers = { aws = aws.singapore }` tells that module to use the Singapore configuration for its default AWS provider. If the networks must connect, plan distinct address ranges first.

## Verification

The mentor ran these checks on an isolated copy of the learner's configuration. The optional console exercises were outside this checkpoint.

- Formatting and validation passed. The dependency graph linked the network VPC to the root AWS provider.
- The local root inputs resolved to `dev` and `ap-south-1`. The root exposes the VPC and web subnet IDs through outputs.
- A temporary mocked root test supplied `dev` explicitly. The plan showed two additions, a VPC named `ops021-dev` and a subnet with CIDR `10.21.1.0/24`. There were no changes or deletions.
- The three existing child module tests passed.

No AWS resources were deployed. The plan covers the VPC and subnet only. Routing, instance access and the actual application still need to be tested.

[Terraform inputs](https://developer.hashicorp.com/terraform/language/values/variables) · [Providers in modules](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
