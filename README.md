# PV Uploader

Small Python service that reads the local `home.cgi` endpoint from each configured ZeverSolar inverter, combines their current power and corrected daily energy, and submits one status to PVOutput every five minutes.

## Requirements

- Raspberry Pi 4 running a current 64-bit Raspberry Pi OS Lite installation
- Python 3 and systemd
- DHCP reservations in the router so each inverter keeps its local IP address
- A PVOutput API key and system ID
- Network access from the Pi to each inverter and outbound HTTPS access to PVOutput

The uploader uses only Python's standard library. It does not expose a listening network service.

## Data handling

The parser uses the newline-delimited response format in `spec/home.cgi`. In this format it reads power from field 10, daily energy from field 11, and status from field 12. It applies the decimal correction used by `zever_local`, so a raw `8.9` becomes `8.09 kWh`. The fixture uses synthetic identifiers.

The uploader sends the sum of daily energy as PVOutput `v1` in Wh and the sum of current power as `v2` in W. It uses the Pi's local date and time. Set the PVOutput system's status interval to five minutes.

When every inverter is unreachable, the run is treated as an expected no-sun condition and skips the upload. If only some inverters are reachable, the run logs an error and skips the upload. Invalid responses also stop the upload. PVOutput upload failures are logged and retried on the next timer run.

## Configuration

Copy `config.example.ini` to the service user's private config directory and edit it:

```bash
install -d -m 700 ~/.config/pv-uploader
cp config.example.ini ~/.config/pv-uploader/config.ini
chmod 600 ~/.config/pv-uploader/config.ini
nano ~/.config/pv-uploader/config.ini
```

Enter the real PVOutput values and both DHCP-reserved inverter IP addresses. The configuration is ignored by Git. Never commit the real config file or put API keys in the service file.

## Install and run

Clone this repository into `/home/PI-GEBRUIKER/pv-uploader`, replacing `PI-GEBRUIKER` with the Linux account that owns the config file. Install `git` first if needed.

Copy `systemd/pv-uploader.service` and `systemd/pv-uploader.timer` into `/etc/systemd/system/`. In the service file, replace both occurrences of `PI-GEBRUIKER` with that Linux account name. Then enable the timer:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pv-uploader.timer
```

The timer starts at five-minute clock boundaries and catches up with one run after downtime. The service runs as the configured Linux account and reads that account's `~/.config/pv-uploader/config.ini`.

To run one upload immediately:

```bash
sudo systemctl start pv-uploader.service
```

This sends a real status if the configuration contains a valid PVOutput key and both inverters respond.

## Tests

Run the local parser tests without network access:

```bash
python3 -m unittest discover -s tests -v
```

The tests use only the sanitized fixture and do not contact PVOutput.

## Maintenance and logs

Check when the timer will run next:

```bash
systemctl list-timers pv-uploader.timer
```

Check timer and service status:

```bash
systemctl status pv-uploader.timer
systemctl status pv-uploader.service
```

View recent service logs or follow new log lines:

```bash
journalctl -u pv-uploader.service -n 50
journalctl -u pv-uploader.service -f
```

After changing Python code, the next timer run uses the changed file. After changing a systemd unit, reload systemd:

```bash
sudo systemctl daemon-reload
```

To update the code deliberately, review repository changes first, then run `git pull` in the clone. The timer never updates or executes newly fetched code by itself. Keep Raspberry Pi OS updated with `sudo apt update` and `sudo apt full-upgrade` within its current supported release.
