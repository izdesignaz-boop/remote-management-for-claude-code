# Security

## What protects the remote

- A new 6-digit pairing code on every start; five wrong tries lock that address for 5 minutes.
- A random access key, stored only in `key.txt` on your computer and on the paired device.
- Only known buttons can be pasted; a client cannot send its own text.
- Requests with a foreign `Host` header are refused (DNS rebinding), and every write needs a custom header.
- The server never presses Enter.

## What it does not do

- No HTTPS. Anyone who can sniff your network can read the key. Use a trusted network only.
- Never forward port 8765 to the internet.

To revoke all paired devices, delete `key.txt` and restart.

## Reporting a problem

Please use GitHub's private vulnerability reporting (Security tab, "Report a vulnerability")
instead of a public issue.
