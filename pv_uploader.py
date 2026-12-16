#!/usr/bin/env python3
"""Read two or more local ZeverSolar inverters and upload their totals."""

from __future__ import annotations

import configparser
import ipaddress
import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


LOGGER = logging.getLogger("pv_uploader")
CONFIG_PATH = Path.home() / ".config" / "pv-uploader" / "config.ini"
PVOUTPUT_URL = "https://pvoutput.org/service/r2/addstatus.jsp"
INVERTER_TIMEOUT_SECONDS = 5
PVOUTPUT_TIMEOUT_SECONDS = 10


class InverterUnavailable(Exception):
    """The inverter did not answer over the network."""


class InvalidInverterResponse(Exception):
    """The inverter answered, but its response could not be trusted."""


@dataclass(frozen=True)
class InverterReading:
    power_w: int
    energy_today_wh: int


def load_config(path: Path = CONFIG_PATH) -> tuple[str, str, list[str]]:
    parser = configparser.ConfigParser()
    if not parser.read(path):
        raise ValueError(f"Configuratiebestand niet gevonden of niet leesbaar: {path}")

    try:
        api_key = parser.get("pvoutput", "api_key").strip()
        system_id = parser.get("pvoutput", "system_id").strip()
        inverter_ips = [
            value.strip()
            for value in parser.get("inverters", "ips").split(",")
            if value.strip()
        ]
    except (configparser.Error, KeyError) as error:
        raise ValueError("Configuratie mist een verplichte sectie of waarde") from error

    if not api_key or not system_id:
        raise ValueError("pvoutput.api_key en pvoutput.system_id mogen niet leeg zijn")
    if len(inverter_ips) < 2:
        raise ValueError("Vul minstens twee inverter-IP-adressen in")

    for address in inverter_ips:
        try:
            ipaddress.ip_address(address)
        except ValueError as error:
            raise ValueError(f"Ongeldig IP-adres in configuratie: {address}") from error

    if len(set(inverter_ips)) != len(inverter_ips):
        raise ValueError("Een inverter-IP-adres staat meerdere keren in de configuratie")

    return api_key, system_id, inverter_ips


def correct_energy_decimal(value: str) -> str:
    """Apply the decimal correction used by zever_local to raw home.cgi data."""
    if len(value) >= 2 and value[-2] == ".":
        return value[:-1] + "0" + value[-1]
    return value


def parse_inverter_response(body: str) -> InverterReading:
    """Parse the newline-delimited response represented by the supplied fixture."""
    fields = body.strip().splitlines()
    if len(fields) < 14:
        raise InvalidInverterResponse("Antwoord bevat minder velden dan verwacht")

    try:
        # Validate the inverter timestamp shape even though PVOutput uses Pi time.
        datetime.strptime(fields[6], "%H:%M %d/%m/%Y")
        power = Decimal(fields[10])
        energy_kwh = Decimal(correct_energy_decimal(fields[11]))
    except (InvalidOperation, ValueError) as error:
        raise InvalidInverterResponse("Vermogen, dagopbrengst of tijd is ongeldig") from error

    if fields[12].strip().casefold() != "ok":
        raise InvalidInverterResponse(f"Omvormerstatus is {fields[12].strip()!r}")
    if power < 0 or energy_kwh < 0:
        raise InvalidInverterResponse("Vermogen en dagopbrengst moeten niet-negatief zijn")

    power_w = int(power.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    energy_today_wh = int(
        (energy_kwh * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    return InverterReading(power_w=power_w, energy_today_wh=energy_today_wh)


def read_inverter(ip_address: str) -> InverterReading:
    url = f"http://{ip_address}/home.cgi"
    try:
        with urlopen(url, timeout=INVERTER_TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8")
    except HTTPError as error:
        raise InvalidInverterResponse(f"HTTP-status {error.code}") from error
    except (URLError, TimeoutError, ConnectionError, OSError) as error:
        raise InverterUnavailable(str(error)) from error

    return parse_inverter_response(body)


def upload_status(api_key: str, system_id: str, energy_wh: int, power_w: int) -> None:
    now = datetime.now().astimezone()
    values = urlencode(
        {
            "d": now.strftime("%Y%m%d"),
            "t": now.strftime("%H:%M"),
            "v1": energy_wh,
            "v2": power_w,
        }
    ).encode("ascii")
    request = Request(
        PVOUTPUT_URL,
        data=values,
        headers={
            "X-Pvoutput-Apikey": api_key,
            "X-Pvoutput-SystemId": system_id,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=PVOUTPUT_TIMEOUT_SECONDS) as response:
            response.read()
    except HTTPError as error:
        raise RuntimeError(f"PVOutput gaf HTTP-status {error.code}") from error
    except (URLError, TimeoutError, ConnectionError, OSError) as error:
        raise RuntimeError(f"PVOutput is niet bereikbaar: {error}") from error


def run() -> int:
    config_path = Path(os.environ.get("PV_UPLOADER_CONFIG", CONFIG_PATH))
    try:
        api_key, system_id, inverter_ips = load_config(config_path)
    except ValueError as error:
        LOGGER.error("Configuratiefout: %s", error)
        return 2

    readings: list[InverterReading] = []
    unavailable: list[str] = []
    invalid: list[tuple[str, str]] = []

    for ip_address in inverter_ips:
        try:
            readings.append(read_inverter(ip_address))
        except InverterUnavailable:
            unavailable.append(ip_address)
        except InvalidInverterResponse as error:
            invalid.append((ip_address, str(error)))

    if invalid:
        details = ", ".join(f"{ip}: {reason}" for ip, reason in invalid)
        LOGGER.error("Ongeldige omvormerrespons, geen upload: %s", details)
        return 1

    if not readings:
        LOGGER.info("Geen omvormers bereikbaar; geen upload (verwacht bij geen zon)")
        return 0

    if unavailable:
        LOGGER.error(
            "Niet alle omvormers bereikbaar, geen upload. Niet bereikbaar: %s",
            ", ".join(unavailable),
        )
        return 1

    total_energy_wh = sum(reading.energy_today_wh for reading in readings)
    total_power_w = sum(reading.power_w for reading in readings)

    try:
        upload_status(api_key, system_id, total_energy_wh, total_power_w)
    except RuntimeError as error:
        LOGGER.error("Upload mislukt: %s", error)
        return 1

    LOGGER.info(
        "Gecombineerde status geüpload: %d Wh, %d W",
        total_energy_wh,
        total_power_w,
    )
    return 0


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    sys.exit(run())
