# OPS-077 · Regional disaster recovery · Can customers place orders safely again?

[Course index](../../README.md) · [OPS-077 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/78) · [Quick revision](../../interview/network.md#ops-077) · [Worked example](#6-replay-the-decision-minute-by-minute) · [Interview practice](#8-interview-practice)

At 10:00 UTC, Northstar customers stop being able to place orders. At 10:06 a teammate shares a green health check from the recovery Region. The homepage opens. The incident lead asks whether to send everyone there.

Before you answer, imagine you placed an order at 09:59. Would the recovery site have your order? Can it give you the correct receipt? If you press **Buy** again, could two systems charge you?

This is a simulated disaster recovery rehearsal. You can work through the decisions and run the Python exercise without creating infrastructure, promoting a database or changing DNS.

## 1. Define what recovery means to the customer

Our service has one agreed test. Through the normal public hostname, create a synthetic order, read it back, retrieve its receipt and verify the two belong together. Use a controlled test account with no actual payment. A static page can work while the database rejects every insert.

Two [recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/disaster-recovery-dr-objectives.html) guide the incident lead.

| Business question | Target for this exercise | How we measure it |
| --- | --- | --- |
| How long can orders be unavailable? | Recovery time objective (RTO) of 60 minutes | From the interruption until the first verified end-to-end customer success |
| How far back can recovered data fall? | Recovery point objective (RPO) of 15 minutes | From the last verified consistent data point up to the interruption |

At 10:00 we can already calculate two useful times. The service deadline is **11:00**. The oldest acceptable recovery point is **09:45**. A site that works at 10:20 with data only through 09:10 misses the data objective. A site that preserves every order but recovers at 11:20 misses the time objective. Meeting one says little about the other.

## 2. Understand the standby before moving traffic

Northstar uses a **warm standby**. The recovery Region already has a smaller running application and replicated data. We need to check capacity and give that application permission to handle live work during a failover.

```text
                   orders.northstar.example
                         Route 53
                            |
               primary ALB and application
                 /                    \
      RDS order database          S3 receipts + KMS
       primary writer              source bucket
             |                           |
      async replication           async replication
             v                           v
      RDS read replica            S3 replica bucket
                 \                    /
               standby application and ALB
                  writes initially off
```

The **Application Load Balancer** sends requests to healthy application targets. **RDS** stores the order row. **S3** stores a receipt for that order. **KMS** controls access to the encryption keys. Each dependency can fail independently.

An [RDS read replica](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.html) receives changes asynchronously. An order can commit on the primary while its copy is still traveling. [Promoting the replica](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.Promote.html) makes it an independent database capable of writes. The old primary does not automatically become its follower. This matters when the original Region returns.

[S3 replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html) also operates asynchronously and has its own progress. The database might know about order 82 while the replica bucket still lacks receipt 82. For [KMS-encrypted replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html), check the replication rule, destination key and permissions. The copying role and the application reading receipts have different jobs. A successful copy does not prove the application can decrypt it.

## 3. Find the last point you can defend

Assume a separate, durable source record lists every synthetic order acknowledged before the interruption. For each entry we know its order ID, time and expected receipt content. We had already verified everything through 09:47. Here is the rest of the rehearsal record in UTC.

| Commit time | Order | Row in standby | Matching receipt readable | Verified through |
| --- | --- | --- | --- | --- |
| 09:48 | 81 | Yes | Yes | 09:48 |
| 09:50 | 82 | Yes | No | 09:48 |
| 09:53 | 83 | Yes | Yes | 09:48 |
| 09:59 | 84 | No | No | 09:48 |

Why stop at 09:48 when order 83 looks good? Saying “complete through 09:53” would promise that every earlier acknowledged order was recoverable too. We know receipt 82 is missing. The first gap breaks that promise.

The potential exposure is **10:00 minus 09:48, or 12 minutes**. That fits the 15-minute objective. It doesn't tell us exactly how many orders were lost. The business owner must review every affected transaction, including incomplete receipts, retries and payment records. If the source list were incomplete or unavailable, record the uncertainty and escalate. A few successful samples wouldn't establish a reliable recovery point.

## 4. Check the evidence in AWS

These are optional read-only examples for an authorized rehearsal account. Assume Mumbai is primary and Singapore is the recovery Region. Supply the actual recovery database identifier and bucket name when prompted. The order key is synthetic.

```bash
printf 'Recovery DB instance identifier: '
read -r replica
printf 'Recovery receipt bucket: '
read -r receipts

aws rds describe-db-instances --profile sandbox --region ap-southeast-1 \
  --db-instance-identifier "$replica" \
  --query 'DBInstances[0].{State:DBInstanceStatus,Source:ReadReplicaSourceDBInstanceIdentifier,Host:Endpoint.Address}'

aws s3api head-object --profile sandbox --region ap-southeast-1 \
  --bucket "$receipts" --key rehearsal/81.pdf \
  --query '{Version:VersionId,Replication:ReplicationStatus,Bytes:ContentLength,Encryption:ServerSideEncryption}'
```

In **RDS → Databases**, compare the replica relationship, status and endpoint. Open **Monitoring** and review [ReplicaLag](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReadRepl.Monitoring.html) with its timestamp. The CLI call above reads configuration. Lag comes from CloudWatch. A low value last reported before a network interruption tells you about that earlier moment. Check the actual rows as well.

In **S3**, select the destination object and inspect its properties. A [replication status](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-status.html) of `REPLICA` identifies a copy. `head-object` fetches metadata. For a real acceptance check, have the recovery application read the expected receipt, match its content to the order and confirm access under its own role. An administrator seeing a filename in the console proves much less.

Also check the destination secret and database host. A [replicated secret](https://docs.aws.amazon.com/secretsmanager/latest/userguide/replicate-secrets.html) can still contain the original Region's endpoint. Verify the application's effective configuration without printing passwords. Review the Terraform definitions for both Regions, including capacity, network access, key references and DNS. Hold unrelated automated infrastructure changes during the transition.

## 5. Decide who is allowed to write

Imagine the old Region has lost contact with your monitoring system, yet its local background workers can still process orders. If the recovery Region begins writing too, you have two independent histories. This is often called **split brain**.

**Fencing** means enforcing that the previous system can no longer accept writes. Moving DNS alone cannot enforce this. Clients may retain an old address, existing connections can remain open and queue workers may never use public DNS.

In this rehearsal, the database owner can still reach the old database through a separate management path. The team pauses producers, workers and scheduled jobs, removes application write access and drains or terminates remaining writer sessions. It checks for other write identities, verifies rejected test writes on the old path and confirms the restriction survives reconnection. The incident lead records that evidence before promotion.

What if the Region is completely unreachable? A timeout cannot prove the old writer has stopped. You would need a prearranged independent mechanism that enforces exclusive writes, such as a time-limited right to write that all writers must renew and that fails closed. Without evidence of exclusion, hold new writes and escalate the risk. A missed availability objective is possible. Silently accepting conflicting orders makes recovery harder.

## 6. Replay the decision minute by minute

| Simulated UTC | Owner and decision |
| --- | --- |
| 10:00 | Monitoring records the first failed order. Start the recovery clock. |
| 10:06 | The standby homepage opens. The application owner checks capacity, certificates and dependencies. |
| 10:12 | The primary repair estimate exceeds the deadline. The incident lead authorizes the recovery procedure. |
| 10:20 | Data owners confirm 09:48, document gaps and obtain business acceptance. The old writer is fenced. |
| 10:29 | The database owner completes promotion. The app team checks the new endpoint, credentials, receipt access and one controlled write. |
| 10:35 | The network owner changes the approved Route 53 routing decision. Only the recovery Region may write. |
| 10:43 | An external check through the customer hostname creates an order, reads it back and verifies its receipt. |

[Route 53 failover routing](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-failover-types.html) can direct DNS answers based on health. Coordinate readiness with the write decision. A simple homepage check could switch traffic prematurely. In **Route 53 → Hosted zones**, review record targets and health checks. Test through several resolvers and watch traffic at both load balancers. [DNS caching and TTL](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resource-record-sets-values-failover.html) help explain why a record update and customer recovery happen at different times.

From the repository root, run [demo.py](demo.py) and its [tests](test_demo.py) with Python 3.9 or later.

```bash
cd study/ops-077
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

```text
Last verified through 09:48 UTC
HOLD - previous writer still unconfirmed
OPEN - no successful public order and receipt check
Recovery 43 min (RTO met), exposure 12 min (RPO met)
```

`last_verified` starts from the known baseline and walks the ordered checks. It stops at the first gap. `assess` takes the evidence of fencing as an input. It cannot enforce fencing itself. `None` means the public check hasn't succeeded. Once there is a time, the function subtracts UTC timestamps and compares actual durations against the targets. The tests include a one-second miss so rounding cannot silently turn a failure into a pass.

## 7. Plan the return before declaring victory

**Before promotion**, if prerequisites fail, pause the change. Resume the original system only after its health and sole ownership are confirmed. **After promotion**, keep track of every write accepted in recovery. Reversing a DNS change could route customers to stale data.

For **failback**, the incident lead schedules a controlled return. Keep recovery authoritative while the data team rebuilds the original database from the current writer and establishes synchronization in the return direction. Reconcile the missing receipt and order against the source record, payment history and retry identifiers. Copy receipts created during recovery and verify decryption in the original Region. Prove that each order exists once with the right receipt.

Pause writes briefly, finish synchronization and compare the final records. If a gap remains, keep the original Region fenced and resume only the recovery writer. Once verified, fence the recovery writer, transfer ownership once, switch traffic and repeat the public order test. Reestablish replication and monitoring for the next incident.

The simulated run meets both objectives. The missing 09:50 receipt, 09:59 order, capacity under real load and actual failback duration remain open items. This exercise provides a plan for investigating them. It makes no claim of a live regional recovery.

## 8. Interview practice

**“Would you promote immediately if the primary stopped responding?”**

“I'd check the repair estimate against the deadline and prepare recovery in parallel. Before promotion I'd confirm the data point, decision owner and evidence the old writer cannot continue.”

**“Replica lag was zero. Why check S3?”**

“The database and receipt bucket replicate independently. I'd match acknowledged orders to readable receipts and check the timestamp of the lag metric. An old zero can look reassuring during a monitoring outage.”

**“What stopped your recovery clock?”**

“At 10:43 the normal customer hostname accepted an order and returned its matching receipt. The earlier homepage success and DNS switch were intermediate checks. Recovery took 43 minutes.”

**“Does a 12-minute exposure mean customers lost 12 minutes of orders?”**

“No. We verified completeness through 09:48. Some later records survived. I'd reconcile the uncertain window order by order and use the original request identifiers to avoid duplicating payments.”

**“The primary is back. Why delay switching back?”**

“Orders placed during recovery may exist only in the recovery Region. I'd sync them back, verify receipts, pause writes for the final comparison and transfer write ownership once. A stale primary stays isolated.”

**Self-check.** Suppose the public workflow succeeds at 10:35 but the last trustworthy point is 09:38. The service took 35 minutes to return. The data exposure is 22 minutes. Explain to the business owner which objective failed and why a fast DNS change cannot repair it.
