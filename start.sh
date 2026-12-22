#!/bin/sh
set -e

SSH_USER="${SSH_USER:-demo}"
SSH_PASS="${SSH_PASS:-change_me_now}"

if ! id "$SSH_USER" >/dev/null 2>&1; then
  useradd -m -s /bin/bash "$SSH_USER"
fi
echo "${SSH_USER}:${SSH_PASS}" | chpasswd

sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config

/usr/sbin/sshd
exec python3 /app/ws_proxy.py
