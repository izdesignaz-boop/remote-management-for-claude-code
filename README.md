# Remote management for Claude Code

**Turn a tablet or phone into a button remote for Claude Code.** Tap a button and the command for that
skill, agent or connector appears in the Claude desktop app on your computer. You press Enter.

[![tests](https://github.com/izdesignaz-boop/remote-management-for-claude-code/actions/workflows/test.yml/badge.svg)](https://github.com/izdesignaz-boop/remote-management-for-claude-code/actions/workflows/test.yml)
![platform: Windows](https://img.shields.io/badge/platform-Windows%2010%2F11-blue)
![python: 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![license: MIT](https://img.shields.io/badge/license-MIT-green)

![Demo](docs/demo.gif)

| Tablet | Phone |
|---|---|
| <img src="docs/tablet.png" width="560" alt="The remote on a tablet"> | <img src="docs/phone.png" width="210" alt="The remote on a phone"> |

*Screenshots show sample data. Your buttons come from what is installed on your computer.*

## Features

- Your own skills, plugin skills, agents and connectors become buttons automatically, sorted by task.
- Sections by topic (YouTube, video, design, web design, games, 3D, documents and more) hold skills, connectors,
  agents and commands together. Tap a type button to filter.
- Long press a button to keep it in Favorites.
- Plan limits (5 hours and week) on the same screen.
- Marks what the current Claude session has connected and already used.
- English, Turkish and Russian interface.
- No installation on the tablet or phone: it is a web page on your own network.
- Python standard library only. No accounts, no cloud, no telemetry.

## Requirements

- Windows 10 or 11
- [Python 3.10+](https://www.python.org/downloads/) with "Add python.exe to PATH" ticked
- Claude desktop app with Claude Code
- A tablet or phone on the same Wi-Fi

## Quick start

```powershell
git clone https://github.com/izdesignaz-boop/remote-management-for-claude-code.git
cd remote-management-for-claude-code
.\start.bat
```

A note opens with an address and a 6-digit code. Open the address on your tablet, enter the code once, done.
Allow Python through the Windows firewall for **private** networks if asked.

Start with Windows (optional): run `.\autostart.ps1`.

If the limits stay empty, run `.\login.bat` once to sign Claude Code in.

## How it works

```
tablet / phone  --Wi-Fi-->  server.py (your computer)  --Ctrl+V-->  Claude desktop app
```

`server.py` reads what you have under `~/.claude` and in the Claude app, serves `index.html`, and pastes the
chosen command into the Claude window through the clipboard. It never presses Enter.
Pasting replaces what you had on the clipboard.

## Make it yours

Nothing to configure: the buttons follow your installation. To change how skills are sorted, edit
`CATEGORIES` in `index.html`.

## Security

The remote types into your Claude window, so treat it like a keyboard on your network.
Use it only on a network you trust. Traffic is plain HTTP, and port 8765 must never be exposed to the
internet. Details in [SECURITY.md](SECURITY.md).

## Limitations

- Windows only.
- Limits and session marks rely on local files of the Claude app, which may change with an update.

## Development

```powershell
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). The Zeqo name and logo are not covered by the license.

This is an independent project. It is not affiliated with or endorsed by Anthropic.
Claude and Claude Code are trademarks of Anthropic.
