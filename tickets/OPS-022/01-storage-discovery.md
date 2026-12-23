# OPS-022 · Which disk would you expand?

[Change request #23](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/23) · [Session Manager access](../OPS-015/06-session-recovery.md)

The inventory team reports 95% utilization on `/data/inventory` and asks for 1 GiB to become 2 GiB. This is the exercise scenario. The first task on the actual lab server was to prove what storage existed.

**Decision — leave the OS disk alone.** We found one attached 8 GiB gp3 root volume in Mumbai. Its Linux filesystem was 20% used. The output showed no separate application disk or mount for `/data/inventory`. A directory by that name might still exist. The application disk has to be set up before we can reproduce the incident.

## Follow one file from Linux to EBS

Imagine writing a file under `/`. Linux finds the filesystem serving the path, then sends the data to its underlying block device. Here is the actual chain for the root mount.

| Layer | Observation | Why it matters |
| --- | --- | --- |
| Mount point | `/` | The path where Linux exposes the root filesystem. |
| Filesystem | XFS, 8.0G total, 1.6G used, 6.4G available | This is where the 20% usage reading came from. |
| Partition | `/dev/nvme0n1p1` | The section of the disk that contains the root filesystem. |
| Disk | `/dev/nvme0n1` | One whole disk. Each indented `part` row belongs to it. |
| EBS volume | 8 GiB gp3, attached as `/dev/xvda` in EC2 | The NVMe serial matched the root volume ID after removing its hyphen. |

The 1 MiB `p127` partition had no mount shown. The 10 MiB `p128` partition was mounted as VFAT at `/boot/efi`. The two 8G labels reflect rounding and a parent disk containing its partition. Adding the two numbers would count the same storage twice. The `tmpfs` rows also do not represent additional EBS volumes.

## Reproduce the investigation

In **EC2 → Instances → Storage**, check the root device and attached volumes. Select the root volume to inspect its type, size and Availability Zone. In the **Mac terminal**, a read-only AWS CLI comparison is available with the existing profile.

```bash
aws ec2 describe-instances --profile sandbox --region ap-south-1 \
  --filters 'Name=tag:Lab,Values=OPS-015' 'Name=tag:Name,Values=northstar-ops015-01' \
            'Name=instance-state-name,Values=running' \
  --query 'Reservations[].Instances[].{Root:RootDeviceName,Zone:Placement.AvailabilityZone,Disks:BlockDeviceMappings[].{Device:DeviceName,ID:Ebs.VolumeId}}' \
  --output json
```

Inside **Session Manager**, read each view for a different purpose.

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,SERIAL
df -hT
findmnt /
```

- `lsblk` shows the disk hierarchy even for a disk with no filesystem.
- `df -hT` reports usage of mounted filesystems. It cannot tell you how large an unmounted disk is.
- `findmnt /` confirmed which partition supplied the root filesystem. The `rw` option means read/write.

On this Nitro instance the EC2 attachment name differed from the Linux device name. [Match the EBS ID to the NVMe serial](https://docs.aws.amazon.com/ebs/latest/userguide/identify-nvme-ebs-device.html) each time. NVMe numbering can change.

## Interview practice

**The application team says a directory is 95% full. What do you check before changing EBS?**

I confirm the host and the exact path. For an existing directory, `findmnt --target /data/inventory` shows the filesystem that serves it, even if the mount is further up the tree. `findmnt --mountpoint /data/inventory` checks for a mount at that exact path. I compare usage and the device serial to the requested volume. If an expected mount is missing, I check the mount configuration and any files written to the underlying directory before mounting over it. Otherwise I could hide existing data and expand the wrong disk.

**What if the AWS volume gets larger but the application still has the same free space?**

The EBS device, a partition if present, and the filesystem each have their own size. Compare them in that order before growing anything. The root being XFS tells us nothing about a future application's filesystem. [AWS filesystem expansion guide](https://docs.aws.amazon.com/ebs/latest/userguide/recognize-expanded-volume-linux.html)

This checkpoint covers discovery only. It made no storage changes.
