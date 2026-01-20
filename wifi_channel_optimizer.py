import platform
import subprocess
import re
import time
from collections import defaultdict
from rich.console import Console
from rich.table import Table

console = Console()


# =========================
# OS DETECTION
# =========================
def is_windows():
    return platform.system().lower() == "windows"


# =========================
# WINDOWS SCAN (netsh)
# =========================
def scan_wifi_windows():
    cmd = "netsh wlan show networks mode=bssid"
    output = subprocess.check_output(cmd, shell=True, encoding="utf-8", errors="ignore")

    networks = []
    ssid = None
    channel = None
    signal = None

    for line in output.splitlines():
        line = line.strip()

        if line.startswith("SSID"):
            parts = line.split(":", 1)
            if len(parts) == 2:
                ssid = parts[1].strip()

        elif "Channel" in line:
            try:
                channel = int(line.split(":")[1].strip())
            except:
                channel = None

        elif "Signal" in line:
            try:
                signal = int(line.split(":")[1].replace("%", "").strip())
            except:
                signal = None

        # When we have a full record
        if ssid and channel and signal:
            networks.append({"ssid": ssid, "channel": channel, "signal": signal})
            channel = None
            signal = None

    return networks


# =========================
# LINUX / KALI SCAN (pywifi)
# =========================
def scan_wifi_linux():
    import pywifi

    wifi = pywifi.PyWiFi()
    iface = wifi.interfaces()[0]

    iface.scan()
    time.sleep(4)
    results = iface.scan_results()

    networks = []
    for net in results:
        channel = freq_to_channel(net.freq)
        if channel:
            networks.append(
                {"ssid": net.ssid, "channel": channel, "signal": net.signal}
            )
    return networks


# =========================
# FREQ → CHANNEL
# =========================
def freq_to_channel(freq):
    if 2412 <= freq <= 2484:
        return (freq - 2407) // 5
    elif 5170 <= freq <= 5825:
        return (freq - 5000) // 5
    return None


# =========================
# CHANNEL ANALYSIS
# =========================
def analyze_channels(networks):
    channel_map = defaultdict(list)

    for net in networks:
        channel_map[net["channel"]].append(net["signal"])

    scores = {}
    for channel, signals in channel_map.items():
        ap_count = len(signals)
        avg_signal = sum(signals) / ap_count
        score = (ap_count * 2) - avg_signal
        scores[channel] = round(score, 2)

    return scores


# =========================
# CHANNEL RECOMMENDATION
# =========================
def recommend_24ghz(scores):
    valid = [1, 6, 11]
    filtered = {ch: scores[ch] for ch in scores if ch in valid}

    if not filtered:
        return None, None

    best = min(filtered, key=filtered.get)
    return best, filtered[best]


# =========================
# DISPLAY
# =========================
def display(scores):
    table = Table(title="Wi-Fi Channel Interference Score")

    table.add_column("Channel", justify="center")
    table.add_column("Score (Lower = Better)", justify="center")

    for ch, score in sorted(scores.items()):
        table.add_row(str(ch), str(score))

    console.print(table)


# =========================
# MAIN
# =========================
if __name__ == "__main__":
    console.print("[bold cyan]Scanning Wi-Fi networks...[/bold cyan]")

    if is_windows():
        console.print("[yellow]Using Windows netsh scanner[/yellow]")
        networks = scan_wifi_windows()
    else:
        console.print("[green]Using Linux/Kali pywifi scanner[/green]")
        networks = scan_wifi_linux()

    if not networks:
        console.print("[red]No networks detected[/red]")
        exit()

    scores = analyze_channels(networks)
    display(scores)

    best, score = recommend_24ghz(scores)

    if best:
        console.print(f"\n[bold green]Recommended 2.4 GHz Channel:[/bold green] {best} (Score: {score})")
        console.print("[green]Reason:[/green] Lowest interference and least congestion among nearby networks")
    else:
        console.print("\n[yellow]No clean 2.4 GHz channel detected[/yellow]")

