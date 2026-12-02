terraform {
  required_version = ">= 1.6.0"

  required_providers {
    libvirt = {
      source  = "dmacvicar/libvirt"
      version = "~> 0.8.0"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "~> 4.0"
    }
  }
}

provider "libvirt" {
  uri = var.libvirt_uri
}

locals {
  gib = 1024 * 1024 * 1024

  detected_ssh_pubkey_path = (
    var.ssh_public_key_path != "" ? pathexpand(var.ssh_public_key_path) :
    fileexists(pathexpand("~/.ssh/id_ed25519.pub")) ? pathexpand("~/.ssh/id_ed25519.pub") :
    fileexists(pathexpand("~/.ssh/id_rsa.pub")) ? pathexpand("~/.ssh/id_rsa.pub") :
    ""
  )

  use_generated_ssh_key = local.detected_ssh_pubkey_path == ""

  ssh_public_key = (
    local.use_generated_ssh_key
    ? trimspace(tls_private_key.lab[0].public_key_openssh)
    : trimspace(file(local.detected_ssh_pubkey_path))
  )

  ssh_private_key_file = local.use_generated_ssh_key ? abspath(local_sensitive_file.lab_ssh_private_key[0].filename) : ""

  vms = {
    server_a = {
      name      = "server-A"
      ip        = var.server_a_ip
      vcpu      = 2
      memory    = 4096
      disk_size = 20 * local.gib
    }
    client_b = {
      name      = "client-B"
      ip        = var.client_b_ip
      vcpu      = 1
      memory    = 1024
      disk_size = 8 * local.gib
    }
  }
}

resource "tls_private_key" "lab" {
  count     = local.use_generated_ssh_key ? 1 : 0
  algorithm = "ED25519"
}

resource "local_sensitive_file" "lab_ssh_private_key" {
  count           = local.use_generated_ssh_key ? 1 : 0
  filename        = "${path.module}/.lab_id_ed25519"
  content         = tls_private_key.lab[0].private_key_openssh
  file_permission = "0600"
}

resource "libvirt_network" "lab" {
  name      = var.network_name
  mode      = "nat"
  domain    = "lab"
  addresses = [var.network_cidr]
  autostart = true

  dhcp {
    enabled = true
  }

  dns {
    enabled = true
  }
}

resource "libvirt_volume" "debian_base" {
  name   = "lab-debian-13-base.qcow2"
  pool   = var.storage_pool
  source = var.debian_image_url
  format = "qcow2"
}

resource "libvirt_volume" "vm_disk" {
  for_each = local.vms

  name           = "${each.value.name}.qcow2"
  pool           = var.storage_pool
  base_volume_id = libvirt_volume.debian_base.id
  size           = each.value.disk_size
  format         = "qcow2"
}

resource "libvirt_cloudinit_disk" "vm_init" {
  for_each = local.vms

  name = "${each.value.name}-cloudinit.iso"
  pool = var.storage_pool

  user_data = templatefile("${path.module}/templates/cloud-init-user-data.yml.tftpl", {
    hostname       = each.value.name
    vm_user        = var.vm_user
    ssh_public_key = local.ssh_public_key
  })

  network_config = templatefile("${path.module}/templates/cloud-init-network.yml.tftpl", {
    ip_address = each.value.ip
    gateway    = var.network_gateway
  })
}

resource "libvirt_domain" "vm" {
  for_each = local.vms

  name       = each.value.name
  memory     = each.value.memory
  vcpu       = each.value.vcpu
  cloudinit  = libvirt_cloudinit_disk.vm_init[each.key].id
  qemu_agent = true

  network_interface {
    network_id     = libvirt_network.lab.id
    wait_for_lease = false
  }

  disk {
    volume_id = libvirt_volume.vm_disk[each.key].id
  }

  console {
    type        = "pty"
    target_port = "0"
    target_type = "serial"
  }

  graphics {
    type        = "spice"
    listen_type = "address"
    autoport    = true
  }
}

resource "local_file" "ansible_inventory" {
  filename        = "${path.module}/../ansible/inventory.ini"
  file_permission = "0644"
  content = templatefile("${path.module}/templates/inventory.ini.tftpl", {
    server_a_ip          = local.vms.server_a.ip
    client_b_ip          = local.vms.client_b.ip
    vm_user              = var.vm_user
    ssh_private_key_file = local.ssh_private_key_file
  })

  depends_on = [libvirt_domain.vm]
}
