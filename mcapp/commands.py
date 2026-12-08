"""Command completion help for the Commands box of a logbook.

Typing a prefix (e.g. "nm") suggests the full command ("nmap -p-") shown in a
dark-grey overlay; Tab accepts it, Enter appends the command to commandes.txt.
"""

COMMAND_SUGGESTIONS = {
    "nm": "nmap -p- ",
    "nmap": "nmap -sV -p- ",
    "nc": "nc -lvnp 4444",
    "hydra": "hydra -L users.txt -P passwords.txt ",
    "john": "john --wordlist=/usr/share/wordlists/rockyou.txt ",
    "hashcat": "hashcat -m 0 hash.txt rockyou.txt",
    "sqlmap": "sqlmap -u http://target/page --forms --batch",
    "gobuster": "gobuster dir -u http://target -w /usr/share/wordlists/dirb/common.txt",
    "ffuf": "ffuf -u http://target/FUZZ -w /usr/share/wordlists/dirb/common.txt",
    "nikto": "nikto -h http://target",
    "searchsploit": "searchsploit ",
    "msfconsole": "msfconsole -q",
    "ssh": "ssh user@host",
    "tcpdump": "tcpdump -i eth0 -w capture.pcap",
    "aircrack": "aircrack-ng capture.cap",
    "airodump": "airodump-ng wlan0mon",
    "curl": "curl -i http://target",
    "dig": "dig target",
    "whois": "whois target",
    "ping": "ping -c 4 target",
    "traceroute": "traceroute target",
}


def command_suggestion(text):
    """Return the completed command for a typed prefix, or None."""
    typed = text.strip().lower()
    if not typed:
        return None
    if typed in COMMAND_SUGGESTIONS:
        return COMMAND_SUGGESTIONS[typed]
    candidates = [
        key for key in COMMAND_SUGGESTIONS
        if key.startswith(typed) and key != typed
    ]
    if candidates:
        return COMMAND_SUGGESTIONS[min(candidates, key=len)]
    return None
