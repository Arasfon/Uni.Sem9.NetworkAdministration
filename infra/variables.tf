variable "libvirt_uri" {
  description = "Libvirt connection URI"
  type        = string
  default     = "qemu:///system"
}

variable "network_cidr" {
  description = "Isolated lab NAT network CIDR"
  type        = string
  default     = "192.168.150.0/24"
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

variable "ssh_public_key_path" {
  description = "Path to SSH public key injected via cloud-init"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "debian_image_url" {
  description = "URL or local path to Debian 13 (trixie) genericcloud qcow2 image"
  type        = string
  default     = "https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2"
}
