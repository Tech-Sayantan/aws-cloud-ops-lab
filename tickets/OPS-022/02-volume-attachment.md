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

**Interview question — Why could an in-use volume be missing from `df`?**

AWS knows a disk is attached to an instance. Linux can see the disk in `lsblk` even when there is no mounted filesystem for `df` to report. A disk can also carry an existing filesystem that is currently unmounted. I would [match the NVMe serial](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html), inspect partitions and [check for an existing filesystem](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html) before deciding whether to mount it or initialize it. Formatting the wrong device could destroy its data.

This checkpoint verifies the AWS attachment and Terraform state. Linux discovery of the new disk, application writes, recovery and expansion are still pending.
