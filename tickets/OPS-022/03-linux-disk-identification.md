# OPS-022 · Match the Linux disk to the EBS volume

[Ticket #23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [Previous checkpoint](02-volume-attachment.md)

**Decision.** The lab's inventory volume appeared as `/dev/nvme1n1` in this session. The serial matched the complete EBS volume ID in Terraform state after removing the hyphen. EC2 confirmed that the volume was attached to the intended instance, encrypted, 1 GiB, gp3 and created without a snapshot. The operating system occupies the other disk.

| Evidence | Root volume | Inventory volume |
| --- | --- | --- |
| EC2 device mapping | `/dev/xvda` | `/dev/sdf` |
| Linux disk in this session | `/dev/nvme0n1`, 8 GiB | `/dev/nvme1n1`, 1 GiB |
| Partitions in `lsblk` | Root, BIOS boot and EFI | None shown |
| Filesystem evidence | XFS on partition 1 at `/` | Empty filesystem field in `lsblk`, no entry in `blkid` |
| Current mount | The root filesystem was 20% used | No mount at `/data/inventory` |

The exercise's 95% utilization is still a scenario to reproduce. The root volume is excluded from the expansion.

## How to make the identification yourself

On the Mac, read the volume ID privately from Terraform state.

```bash
cd ~/Developer/projects/aws-cloud-ops-lab/terraform/ops-022-inventory
terraform output -raw inventory_volume_id
echo
```

In Session Manager, inspect the operating system.

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,SERIAL
sudo blkid
df -hT
findmnt --mountpoint /data/inventory
```

1. Compare the full serial with the volume ID after removing the hyphen. A size match alone can select the wrong disk. [AWS explains NVMe naming and serial numbers](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html).
2. Read the indented rows under each disk. The 1 GiB device had no child partition. On the 8 GiB device the BIOS boot label explained the small unmounted partition.
3. Compare the filesystem and mount columns. The empty result from the last command means the requested path was not an active mount point. It says nothing about files that might already exist in the directory.

## How I would explain this in an interview

**The AWS console says in-use. Why is the disk missing from df?**

I would first look for the disk in `lsblk`. An attachment gives Linux a block device. A mounted filesystem is what `df` reports. A fresh disk may need a filesystem. A restored volume might already contain one and only need mounting. I would verify the volume's origin, identity, partition layout, signatures and mount status before making any change. A missing `blkid` entry alone cannot prove that a disk contains no valuable data.

**Why do we need two IDs?** The EBS ID identifies a storage volume. The filesystem UUID identifies a filesystem and can be used for persistent mounting even when the device name changes. [AWS volume preparation guide](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html)

This checkpoint ends at identification. Formatting, mounting, persistence and application writes are pending.
