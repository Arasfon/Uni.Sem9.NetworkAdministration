# Vagrant Setup (Windows / macOS)

Optional alternative to `infra/main.tf` (OpenTofu + libvirt on Linux) for booting `server-A` (`192.168.150.10`) and `client-B` (`192.168.150.11`) with VirtualBox or VMware Desktop/Fusion.

## Prerequisites

- **Windows:** Install VirtualBox (or VMware Workstation + `vagrant-vmware-desktop` plugin), Vagrant (`winget install Hashicorp.Vagrant`), and WSL2 for running Ansible.
- **macOS:** Install Vagrant and VirtualBox or VMware Fusion (`brew install --cask vagrant virtualbox` or `brew install --cask vagrant vmware-fusion` + `vagrant plugin install vagrant-vmware-desktop`).

## Quick Start

1. Boot the VMs from **PowerShell** (Windows) or **Terminal** (macOS):
   ```bash
   cd infra/vagrant
   vagrant up
   # Or with VMware:
   # vagrant up --provider=vmware_desktop
   ```
   This boots `server-A` and `client-B` and generates `ansible/inventory.ini`.

2. Run Ansible from **WSL2** (Windows) or **Terminal** (macOS) at the repository root:
   ```bash
   ANSIBLE_CONFIG=ansible/ansible.cfg ansible -i ansible/inventory.ini all -m ping
   ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i ansible/inventory.ini ansible/site.yml
   ```
   *(Windows/WSL2 note: if SSH complains about `0777` permissions on the `.vagrant/.../private_key` file under `/mnt/c`, copy the key into `~/.ssh/` with `chmod 600` or enable `metadata` mount options in `/etc/wsl.conf`.)*

3. Tear down when done (inside `infra/vagrant`):
   ```bash
   vagrant destroy -f
   ```

> Override the base box with `VAGRANT_BOX=...` (defaults to `bento/debian-13`; can also be `debian/trixie64`, a local `.box` file, or a direct box URL).
