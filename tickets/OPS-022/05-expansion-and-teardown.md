# OPS-022 · Prove the inventory backup works

[Storage incident](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [Mount checks](04-xfs-mount-verification.md) · [Terraform](../../terraform/ops-022-inventory/main.tf)

**Result on December 27, 2026.** We expanded a whole-disk XFS filesystem online. Under the same simulated workload, usage fell from 95% to 47%. We also recovered the sample CSV from a new volume and verified its SHA-256 checksum.

## How to diagnose the incident

Start with the path the application writes to. A missing mount can silently send those writes to the operating system disk.

```bash
findmnt --mountpoint /data/inventory
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,SERIAL
df -hT /data/inventory /
```

The exact mount check must succeed before interpreting the percentage. Match the NVMe serial to the EBS ID without its hyphen. On this host, the inventory filesystem occupied a whole disk. The 8 GiB root disk was separate.

The December 27 boot picked up the UUID entry in `/etc/fstab`. The sample file was created after that boot, so our proof of file integrity comes from the expansion and recovery checks.

| Observation | EBS capacity | XFS total shown by df | Usage |
| --- | ---: | ---: | ---: |
| Temporary test file simulates the alert | 1 GiB | 960 MiB | 95% |
| Terraform expanded the disk | 2 GiB | 960 MiB | 95% |
| XFS expanded with the test file still present | 2 GiB | 2.0 GiB | 47% |
| Test file removed | 2 GiB | 2.0 GiB | 3% |

## Why the first change did not clear the alert

Terraform gave the block device more space. XFS still used its former layout. The recovery snapshot was complete before the change. The saved Terraform plan showed one in-place update and no replacements.

To repeat the exercise on a new disposable host, update the local instance ID, start with `inventory_size_gib = 1`, then set it to `2` for the expansion. Keep that value until teardown. Review the plan before applying it.

For this particular layout, after confirming that Linux saw the larger device and the intended XFS mount was active, we grew the filesystem in place.

```bash
sudo xfs_growfs -d /data/inventory
df -hT /data/inventory
```

There was no intervening partition or logical volume to extend. Check those layers on other hosts. A test write and read succeeded, and the original CSV checksum stayed the same. For a production change, coordinate application writes, verify the recovery point and confirm the application can use the new capacity.

## How to prove recovery

The first snapshot captured the 1 GiB disk. Tan took a second snapshot after the clean unmount and restored it to a new 2 GiB volume in the instance's Availability Zone. The CLI name filter hid the restored disk because the copy had no Name tag. Searching by source snapshot ID found it.

The two data disks had the same capacity. We matched the restored disk by serial. For this cleanly unmounted XFS copy, we used a separate path with read-only access. The following example assumes the verified device path is in `RESTORED_DISK`.

```bash
sudo mkdir -p /mnt/recovery
sudo mount -t xfs -o ro,nouuid,norecovery "${RESTORED_DISK:?verify the restored device first}" /mnt/recovery
findmnt --mountpoint /mnt/recovery
sudo sha256sum /mnt/recovery/inventory.csv
```

The copy inherits the filesystem UUID. `nouuid` allows a duplicate XFS UUID and `norecovery` skips journal replay. A dirty snapshot needs a separate recovery procedure. Formatting the copy would destroy the data.

The CSV contained the three expected inventory rows. The recovered file matched the original SHA-256 digest. That tested file recovery from the second snapshot. The first snapshot was checked for completion only.

## Teardown and interview takeaway

After verifying the checksum, we unmounted and removed the restored copy. Terraform removed the original data attachment and disk. Its state was empty. Both snapshots were deleted. We terminated the host and verified the root disk, lab network, instance profiles and roles were gone.

**An interviewer asks why a successful backup job is insufficient.** A completed snapshot proves AWS finished capturing blocks. To demonstrate recovery, restore onto an isolated volume, verify its identity, inspect it safely, and compare representative data against a known-good source. For a database, also check application consistency and measure how long recovery takes.

[AWS expansion procedure](https://docs.aws.amazon.com/ebs/latest/userguide/recognize-expanded-volume-linux.html) · [NVMe device identity](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html) · [XFS mount options](https://man7.org/linux/man-pages/man5/xfs.5.html)
