terraform {
  required_version = ">= 1.5, < 2.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.74.0"
    }
  }
}

variable "account_id" {
  description = "Expected lab account. Keep this and the instance ID in local terraform.tfvars."
  type        = string
}

variable "instance_id" {
  description = "The existing OPS-015 training server."
  type        = string
}

variable "inventory_size_gib" {
  description = "Start at 1 GiB. Set to 2 for the expansion and keep it there until teardown."
  type        = number
  default     = 1

  validation {
    condition     = contains([1, 2], var.inventory_size_gib)
    error_message = "Use 1 GiB for setup or 2 GiB for this lab's expansion."
  }
}

provider "aws" {
  profile             = "sandbox"
  region              = "ap-south-1"
  allowed_account_ids = [var.account_id]
}

# Read the existing server. Terraform does not own its OS disk.
data "aws_instance" "lab" {
  instance_id = var.instance_id
  instance_tags = {
    Lab  = "OPS-015"
    Name = "northstar-ops015-01"
  }
}

# A new disk must be in the same Availability Zone as the server.
resource "aws_ebs_volume" "inventory" {
  availability_zone = data.aws_instance.lab.availability_zone
  type              = "gp3"
  size              = var.inventory_size_gib
  encrypted         = true

  tags = {
    Name      = "northstar-inventory-data"
    Lab       = "OPS-022"
    ManagedBy = "Terraform"
  }
}

# /dev/sdf is the EC2 attachment name. Match the serial in Linux.
resource "aws_volume_attachment" "inventory" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.inventory.id
  instance_id = data.aws_instance.lab.id
}

output "inventory_volume_id" {
  description = "Compare this ID with the new disk's NVMe serial before any filesystem work."
  value       = aws_ebs_volume.inventory.id
}

output "inventory_volume_size" {
  description = "Provisioned capacity of the inventory volume in GiB."
  value       = aws_ebs_volume.inventory.size
}

output "inventory_volume_type" {
  description = "EBS volume type used for inventory data."
  value       = aws_ebs_volume.inventory.type
}

output "inventory_availability_zone" {
  description = "Availability Zone of the inventory volume."
  value       = aws_ebs_volume.inventory.availability_zone
}
