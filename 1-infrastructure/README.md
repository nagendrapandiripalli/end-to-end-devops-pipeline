# Offline network preflight

Copy network.tfvars.json.example to a local network.tfvars.json and edit it.
From the repository root run:

    python scripts/check_network.py 1-infrastructure/network.tfvars.json

Use the same file with Terraform -var-file when planning. The committed example
can also be checked directly. All network inputs must be explicit; the checker
does not parse HCL defaults. It rejects overlaps, subnets outside the VPC,
invalid IPv4 prefixes and subnet counts exceeding the available zone entries.

No cloud connection or deployment is performed. Zone existence and region
membership are not checked. Terraform validation and an authenticated plan are
still needed. Public subnets use an internet gateway route table. Private subnets
are explicitly associated with a separate route table that has no internet route,
so they have no internet egress. Add a NAT gateway or VPC endpoints only when a
workload requires outbound access; NAT gateways add ongoing AWS charges. This
example includes a gateway endpoint for private S3 access, which does not incur
the hourly endpoint charges associated with interface endpoints. The S3 endpoint
does not provide general internet access. NAT gateways are not created by default.

After applying, `terraform output` lists the VPC, subnet, internet gateway, and
route-table IDs. Both public and private route-table IDs are exposed so a
downstream module or operator can reference the intended subnet routing tier.

Run tests with: python -m unittest discover -s tests -v
The existing GitHub Actions job discovers these tests automatically.

Terraform configuration is also checked in CI without creating cloud
resources. Locally, run `terraform fmt -check -recursive`, then
`terraform init -backend=false` and `terraform validate` from this directory.
The AWS provider applies `Project`, `Environment`, and `ManagedBy` default tags;
override `project_name` and `environment` when creating a local variable file.
Terraform rejects empty tags, invalid IPv4 CIDRs, subnet lists longer than the
availability-zone list, and duplicate or blank zone names. The offline network
preflight additionally checks subnet overlap and containment within the VPC.
