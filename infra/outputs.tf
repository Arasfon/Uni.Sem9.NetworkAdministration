output "server_a_ip" {
  description = "Static IP address of server-A"
  value       = local.vms.server_a.ip
}

output "client_b_ip" {
  description = "Static IP address of client-B"
  value       = local.vms.client_b.ip
}

output "ansible_inventory_path" {
  description = "Path to the generated Ansible inventory file"
  value       = local_file.ansible_inventory.filename
}

output "ssh_commands" {
  description = "Convenience SSH commands for the lab VMs"
  value = {
    server_a = local.use_generated_ssh_key ? "ssh -i infra/.lab_id_ed25519 ${var.vm_user}@${local.vms.server_a.ip}" : "ssh ${var.vm_user}@${local.vms.server_a.ip}"
    client_b = local.use_generated_ssh_key ? "ssh -i infra/.lab_id_ed25519 ${var.vm_user}@${local.vms.client_b.ip}" : "ssh ${var.vm_user}@${local.vms.client_b.ip}"
  }
}
