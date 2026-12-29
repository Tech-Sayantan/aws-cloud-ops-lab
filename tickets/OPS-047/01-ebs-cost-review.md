# OPS-047 · Is an unattached EBS volume safe to remove?

[Ticket 48](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/48) · Checkpoint 1 · Mumbai

The operations team needs a defensible recommendation for a staging disk that is still costing money. The most important question is who can confirm why the disk exists and how long the data must be retained.

## What we observed

The learner ran three tests against one disposable volume. For review we ran the learner's local Python handler against AWS and separately inspected the volume metadata. The current result was one encrypted, unattached 1 GiB gp3 volume assigned to `inventory-team`, marked for retention. The correct action was **HOLD**. We left the disk in place.

| Test | Expected recommendation | Why |
| --- | --- | --- |
| Missing owner | `FIND_OWNER` | Identify the team before proposing a change. |
| Owner assigned | `ASK_OWNER` | Ask about the next use, backups and retention obligations. |
| Retention hold | `HOLD` | Keep the volume even if the ownership tag is missing. |

The learner observed all three outcomes. The independent live read verified the final hold. An isolated test of the same file reproduced all three outcomes across two simulated API pages. It also checked absent tags and a hold with extra spaces and mixed case.

## Follow the Python

1. The EC2 client queries Mumbai. All three filters must match. They select the lab tag, gp3 type and available status. An empty result describes only this scope.
2. The paginator fetches more pages when necessary. A volume near the end of the inventory deserves the same checks as the first.
3. The assessment function turns the tag list into a dictionary. It strips whitespace and checks retention before assigning an owner action.
4. The monthly estimate multiplies provisioned size by the lab's Mumbai single-AZ gp3 storage rate. Decimal arithmetic keeps the estimate predictable. Converting the amount to a string makes it JSON-compatible.
5. The function returns a count and rows after the last page succeeds. An AWS error interrupts the scan. This distinction matters when the result drives another action.

## What would you tell an interviewer?

**A 500 GiB volume contains 20 GiB of files. What gets billed?** The provisioned storage component is based on all 500 GiB for the time the volume exists. Extra provisioned performance and snapshots can incur separate charges. The lab's 1 GiB estimate of USD 0.0912 per month is a storage-only list-price estimate. A disk on hold contributes no approved savings.

**The disk is 90 days old. Is it idle for 90 days?** The creation timestamp says when the volume was provisioned. A team could have detached it this morning. Check attachment and detachment events for that volume in CloudTrail, including later reattachments. If the available records do not cover the period, report the duration as unknown.

**Why fail on an authorization error?** Imagine page one succeeds and page two is denied. Returning page one as the complete report would understate the inventory. Our simulated second-page `UnauthorizedOperation` propagated to the caller. A successful scan with zero matches is valid. A failed scan means the result is unknown.

**Do API filters enforce permission boundaries?** The lab tags narrow this query. An identity with broad describe permissions can make another query with different filters. Review the IAM role separately.

## Evidence boundary

No volumes were modified by the reviewer. Lambda deployment, SNS delivery and scheduling require separate evidence. This exercise covered storage discovery. It does not establish that compute is underutilized or that any candidate has been approved for deletion.

[DescribeVolumes paginator](https://docs.aws.amazon.com/boto3/latest/reference/services/ec2/paginator/DescribeVolumes.html) · [EBS pricing](https://aws.amazon.com/ebs/pricing/) · [Lambda error metrics](https://docs.aws.amazon.com/lambda/latest/dg/monitoring-metrics-types.html)
