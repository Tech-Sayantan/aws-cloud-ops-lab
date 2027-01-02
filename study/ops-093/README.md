# OPS-093 · VPC peering and private DNS · The name resolves, but the package never arrives

[Course index](../../README.md) · [OPS-093 on GitHub](https://github.com/Tech-Sayantan/aws-cloud-ops-lab/issues/95) · [Quick revision](../../interview/network.md#ops-093) · [Worked example](#6-try-the-repair-and-test-your-diagnosis) · [Interview practice](#7-interview-practice)

A new inventory server boots. Its setup script tries to install `inventory-agent` and stalls. A teammate in Shared Services installs the same version immediately. The network team sends a screenshot showing the VPC peering connection is **Active**. Someone suggests giving the new server internet access so the release can continue.

Before changing anything, ask where the package actually lives. It's inside another private network. Can you draw what the server must send and what it must receive?

This is a simulated Northstar incident. All addresses, names and results are examples. The offline Python exercise needs no EC2 instances.

## 1. Read the failure from the new server's perspective

An EC2 **user data** script can run during the first boot to configure a machine. In this example, DNF is the Linux package manager. Before it can download an RPM package, it asks the repository for **metadata**, an index of available packages, versions and dependencies. Here it never gets that index.

```text
New EC2 server       10.10.1.8  in application subnet 10.10.1.0/24
Repository server    10.20.2.9  in services subnet    10.20.2.0/24
Private DNS name     packages.northstar.internal
Failure              Connection to port 443 timed out fetching repodata/repomd.xml
```

The two VPCs use separate address ranges, `10.10.0.0/16` and `10.20.0.0/16`. Each has its own local routing. **VPC peering** connects those networks so hosts can communicate using private addresses. An active peer tells us the connection has been established. We still need routing decisions and permissions on both ends.

The successful install in Shared Services is a useful comparison. That server can reach the repository inside its own VPC. It may also have a warm package cache. Neither observation proves that the path from the new subnet works.

## 2. Separate DNS, TCP, TLS and HTTP

Imagine you already have approved shell access to the affected EC2 instance. These Linux commands run there. Running them on your laptop would test your laptop's DNS and network path.

```bash
sudo tail -n 40 /var/log/cloud-init-output.log
getent ahostsv4 packages.northstar.internal
curl --verbose --fail --connect-timeout 5 --max-time 12 \
  --output /dev/null \
  https://packages.northstar.internal/rpm/repodata/repomd.xml
```

Read the bootstrap error locally and redact secrets before sharing logs. `getent` uses the machine's configured name lookup process, which can include `/etc/hosts`. `curl` asks for the actual metadata URL. `--verbose` shows where it got to, `--fail` makes HTTP errors visible through a failing exit status, and the timeouts bound the wait. Assume this private request goes directly to the repository. Check the verbose output for an unexpected proxy.

| Last useful observation | What has happened so far? | Next question |
| --- | --- | --- |
| Name cannot be resolved | We have no destination address | Which DNS resolver and private zone does this client use? |
| `Trying 10.20.2.9:443` followed by a connect timeout | An address was selected. No completed connection is visible | Did the first packet reach the repository? Could the reply get back? |
| `Connected` then a certificate error | TCP worked and TLS verification began | Does the certificate cover the name? Does this machine trust the issuing authority? |
| HTTP 404 | The HTTPS server responded | Is the repository base path right? Has metadata been published there? |
| HTTP 200 with real metadata | DNF's index is reachable | Are all dependencies present and package signatures valid? |

Our example stops at the second row. Disabling certificate verification would leave that timeout unchanged. We haven't reached certificate verification yet.

## 3. Why the DNS lookup can succeed

A Route 53 **private hosted zone** holds records visible within associated networks. Here the `northstar.internal` zone contains an A record mapping `packages` to `10.20.2.9`. The client asks its resolver for the address. It can get an answer while the repository machine is switched off.

In **Route 53 → Hosted zones**, inspect the record and VPC associations. In **VPC → Your VPCs**, check DNS resolution and DNS hostnames. In this design both attributes are enabled on the client VPC. See [private zone associations](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/hosted-zone-private-associate-vpcs.html) and [VPC DNS settings](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html).

There's a separate [DNS resolution option on the peer](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-dns.html). It concerns how public EC2 DNS hostnames resolve across the peer. Our custom `packages` name comes from our private zone. Enabling that peer option won't create the record, associate the zone or fix a lost reply.

## 4. Trace one conversation in both directions

The client chooses a temporary source port. For this connection it picks `51000`. The server listens on `443`. TCP begins with a connection request called a SYN. The server answers with a SYN-ACK. Only after the client receives that reply can it finish the handshake.

```text
Client                                      Repository
10.10.1.8:51000   ---- SYN ------------->   10.20.2.9:443
10.10.1.8:51000   <--- SYN-ACK ----------   10.20.2.9:443
                  destination 51000
```

Look at the destination on each line. A route table chooses where to send a packet by its destination address. The destination changes when the server replies.

| Subnet's effective route table | Destination needed | Simulated evidence |
| --- | --- | --- |
| Application | `10.20.2.0/24` | Goes through the active peer. The repository host sees the SYN. |
| Shared Services | `10.10.1.0/24` | Only the local VPC route exists. It covers `10.20.0.0/16`. |

`10.10.1.8` falls outside the services VPC's local range. That's the missing return path. The server can receive a connection attempt while the client waits until its timeout expires. [AWS shows why both subnet route tables matter](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-routing.html).

**Compare AWS views.** In **VPC → Subnets**, select the actual client subnet and open **Route table**. Repeat for the repository. Check the destination, peer ID and route state. In **Peering connections**, confirm the two VPC IDs and status. The optional read-only CLI equivalent below assumes both VPCs are in one Mumbai account. Enter each VPC ID when prompted.

```bash
printf 'Application VPC ID: '
read -r app_vpc
printf 'Services VPC ID: '
read -r services_vpc

aws route53 list-hosted-zones-by-vpc --profile sandbox \
  --vpc-id "$app_vpc" --vpc-region ap-south-1 \
  --query 'HostedZoneSummaries[].Name'

aws ec2 describe-route-tables --profile sandbox --region ap-south-1 \
  --filters "Name=vpc-id,Values=$app_vpc,$services_vpc" \
  --query 'RouteTables[].{VPC:VpcId,Table:RouteTableId,UsedBy:Associations,Routes:Routes}' \
  --output json
```

Find the subnet ID in `UsedBy` for its VPC. If it has no explicit association, inspect that VPC's table with `Main: true`. The [CLI omits implicit subnet associations](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-route-tables.html). An empty result from filtering by subnet alone can mislead you. Also check for a more specific route pointing elsewhere.

## 5. Why a security group cannot repair this

A **security group** filters traffic at a network interface. In our example the client can initiate HTTPS to the repository and the repository permits TCP 443 from approved clients. Security groups track connections, so the corresponding reply is allowed automatically. The reply still needs a route.

A **network ACL** applies at the subnet boundary. It evaluates packets in each direction independently. For restrictive ACLs, trace this one connection line by line.

| Packet | Client subnet | Repository subnet |
| --- | --- | --- |
| Request to port 443 | Outbound 443 | Inbound 443 |
| Reply to port 51000 | Inbound 51000 | Outbound 51000 |

A later connection can use another temporary port. Match the actual client port range and approved subnet addresses in production. Inspect ACL rule numbers in ascending order because the first match decides. Review the [security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html) and [network ACL behavior](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html) together.

If we had no evidence that the SYN reached the host, inspect both interfaces' [VPC Flow Logs](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-records-examples.html), the relevant filters and whether the server is listening. An `ACCEPT` on one interface describes that observation. It doesn't certify the entire HTTPS exchange.

## 6. Try the repair and test your diagnosis

From the repository root, run [demo.py](demo.py) and its [tests](test_demo.py) with Python 3.9 or later.

```bash
cd study/ops-093
python3 -B demo.py
python3 -B -m unittest -v test_demo
```

`Case` holds the inputs to one simulated connection. `route` uses Python's `ipaddress` library to ask which network contains a destination. Among the matching static routes, the longest prefix wins. A `/24` describes a smaller, more specific range than a `/16`. `trace` stops at the first failed condition. The script knows the configuration of each case. A real timeout alone would never reveal this much.

```text
Before               Repository receives SYN but lacks a route back to the client
After route          Signed inventory-agent 1.4.2 installed from the internal repository
Only port 443 back   Reply blocked by the client subnet ACL
```

`replace` copies the case and changes one setting at a time. The certificate and package signature cases show two separate trust checks. HTTPS authenticates the server. The package signature checks that the package was signed by a trusted publisher. Keep both checks enabled.

In a Terraform project that already manages standalone routes, the missing [route resource](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/route) could look like this. The two references represent existing resources in the same module.

```hcl
resource "aws_route" "repository_to_inventory" {
  route_table_id            = aws_route_table.repository.id
  destination_cidr_block    = "10.10.1.0/24"
  vpc_peering_connection_id = aws_vpc_peering_connection.inventory.id
}
```

The first line inside the block selects the table used by the **reply sender**. The second limits the destination to the inventory subnet. The third selects the existing peer. Review which other subnets share that table before approving the plan. If the project manages routes inline, make the change in that existing definition.

Verify with a fresh, disposable client that has the trusted certificate authority, package signing key and the internal repository configuration. Its setup should use only that repository and obtain the package and dependencies from scratch. For unattended setup on this DNF-based image, EC2 user data runs as root. Keep package signature checks enabled. The `-y` flag accepts the installation prompt and `&&` runs the version check only after installation succeeds.

```bash
dnf -y --refresh --repo=northstar-internal install inventory-agent &&
  rpm -q inventory-agent
```

[DNF's repository selection](https://dnf.readthedocs.io/en/latest/command_ref.html) restricts this install. Inspect its configured base URL too, excluding public mirrors. Confirm the expected version, successful bootstrap log, internal download evidence, absence of internet egress and continued denial of an unrelated test service. If access expanded unexpectedly, revert the route change through Terraform, verify isolation and hold the rollout.

## 7. Interview practice

**“Active peer, correct DNS, timeout. What's your first move?”**

“I'd compare the effective route table on each subnet and look for evidence of the first packet at the repository. If it arrived, I'd trace the reply toward the client's private IP and temporary port.”

**“Why did the server in Shared Services install successfully?”**

“It can use local routing inside that VPC. I'd also rule out a cached RPM. A fresh inventory instance exercises the exact route and trust settings that failed.”

**“Would a NAT gateway solve it?”**

“The destination is a private repository reached through the peer. I'd repair that specific path. Public internet access would introduce an unnecessary dependency and could hide the issue through mirror fallback.”

**“The timeout changed into a certificate error. Was the route fix wrong?”**

“That is progress. The client reached the TLS exchange. I'd check the requested hostname, certificate names, chain and client trust store, then retry with verification enabled.”

**“Can VPC C reach A through B's peering connections?”**

“[Peering is one-to-one](https://docs.aws.amazon.com/vpc/latest/peering/vpc-peering-basics.html). A–B and B–C don't give A–C connectivity. I'd consider a separate peer for a small need or a routed design with Transit Gateway for many networks.”

**Self-check.** Cover the two packet arrows. Draw the reply using source and destination IP and port. Then name the subnet whose route table decides where that reply goes.
