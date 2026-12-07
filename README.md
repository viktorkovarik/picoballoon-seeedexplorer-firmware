# picoballoon-seeedexplorer-firmware

Picoballoon probe based on a swappable **Seeed Studio XIAO** module (primary target: XIAO nRF52840),
derived from [PiVoyager](https://github.com/viktorkovarik/picoballoon-pivoyager-firmware): round Ø60 mm board,
2× 10 F supercapacitors in series charged from a solar panel, NiceRF LoRa1262 (SX1262 + TCXO) 868 MHz, BME680.

Status: hardware planning. See [docs/HW_PLAN.md](docs/HW_PLAN.md) (in Czech) for the power architecture
(TPS63900 buck-boost straight into the XIAO 3V3 pin, supervisor + MCU power hold), XIAO pin assignment that
works across XIAO variants, sleep current comparison of XIAO boards and the KiCad/JLCPCB workflow.

Firmware will follow once the hardware is settled.
