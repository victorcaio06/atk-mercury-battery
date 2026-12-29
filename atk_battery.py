#!/usr/bin/env python3
"""Mostra a porcentagem da bateria do fone ATK Mercury I (dongle USB 373b:107c).

O dongle recebe comandos por um feature report HID (ID 0xAA, 64 bytes):
  AA 01                      versão do firmware do fone
  AA 03 00 01 04 <endereço>  lê 4 bytes da memória do fone

O endereço da bateria só foi confirmado nos firmwares 0007 e 0103. Por isso a
versão e o ponteiro da estrutura de energia são conferidos antes da leitura.
"""
import argparse
import fcntl
import os
import sys
import time
from pathlib import Path

HID_ID = "0003:0000373B:0000107C"
VENDOR_USAGE = bytes.fromhex("0622ff0901")  # usage page FF22, usage 1

REPORT_ID = 0xAA
REPORT_LENGTH = 64
REPLY_DELAY = 0.3

SUPPORTED_FIRMWARES = ("00000007", "00000103")
POWER_POINTER_ADDRESS = 0x0100FE94
POWER_POINTER = 0x0100FE5C
CAPACITY_ADDRESS = 0x0100FE78


class BatteryError(Exception):
    pass


def find_device(sysfs=Path("/sys/class/hidraw")):
    for entry in sorted(sysfs.glob("hidraw*")):
        if f"HID_ID={HID_ID}" not in (entry / "device/uevent").read_text().splitlines():
            continue
        if VENDOR_USAGE in (entry / "device/report_descriptor").read_bytes():
            return Path("/dev", entry.name)
    raise BatteryError("Dongle do ATK Mercury I não encontrado.")


def _ioctl_code(number):
    # _IOC(_IOC_READ | _IOC_WRITE, 'H', number, REPORT_LENGTH)
    return (3 << 30) | (REPORT_LENGTH << 16) | (ord("H") << 8) | number


def hidraw_query(fd):
    def query(request):
        fcntl.ioctl(fd, _ioctl_code(0x06), request)  # HIDIOCSFEATURE
        time.sleep(REPLY_DELAY)
        reply = bytearray(REPORT_LENGTH)
        reply[0] = REPORT_ID
        fcntl.ioctl(fd, _ioctl_code(0x07), reply)  # HIDIOCGFEATURE
        return bytes(reply)

    return query


def _request(*data):
    return bytes([REPORT_ID, *data]).ljust(REPORT_LENGTH, b"\0")


def _read_memory(query, address):
    reply = query(_request(0x03, 0x00, 0x01, 0x04, *address.to_bytes(4, "big")))
    if reply[:3] != bytes([REPORT_ID, 0x03, 0x04]):
        raise BatteryError("O fone não respondeu. Ele está ligado?")
    return int.from_bytes(reply[3:7], "little")


def read_battery(query):
    version = query(_request(0x01))
    if version[:2] != bytes([REPORT_ID, 0x01]):
        raise BatteryError("O fone não respondeu. Ele está ligado?")
    firmware = version[2:6].hex()
    if firmware not in SUPPORTED_FIRMWARES:
        raise BatteryError(f"Firmware do fone não suportado: {firmware}")

    if _read_memory(query, POWER_POINTER_ADDRESS) != POWER_POINTER:
        raise BatteryError("Estrutura de bateria não reconhecida.")

    capacity = _read_memory(query, CAPACITY_ADDRESS)
    if capacity > 100:
        raise BatteryError(f"Valor de bateria inválido: {capacity}")
    return capacity


def get_level():
    try:
        fd = os.open(find_device(), os.O_RDWR)
        try:
            return read_battery(hidraw_query(fd))
        finally:
            os.close(fd)
    except PermissionError as error:
        raise BatteryError(
            f"Sem permissão para abrir {error.filename}. Instale a regra udev (veja o README)."
        ) from error
    except BrokenPipeError as error:  # o dongle recusou o comando
        raise BatteryError("O fone não respondeu. Ele está ligado?") from error
    except OSError as error:
        raise BatteryError(f"Falha ao falar com o dongle: {error.strerror}") from error


def main():
    parser = argparse.ArgumentParser(description="Bateria do fone ATK Mercury I")
    parser.add_argument("-q", "--quiet", action="store_true", help="mostra só o número")
    args = parser.parse_args()

    try:
        level = get_level()
    except BatteryError as error:
        sys.exit(str(error))

    print(level if args.quiet else f"ATK Mercury I: {level}%")


if __name__ == "__main__":
    main()
