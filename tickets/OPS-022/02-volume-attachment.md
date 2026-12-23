# OPS-022 · The volume is attached. Can the application use it?

[Incident #23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [Storage discovery](01-storage-discovery.md) · [Terraform configuration](../../terraform/ops-022-inventory/main.tf)

The learner ran Terraform against the lab server. AWS reported an encrypted 1 GiB gp3 volume in the same Availability Zone as the instance. The volume was `in-use`, its attachment was `attached` at `/dev/sdf`, and the original 8 GiB root volume remained at `/dev/xvda`.

## What the two additions meant

| Terraform address | What it represents |
| --- | --- |
| `aws_ebs_volume.inventory` | The new block device and its capacity, encryption, location and tags. |
| `aws_volume_attachment.inventory` | The relationship between that volume and the existing EC2 instance. |

The instance was a data source. We verified the volume and attachment IDs in state against the live EC2 mapping and the saved Terraform output. The two resources produced one new disk. The new disk had deletion on instance termination disabled, so include it explicitly in cleanup.

## Follow the same disk across tools

On the Mac, the first command lists managed resources and data sources. The second prints the new volume ID from local state. Compare that ID privately with the volume attached in **EC2 → Instances → Storage**.

```bash
cd ~/Developer/projects/aws-cloud-ops-lab/terraform/ops-022-inventory
terraform state list
terraform output -raw inventory_volume_id
echo
```

## Read the three new Terraform outputs

The inventory team needs the size, type and location of the data disk. We already manage the volume with Terraform, so we can expose those attributes by name.

| Output name | Value expression | Verified value |
| --- | --- | --- |
| `inventory_volume_size` | `aws_ebs_volume.inventory.size` | 1 GiB |
| `inventory_volume_type` | `aws_ebs_volume.inventory.type` | `gp3` |
| `inventory_availability_zone` | `aws_ebs_volume.inventory.availability_zone` | `ap-south-1a` |

Read the first expression from left to right. `aws_ebs_volume` is the resource type, `inventory` picks the specific resource in this configuration, and `size` reads its capacity. Changing the output name only changes what you ask Terraform to display. Changing the resource's `size` argument would request a storage change.

We ran formatting and validation, reviewed a saved plan and applied only the three new outputs. Terraform reported zero resources added, changed or destroyed. A second plan reported no changes.

```bash
terraform output inventory_volume_size
terraform output -raw inventory_volume_type
echo
terraform output -raw inventory_availability_zone
echo
```

[Terraform reads outputs from state](https://developer.hashicorp.com/terraform/cli/commands/output). A value of 1 GiB tells us the provisioned capacity in state. To measure available space for a file, check the filesystem serving its path inside Linux.

**Interview question — Why could an in-use volume be missing from `df`?**

AWS knows a disk is attached to an instance. Linux can see the disk in `lsblk` even when there is no mounted filesystem for `df` to report. A disk can also carry an existing filesystem that is currently unmounted. I would [match the NVMe serial](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html), inspect partitions and [check for an existing filesystem](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html) before deciding whether to mount it or initialize it. Formatting the wrong device could destroy its data.

This checkpoint verifies the AWS attachment and Terraform state. Linux discovery of the new disk, application writes, recovery and expansion are still pending.
