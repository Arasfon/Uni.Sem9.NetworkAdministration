terraform {
  required_version = ">= 1.6.0"

  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "~> 0.8"
    }
  }
}

provider "libvirt" {
  uri = var.libvirt_uri
}

locals {
  vms = {
    server_a = {
      name   = "server-A"
      ip     = var.server_a_ip
      vcpu   = 2
      memory = 4096
    }
    client_b = {
      name   = "client-B"
      ip     = var.client_b_ip
      vcpu   = 1
      memory = 1024
    }
  }
}

# TODO: Define libvirt_network, libvirt_volume, cloud-init disk,
# libvirt_domain resources for server-A and client-B, and local_file
# for generating ../ansible/inventory.ini.
