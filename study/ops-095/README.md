# Transit Gateway · The repository saw the connection. Why did Prod time out?

[Course index](../../README.md) · [OPS-095 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/97) · [Compare with PrivateLink](../ops-094/README.md)

[Network map](#1-draw-the-three-networks) · [Route tables](#2-separate-the-decisions-that-often-get-mixed-up) · [Packet walk](#3-follow-a-failing-packet-in-both-directions) · [Run the code](#4-see-the-decision-in-code) · [Console and CLI](#5-where-would-you-check-in-aws) · [Safe repair](#6-fix-the-narrowest-confirmed-problem) · [Interview](#7-rehearse-the-interview)

Northstar starts a new production server. It needs a package from a private repository before it can serve customers. Installation hangs. Dev can still download the same package. A teammate points to three green Transit Gateway attachments and says the network is fine.

Imagine you're on call. You have two responsibilities. Restore the download and **keep Dev and Prod isolated**. A quick change that lets every network reach every other network fails the second requirement.

This is a study case with simulated AWS evidence. A small Python model lets you check the reasoning offline. Reading the walkthrough is enough. No account, deployment or paid exercise is required.

## 1. Draw the three networks

A VPC is a private network in AWS. Each has an address range, called its CIDR block. Our three ranges don't overlap. Each example address identifies one host inside its range.

| VPC | Address range | Host we'll follow | Job |
| --- | --- | --- | --- |
| Dev | `10.10.0.0/16` | `10.10.7.11` | Development client |
| Prod | `10.20.0.0/16` | `10.20.7.11` | Production client |
| Shared | `10.30.0.0/16` | `10.30.4.50` | Package repository on TCP 443 |

An AWS Transit Gateway (TGW) is a Regional router. Each VPC connects to it through a **VPC attachment**. Think of the attachment as the point where that network hands a packet to the router. Knowing where a packet entered helps decide where it may go next.

```text
Dev   ── Dev attachment ──┐
                          ├── Transit Gateway ── Shared attachment ── Repository
Prod  ── Prod attachment ─┘
```

For a VPC attachment, AWS creates a network interface in one selected subnet per enabled Availability Zone. For a client to send traffic to the TGW, the attachment needs a subnet in the client's zone. If just one zone is failing, check that detail before editing a route. [AWS explains how attachment subnets work](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-vpc-attachments.html).

For each network decision, ask two simple questions. **Which table is making this decision? Which IP address is the destination right now?** The answers change when the server replies.

## 2. Separate the decisions that often get mixed up

Start with the **VPC subnet route table**. A production client wants `10.30.4.50`. Its subnet needs a rule for the Shared range targeting the TGW. Otherwise the packet never makes it to the router. These are the relevant **nonlocal** routes in our example.

| Workload subnet | Send these destinations to the TGW |
| --- | --- |
| Dev | `10.30.0.0/16` |
| Prod | `10.30.0.0/16` |
| Shared | `10.10.0.0/16` and `10.20.0.0/16` |

There are no default or alternate paths between Dev and Prod here. The attachment subnets use their VPC's local route to reach the destination host. We assume no inspection appliance or address translation.

Now the packet enters the TGW. Two operations give it a path.

- **Association** answers “Which TGW table should I read for a packet entering through this attachment?” An attachment can be associated with one TGW route table at a time.
- **Propagation** answers “Which tables should learn how to reach this attachment's network?” A VPC attachment can advertise its VPC CIDRs into several TGW route tables. This does not edit the workload subnet's route table.

Here is the complete intended TGW design. `Apps` and `Return` are names chosen for the case. They have no special AWS behavior.

| TGW table | Associated attachments | Propagated destinations and next attachments |
| --- | --- | --- |
| Apps | Dev and Prod | `10.30.0.0/16` → Shared |
| Return | Shared | `10.10.0.0/16` → Dev, `10.20.0.0/16` → Prod |

Read the Prod row mentally. **Prod uses Apps when it sends a packet. Prod advertises its own address range into Return so Shared can answer it.** The two operations serve different directions. [AWS routing and propagation rules](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) describe how these tables are selected.

The Apps table deliberately has no path to the other application VPC. Even if someone adds an accidental Dev subnet route to Prod via the TGW, the Apps table still has no matching destination. Check for automatic associations, propagation and broad routes before assuming this isolation exists in a real account.

One more subtlety. A route to Prod also gives Shared a path for a **new** connection to Prod. The name Return cannot enforce “replies only.” Use security groups and any required firewall policies to restrict who may start connections.

## 3. Follow a failing packet in both directions

The healthy exchange starts with TCP. Only after that can the client check the TLS certificate and ask for the package over HTTPS.

1. The Prod client looks up the repository name and gets `10.30.4.50`. DNS has done its job.
2. Prod sends a TCP SYN, the initial connection request. Its subnet chooses the TGW for `10.30.0.0/16`.
3. The packet enters on the Prod attachment. Apps selects Shared. The local route delivers it to the repository. A simulated packet capture sees the SYN.
4. The repository sends a SYN-ACK back to **`10.20.7.11`**. The Shared subnet chooses the TGW. The packet now enters on the **Shared** attachment, so the TGW reads **Return**.
5. The Prod client retries the SYN. It never receives that SYN-ACK. Look for the winning route in Return.

The network change added the second entry below.

| Destination in Return | Type | State | Effect |
| --- | --- | --- | --- |
| `10.20.0.0/16` | Propagated | Active | Forward to Prod |
| `10.20.7.0/24` | Static | Blackhole | Drop matching packets |

Both ranges contain the Prod client's IP. The **longest matching prefix** wins. Here `/16` covers all addresses starting with `10.20` and `/24` narrows that range to those starting with `10.20.7`. The router selects the more specific `/24`, then drops the packet. It never retries the broader `/16`.

This is why a green attachment and an active Prod route can coexist with a timeout. You need the decision for the **exact address**. A second client at `10.20.8.11` could still work. If two candidates have the same prefix, AWS's [route evaluation order](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html) gives a static route priority over a propagated VPC route.

## 4. See the decision in code

The [offline model](route_walk.py) uses Python's standard library. To try it, run these from the repository root.

```bash
cd study/ops-095
python3 -B route_walk.py
python3 -B -m unittest -v test_route_walk
```

Here is the heart of the `lookup` function. It collects the matching routes, handles the empty case and chooses the most specific prefix.

```python
matches = [p for p in table if ip_address(address) in ip_network(p)]
if not matches:
    return "no matching route", None
winner = max(matches, key=lambda p: ip_network(p).prefixlen)
return winner, table[winner]
```

- `ip_address` and `ip_network` let Python test actual IP membership. Comparing characters in strings would give the wrong answer for many subnet sizes.
- An empty list means the table has no route. A blackhole is different. There **is** a matching prefix, but its target in this model is `None`.
- `max` compares prefix lengths. The winning key is `10.20.7.0/24`. Looking up that key gives the drop decision.
- `leg` checks the sending subnet and picks `ASSOCIATED[source]`. Then `check` swaps the two ends for the reply. This is why the script can say exactly which direction failed.

One line of expected output tells the story.

```text
Prod -> Shared: DROP on reply (Return table -> 10.20.7.0/24 blackhole)
```

| Path | Before | Fault | Restored |
| --- | --- | --- | --- |
| Dev → Shared | Routed | Routed | Routed |
| Prod → Shared | Routed | Reply dropped | Routed |
| Dev → Prod | Blocked | Blocked | Blocked |
| Prod → Dev | Blocked | Blocked | Blocked |

The [tests](test_route_walk.py) also check the neighboring subnet and an accidental extra VPC route. The model assumes one effective entry per prefix. It skips AWS control-plane updates, zone health, security groups, network ACLs, DNS, TLS and application behavior. “Routed” means the modeled paths exist in both directions. A customer still needs a working server.

## 5. Where would you check in AWS?

These are optional, **read-only** references for an existing authorized environment. The example uses the `sandbox` profile and Mumbai. If the attachment list is empty, stop there. Nothing needs creating for this case.

| Console in Amazon VPC | Evidence to compare |
| --- | --- |
| Subnets → select the actual workload subnet → Route table | Check the matching destination and TGW target on both sides. A subnet with no explicit association uses the VPC's main table. |
| Transit Gateway Attachments | Match each VPC ID to its attachment and enabled zones. |
| [Transit Gateway Route Tables](https://docs.aws.amazon.com/vpc/latest/tgw/view-tgw-route-tables.html) → Associations | Read the table used on entry from Shared. |
| Same table → Propagations and Routes | Confirm Prod advertises into it. Search for all prefixes covering the exact client IP. Compare type, state and target. |

```bash
export AWS_PROFILE=sandbox AWS_REGION=ap-south-1 AWS_PAGER=""
aws sts get-caller-identity --query Arn --output text

aws ec2 describe-transit-gateway-attachments \
  --filters Name=resource-type,Values=vpc \
  --query 'TransitGatewayAttachments[].{VPC:ResourceId,Attachment:TransitGatewayAttachmentId,State:State,Table:Association.TransitGatewayRouteTableId}' \
  --output table
```

Match the Shared VPC to its TGW table ID. The next block prompts for the VPC ID and that table ID. In the first result, match the repository's subnet to the VPC route table associations, falling back to the main table. Then inspect TGW propagation and routes. The [supernet search](https://docs.aws.amazon.com/cli/latest/reference/ec2/search-transit-gateway-routes.html) looks for routes enclosing the Prod client's address. Review all results before deciding which one wins.

```bash
printf 'Shared VPC ID: '
read -r shared_vpc
aws ec2 describe-route-tables --filters "Name=vpc-id,Values=$shared_vpc" \
  --query 'RouteTables[].{Table:RouteTableId,Associations:Associations,Routes:Routes}'

printf 'TGW table ID associated with Shared: '
read -r return_table
aws ec2 get-transit-gateway-route-table-propagations \
  --transit-gateway-route-table-id "$return_table" --output table

aws ec2 search-transit-gateway-routes \
  --transit-gateway-route-table-id "$return_table" \
  --filters Name=route-search.supernet-of-match,Values=10.20.7.11/32 \
  --query 'Routes[].{CIDR:DestinationCidrBlock,Type:Type,State:State,Target:TransitGatewayAttachments[0].ResourceId}' \
  --output table
```

To check the other direction use the Apps table and `10.30.4.50/32`. If both routes work on paper, follow real packet evidence, security groups, stateless ACLs in both directions and the listener. A timeout alone cannot name the failing component.

## 6. Fix the narrowest confirmed problem

A blackhole may be deliberate quarantine. Compare the change with the security policy first. In this story the route owner confirms that the `/24` was accidental. Verify the underlying `/16` points to the intended Prod attachment. Revert only the erroneous blackhole in Terraform and review a plan affecting only that entry. Avoid turning on propagation between every VPC.

Check all four paths again. From Dev and Prod use fresh connections, download the expected package over HTTPS and verify its signature. For the two forbidden paths, check route evidence as well as failed connections to known working test listeners. Otherwise a stopped process could look like successful isolation. Verify a clean Terraform plan afterward.

If segmentation weakens, stop the rollout and restore the saved restrictive configuration through the reviewed workflow. Escalate the Prod outage while maintaining the security boundary. [TGW pricing](https://aws.amazon.com/transit-gateway/pricing/) includes attachment hours and traffic processing, which is why the exercise uses an offline model.

## 7. Rehearse the interview

**How do you know whether to check association or propagation?** “I use the incoming attachment to find the associated table. Then I check whether that table learned the destination from the right attachment and whether a more specific route overrides it.”

**Why didn't adding another route in the Prod subnet help?** “The repository already saw Prod's SYN. The reply used a different subnet and TGW table. The bad decision happened on the return through Shared.”

**Why would only newly launched servers fail?** “I'd compare their private IPs, subnets and zones with a working host. An affected subnet can have a more specific blackhole, a different route table or no TGW attachment subnet in that zone.”

**Would you pick TGW for a partner who only needs one HTTPS service?** “I'd evaluate [PrivateLink](../ops-094/README.md) first. A partner consuming one service may have no reason to route to my VPC's other addresses. TGW fits this example because multiple networks need centrally controlled routing.”

**What changes if an office network joins through VPN or Direct Connect?** “I would include the VPN attachment or Direct Connect gateway attachment in the direction-by-direction trace. I'd check what office prefixes we learned, what the office learned back and which TGW tables may see each network. I'd also check for overlapping address ranges and test the intended backup path.”

**Final self-check.** Suppose the same blackhole is placed only in Apps. Would the example Prod download still fail for this reason?

<details>
<summary>Reveal the reasoning</summary>

No. The first packet enters Apps looking for `10.30.4.50`. The blackhole covers `10.20.7.0/24`, so it does not match. The reply is destined for `10.20.7.11` but uses Return, where we removed the blackhole. Always pair the incoming attachment with the destination at that moment.

</details>
