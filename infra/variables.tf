variable "libvirt_uri" {
  description = "Libvirt connection URI"
  type        = string
  default     = "qemu:///system"
}

variable "storage_pool" {
  description = "Existing libvirt storage pool name for VM volumes"
  type        = string
  default     = "default"
}

variable "network_name" {
  description = "Libvirt NAT network name for the lab"
  type        = string
  default     = "lab-nginx-net"
}

variable "network_cidr" {
  description = "Isolated lab NAT network CIDR"
  type        = string
  default     = "192.168.150.0/24"
}

variable "network_gateway" {
  description = "Gateway IP address for the lab NAT network"
  type        = string
  default     = "192.168.150.1"
}

variable "server_a_ip" {
  description = "Static IP address for server-A (NGINX + exporters + Prometheus + Grafana)"
  type        = string
  default     = "192.168.150.10"
}

variable "client_b_ip" {
  description = "Static IP address for client-B (traffic-simulator)"
  type        = string
  default     = "192.168.150.11"
}

variable "vm_user" {
  description = "Default SSH/Ansible user provisioned via cloud-init"
  type        = string
  default     = "debian"
}

variable "ssh_public_key_path" {
  description = "Optional path to an SSH public key; if empty, auto-detects ~/.ssh/id_ed25519.pub or ~/.ssh/id_rsa.pub, or generates an ephemeral lab key"
  type        = string
  default     = ""
}

variable "debian_image_url" {
  description = "URL or local path to Debian 13 (trixie) genericcloud qcow2 image"
  type        = string
  default     = "https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2"
}
