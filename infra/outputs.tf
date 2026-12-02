output "server_a_ip" {
  description = "IP address of server-A"
  value       = local.vms.server_a.ip
}

output "client_b_ip" {
  description = "IP address of client-B"
  value       = local.vms.client_b.ip
}
