import os
import socket
import tkinter as tk
from tkinter import ttk
import threading
import time

INTERFACE = "eth0"

# =========================
# CORE
# =========================
def run(cmd):
    log(f"> {cmd}")
    os.system(cmd)

def log(msg):
    log_box.insert(tk.END, msg + "\n")
    log_box.see(tk.END)

def resolve_ip(domain):
    try:
        return socket.gethostbyname(domain)
    except:
        return None

# =========================
# DOMAIN CONTROL
# =========================
blocked_vars = []
trusted_vars = []

def add_blocked():
    d = blocked_entry.get()
    if d:
        var = tk.BooleanVar(value=True)
        cb = tk.Checkbutton(blocked_frame, text=d, variable=var)
        cb.pack(anchor="w")
        blocked_vars.append((d, var))
        blocked_entry.delete(0, tk.END)

def add_trusted():
    d = trusted_entry.get()
    if d:
        var = tk.BooleanVar(value=True)
        cb = tk.Checkbutton(trusted_frame, text=d, variable=var)
        cb.pack(anchor="w")
        trusted_vars.append((d, var))
        trusted_entry.delete(0, tk.END)

def get_blocked():
    return [d for d, v in blocked_vars if v.get()]

def get_trusted():
    return [d for d, v in trusted_vars if v.get()]

# =========================
# MAX FIREWALL
# =========================
def enable_max():
    disable_mode(silent=True)
    log("MAX ULTRA MODE")

    run("sudo nft add table inet censor || true")
    run("sudo nft 'add chain inet censor output { type filter hook output priority 0; policy drop; }'")

    # localhost
    run("sudo nft add rule inet censor output ip daddr 127.0.0.1 accept")

    # DNS (жёстко 1.1.1.1)
    run("sudo nft add rule inet censor output ip daddr 1.1.1.1 udp dport 53 accept")
    run("sudo nft add rule inet censor output ip daddr 1.1.1.1 tcp dport 53 accept")

    # весь UDP
    run("sudo nft add rule inet censor output ip protocol udp drop")

    # только HTTP/HTTPS
    run("sudo nft add rule inet censor output tcp dport {80,443} accept")

    # подозрительные порты
    run("sudo nft add rule inet censor output tcp dport {666,6666} drop")
    run("sudo nft add rule inet censor output udp dport {666,6666} drop")
    run("sudo nft add rule inet censor output tcp dport 6000-7000 drop")
    run("sudo nft add rule inet censor output udp dport 6000-7000 drop")

    # лимиты
    run("sudo nft add rule inet censor output ct count over 20 drop")
    run("sudo nft add rule inet censor output tcp flags syn limit rate 3/second accept")
    run("sudo nft add rule inet censor output tcp flags syn drop")

    # whitelist
    for d in get_trusted():
        ip = resolve_ip(d)
        if ip:
            log(f"{d} -> {ip}")
            run(f"sudo nft add rule inet censor output ip daddr {ip} accept")

    # chaos network
    run(f"sudo tc qdisc add dev {INTERFACE} root netem delay 800ms 400ms loss 35% duplicate 15% reorder 40% corrupt 5%")

# =========================
# NORMAL
# =========================
def enable_normal():
    disable_mode(silent=True)
    log("NORMAL MODE")

    run("sudo nft add table inet censor || true")
    run("sudo nft 'add chain inet censor output { type filter hook output priority 0; }'")

    run("sudo nft add rule inet censor output udp dport 443 drop")
    run("sudo nft add rule inet censor output tcp dport {666,6666} drop")

    run(f"sudo tc qdisc add dev {INTERFACE} root netem delay 150ms loss 5%")

    for d in get_blocked():
        run(f"sudo sh -c \"echo '127.0.0.1 {d}' >> /etc/hosts\"")

# =========================
# DISABLE
# =========================
def disable_mode(silent=False):
    run("sudo nft delete table inet censor || true")
    run(f"sudo tc qdisc del dev {INTERFACE} root || true")

    for d in get_blocked():
        run(f"sudo sed -i '/{d}/d' /etc/hosts")

    if not silent:
        log("DISABLED")

# =========================
# MONITOR
# =========================
def monitor():
    while True:
        stream = os.popen("sudo nft monitor trace")
        for line in stream:
            log(line.strip())

# =========================
# AUTO MODE
# =========================
def auto_defense():
    while True:
        time.sleep(5)
        # простая имитация "нагрузки"
        if len(get_trusted()) > 5:
            log("High activity → tightening rules")
            run("sudo nft add rule inet censor output ct count over 10 drop")

# =========================
# GUI
# =========================
root = tk.Tk()
root.title("Network Lab ULTRA")
root.geometry("900x650")

# BLOCKED
blocked_frame = ttk.LabelFrame(root, text="Blocked Domains")
blocked_frame.pack(fill="x", padx=10, pady=5)

blocked_entry = tk.Entry(blocked_frame)
blocked_entry.pack(side="left", padx=5)

tk.Button(blocked_frame, text="Add", command=add_blocked).pack(side="left")

# TRUSTED
trusted_frame = ttk.LabelFrame(root, text="Trusted Domains")
trusted_frame.pack(fill="x", padx=10, pady=5)

trusted_entry = tk.Entry(trusted_frame)
trusted_entry.pack(side="left", padx=5)

tk.Button(trusted_frame, text="Add", command=add_trusted).pack(side="left")

# BUTTONS
btn_frame = tk.Frame(root)
btn_frame.pack(pady=10)

tk.Button(btn_frame, text="NORMAL", bg="orange", command=enable_normal).pack(side="left", padx=5)
tk.Button(btn_frame, text="MAX ULTRA", bg="purple", fg="white", command=enable_max).pack(side="left", padx=5)
tk.Button(btn_frame, text="DISABLE", bg="green", command=disable_mode).pack(side="left", padx=5)

# LOG
log_box = tk.Text(root, bg="black", fg="lime")
log_box.pack(fill="both", expand=True)

# THREADS
threading.Thread(target=monitor, daemon=True).start()
threading.Thread(target=auto_defense, daemon=True).start()

root.mainloop()