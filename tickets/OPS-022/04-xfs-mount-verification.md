# OPS-022 · Is the inventory filesystem mounted on the right disk?

[Ticket #23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [Disk identification](03-linux-disk-identification.md) · [Terraform](../../terraform/ops-022-inventory/main.tf)

**Result.** The inventory directory is served by the intended 1 GiB EBS volume. The filesystem is XFS, mounted read/write on the whole device. The mount configuration passed validation. The system had last booted before the configuration changed, so a successful automatic mount at boot is still unproven.

## What we verified

We used Boto3 to confirm the EC2 attachment and Systems Manager Run Command to run read-only checks inside the same Amazon Linux 2023 instance.

| Question | Evidence |
| --- | --- |
| Is this the correct disk? | Its NVMe serial matched the tagged gp3 volume in EC2 and Terraform. The mount's device number matched the disk. |
| Which storage layout did we choose? | XFS sits directly on `/dev/nvme1n1` in this session. There is no partition or LVM layer on the inventory disk. |
| What does Linux report? | `/data/inventory` was mounted read/write. `df -hT` showed 960M total, 40M used, 921M available and 5% utilization. The directory had no entries. |
| Is root separate? | `/dev/nvme0n1p1` still served `/` at 20% usage. |
| Can the mount be located at boot? | One entry for the target in `/etc/fstab` referenced the correct filesystem UUID with `xfs defaults,nofail 0 0`. The backup was present. The other nonblank lines matched the backup. |
| Did systemd pick it up? | `data-inventory.mount` was generated from `/etc/fstab`, active and mounted. No daemon reload was pending. `findmnt --verify` reported no errors or warnings. |

A directory can exist even if its intended disk is missing. Prove the mount before an application writes into it. With `nofail`, boot can continue if the device is unavailable, so an application that depends on the volume still needs a mount check.

## Repeat the read-only checks inside Session Manager

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt --mountpoint /data/inventory -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT /data/inventory /
sudo findmnt --verify
systemctl show data-inventory.mount -p ActiveState -p SubState -p SourcePath
sudo xfs_info /data/inventory
```

The exact mount check matters. If it returns nothing, `df /data/inventory` might be reporting the parent filesystem. Check the source before interpreting the percentage.

## Where did the other 64 MiB go?

One GiB is 1,024 MiB. On this disk, `xfs_info` showed 262,144 data blocks and an internal log of 16,384 blocks. The block size was 4,096 bytes. Multiplying the log's block count by the block size gives 64 MiB. XFS uses the log for crash recovery. [The Linux XFS implementation](https://github.com/torvalds/linux/blob/v6.1/fs/xfs/xfs_super.c#L778-L782) subtracts internal log blocks from the total shown to filesystem tools.

That leaves 960 MiB for the size reported by `df`. The 40M in the used column is already inside those 960 MiB. The human-readable columns are rounded separately.

## Interview practice

**The team grew a 100 GiB EBS disk to 200 GiB. Why would the application still see roughly 100 GiB?**

I identify the volume and the filesystem backing the application's path. I check the AWS modification status, compare the disk and partition sizes with `lsblk`, and check the actual mount with `findmnt` and `df -hT`. If the disk has grown and a partition or logical volume is still small, I investigate that layer first. If the filesystem is the remaining layer, I grow it using the tool for its type after verifying recovery options. For this whole-disk XFS layout the relevant command is `xfs_growfs` on the mounted path. Running `mkfs` could destroy the existing data.

**When would I investigate fstab?** If the expected filesystem disappeared after reboot, or the path points to the wrong device. The mount configuration determines which filesystem belongs at the path. Capacity is managed separately.

[AWS disk expansion procedure](https://docs.aws.amazon.com/ebs/latest/userguide/recognize-expanded-volume-linux.html) · [AWS persistent mount guidance](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-using-volumes.html)

We have not rebooted the server, written test data, created a snapshot or expanded the disk as part of these checks. The 95% alert is still a simulated request.
