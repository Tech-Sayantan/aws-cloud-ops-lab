# Reference recipe only. No credentials or account-specific inputs.
packer {
  required_plugins {
    amazon = {
      source  = "github.com/hashicorp/amazon"
      version = ">= 1.3.0, < 2.0.0"
    }
    ansible = {
      source  = "github.com/hashicorp/ansible"
      version = ">= 1.1.0, < 2.0.0"
    }
  }
}

variable "parent_ami" {
  type = string
}

variable "build_subnet" {
  type = string
}

variable "build_sg" {
  type = string
}

variable "repo_release" {
  type = string
}

variable "nginx_version_release" {
  type = string
}

variable "git_commit" {
  type = string
  validation {
    condition     = can(regex("^[0-9a-f]{40}$", var.git_commit))
    error_message = "Use the full reviewed Git commit SHA."
  }
}

source "amazon-ebs" "inventory" {
  region                      = "ap-south-1"
  source_ami                  = var.parent_ami
  instance_type               = "t3.micro"
  ami_name                    = "northstar-inventory-${var.git_commit}-${formatdate("YYYYMMDDhhmmss", timestamp())}"
  subnet_id                   = var.build_subnet
  security_group_id           = var.build_sg
  associate_public_ip_address = false
  ssh_interface               = "private_ip"
  ssh_username                = "ec2-user"

  launch_block_device_mappings {
    device_name           = "/dev/xvda"
    encrypted             = true
    delete_on_termination = true
    volume_type           = "gp3"
  }

  tags = {
    ParentAMI = var.parent_ami
    Revision  = var.git_commit
    Repo      = var.repo_release
    Nginx     = var.nginx_version_release
  }
}

build {
  sources = ["source.amazon-ebs.inventory"]

  provisioner "ansible" {
    user          = "ec2-user"
    playbook_file = "${path.root}/configure.yml"
    extra_arguments = [
      "--extra-vars", jsonencode({
        repo_release          = var.repo_release
        nginx_version_release = var.nginx_version_release
        git_commit            = var.git_commit
      })
    ]
  }
}
