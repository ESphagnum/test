import os
import sys
import socket
import argparse
import subprocess
import time

INTERFACE = "eth0"
HOSTS_FILE = "/etc/hosts"

def run(cmd):
    try:
        # Используем subprocess для захвата вывода и ошибок
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print(f"[OK] {cmd}")
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] {cmd}\n{e.stderr}")
        return None

def resolve_ip(domain):
    try:
        return socket.gethostbyname(domain)
    except:
        return None

def disable_mode():
    print("Cleaning up rules...")
    run("sudo nft delete table inet censor 2>/dev/null || true")
    run(f"sudo tc qdisc del dev {INTERFACE} root 2>/dev/null || true")
    # Очистка кастомных записей в hosts (маркированных #SHIELD)
    run(f"sudo sed -i '/#SHIELD/d' {HOSTS_FILE}")
    print(">>> ALL MODES DISABLED")

def enable_normal(blocked_domains):
    disable_mode()
    print(">>> ENABLING NORMAL MODE")
    
    run("sudo nft add table inet censor")
    run("sudo nft 'add chain inet censor output { type filter hook output priority 0; policy accept; }'")
    run("sudo nft add rule inet censor output udp dport 443 drop")
    
    # Traffic Control: небольшая задержка
    run(f"sudo tc qdisc add dev {INTERFACE} root netem delay 150ms loss 5%")

    for d in blocked_domains:
        run(f"sudo sh -c \"echo '127.0.0.1 {d} #SHIELD' >> {HOSTS_FILE}\"")

def enable_max(trusted_domains):
    disable_mode()
    print(">>> ENABLING MAX ULTRA MODE")

    run("sudo nft add table inet censor")
    run("sudo nft 'add chain inet censor output { type filter hook output priority 0; policy drop; }'")

    # Разрешаем localhost и DNS (1.1.1.1)
    run("sudo nft add rule inet censor output ip daddr 127.0.0.1 accept")
    run("sudo nft add rule inet censor output ip daddr 1.1.1.1 udp dport 53 accept")
    
    # Разрешаем HTTP/HTTPS для Trusted
    for d in trusted_domains:
        ip = resolve_ip(d)
        if ip:
            print(f"Whitelisting {d} ({ip})")
            run(f"sudo nft add rule inet censor output ip daddr {ip} tcp dport {{80,443}} accept")

    # Chaos Network: жесткие ограничения
    run(f"sudo tc qdisc add dev {INTERFACE} root netem delay 800ms 400ms loss 35% corrupt 5%")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Network Shield CLI for Ubuntu Server")
    parser.add_argument("mode", choices=["normal", "max", "disable"], help="Choose operation mode")
    parser.add_argument("--list", nargs="*", help="List of domains (blocked for normal, trusted for max)")

    args = parser.parse_args()
    domains = args.list if args.list else []

    if args.mode == "normal":
        enable_normal(domains)
    elif args.mode == "max":
        enable_max(domains)
    elif args.mode == "disable":
        disable_mode()
