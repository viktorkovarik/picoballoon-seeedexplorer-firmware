"""Generate the SeeedExplorer KiCad project (schematic + project symbol/footprint libraries).

    python3 -I gen_seeedexplorer.py <output-project-dir>

Design: docs/HW_PLAN.md. Nets are defined per part pin in PARTS below (the single source of truth);
the schematic is label-based (one net label per connected pin, no-connect flags on the rest).
Mechanical footprints (supercaps, solar pads, holes) are copied from the PiVoyager KiCad project.
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import font, pin, prop, rename_lib_symbol, uid  # noqa: E402
from sexp import Str, dump, load_symbol, symbol_pins  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KI = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/'
SYM, FP = KI + 'symbols/', KI + 'footprints/'
XIAO = os.path.expanduser('~/Documents/OPL_Kicad_Library/Seeed Studio XIAO Series Library/')
LIB = PROJECT = 'seeedexplorer'

R0603, C0603, C0805 = 'Resistor_SMD/R_0603_1608Metric', 'Capacitor_SMD/C_0603_1608Metric', 'Capacitor_SMD/C_0805_2012Metric'

# ref: (symbol (lib, name) | 'xiao' | 'gen:<name>', value, footprint 'Folder/name' | 'piv/name' | 'xiao/name',
#       LCSC, description, {pin: net})
PARTS = {
    # ---- MCU (hand-soldered, castellated pads only; bottom pads 15-22 unused and masked)
    'U1': ('xiao', 'XIAO nRF52840', 'xiao/XIAO-nRF52840-SMD', '',
           'Seeed Studio XIAO (any variant with the same 14-pin footprint), hand-soldered',
           {'1': 'PWR_HOLD', '2': 'VCAP_SENSE', '3': 'LORA_DIO1', '4': 'LORA_NSS', '5': 'I2C_SDA', '6': 'I2C_SCL',
            '7': 'LORA_RST', '8': 'LORA_BUSY', '9': 'SPI_SCK', '10': 'SPI_MISO', '11': 'SPI_MOSI',
            '12': 'XIAO_3V3', '13': 'GND', '14': 'XIAO_5V'}),
    # ---- solar input and storage
    'J1': (('Connector_Generic', 'Conn_01x01'), 'SOLAR+', 'piv/SolderPad_D4.0mm_Drill3.0mm', '', 'Solar panel + wire pad', {'1': 'SOLAR_IN'}),
    'J2': (('Connector_Generic', 'Conn_01x01'), 'SOLAR-', 'piv/SolderPad_D4.0mm_Drill3.0mm', '', 'Solar panel - wire pad', {'1': 'GND'}),
    'D1': (('Device', 'D_Schottky'), 'BAT54W', 'Diode_SMD/D_SOD-123', 'C7502705',
           'Solar reverse-current diode, low leakage; B5819W (C8598, same footprint) if the panel gives > 150 mA',
           {'1': 'VCAP', '2': 'SOLAR_IN'}),
    'C1': (('Device', 'C_Polarized'), '10F 2.7V', 'piv/CP_Radial_D10.0mm_P5.00mm_EasyEDA', '', 'Supercapacitor HCC 2.7V 10F (hand-soldered)', {'1': 'VCAP', '2': 'VMID'}),
    'C2': (('Device', 'C_Polarized'), '10F 2.7V', 'piv/CP_Radial_D10.0mm_P5.00mm_EasyEDA', '', 'Supercapacitor HCC 2.7V 10F (hand-soldered)', {'1': 'VMID', '2': 'GND'}),
    'C3': (('Device', 'C'), '22u', C0805, 'C45783', 'TPS63900 input capacitor', {'1': 'VCAP', '2': 'GND'}),
    'C4': (('Device', 'C'), '100n', C0603, 'C14663', 'TPS63900 input HF decoupling', {'1': 'VCAP', '2': 'GND'}),
    # ---- buck-boost 1.8-5.5 V -> 3.3 V (SEL tied to EN, high whenever enabled: VO(2) = 3.3 V, unlimited input
    #      current via CFG1 36.5k / CFG2 0R; CFG3 = GND)
    'U2': (('Regulator_Switching', 'TPS63900'), 'TPS63900', 'Package_SON/WSON-10-1EP_2.5x2.5mm_P0.5mm_EP1.2x2mm', 'C1518762',
           'Buck-boost 1.8-5.5 V in, 3.3 V out, Iq 75 nA',
           {'1': 'EN', '2': 'EN', '3': 'CFG1', '4': 'GND', '5': 'GND', '6': '3V3', '7': 'LX2', '8': 'GND',
            '9': 'LX1', '10': 'VCAP', '11': 'GND'}),
    'L1': (('Device', 'L'), '2.2u', 'Inductor_SMD/L_1008_2520Metric', 'C92925', 'MAMK2520T2R2M 2.2 uH, Isat 1.9 A, 117 mOhm',
           {'1': 'LX1', '2': 'LX2'}),
    'R1': (('Device', 'R'), '36.5k 1%', R0603, 'C23029', 'TPS63900 CFG1: VO(2) = 3.3 V, with CFG2 = 0R: no input current limit',
           {'1': 'CFG1', '2': 'GND'}),
    'C5': (('Device', 'C'), '22u', C0805, 'C45783', 'TPS63900 output capacitor', {'1': '3V3', '2': 'GND'}),
    'C6': (('Device', 'C'), '22u', C0805, 'C45783', 'TPS63900 output capacitor', {'1': '3V3', '2': 'GND'}),
    # ---- start-up / power hold
    'U3': ('gen:TPS3840PL', 'TPS3840PL30', 'Package_TO_SOT_SMD/SOT-23-5', 'C2860959',
           'Voltage supervisor 3.0 V (+100 mV hyst.), push-pull active-low RESET = VCAP_OK, Iq 300 nA',
           {'1': 'VCAP_OK', '2': 'VCAP', '3': 'GND'}),
    'D2': (('Diode', 'BAT54C'), 'BAT54C', 'Package_TO_SOT_SMD/SOT-23', 'C37704', 'EN = VCAP_OK OR PWR_HOLD',
           {'1': 'VCAP_OK', '2': 'PWR_HOLD', '3': 'EN'}),
    'R2': (('Device', 'R'), '10M', R0603, 'C7250', 'EN pull-down', {'1': 'EN', '2': 'GND'}),
    # ---- VCAP measurement (1/2 divider, ~0.26 uA at 5.2 V; C feeds the ADC sample & hold)
    'R3': (('Device', 'R'), '10M', R0603, 'C7250', 'VCAP divider top', {'1': 'VCAP', '2': 'VCAP_SENSE'}),
    'R4': (('Device', 'R'), '10M', R0603, 'C7250', 'VCAP divider bottom', {'1': 'VCAP_SENSE', '2': 'GND'}),
    'C7': (('Device', 'C'), '100n', C0603, 'C14663', 'ADC reservoir', {'1': 'VCAP_SENSE', '2': 'GND'}),
    # ---- XIAO supply jumpers
    'JP1': (('Jumper', 'SolderJumper_2_Bridged'), '3V3 XIAO', 'Jumper/SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm', '',
            'Cut to measure the XIAO current / to program over USB without the regulator', {'1': '3V3', '2': 'XIAO_3V3'}),
    'JP2': (('Jumper', 'SolderJumper_2_Open'), 'VCAP-5V', 'Jumper/SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', '',
            'Option: VCAP into the XIAO 5V pin (onboard regulator path), open by default', {'1': 'VCAP', '2': 'XIAO_5V'}),
    # ---- radio
    'U4': ('gen:LoRa1262', 'LoRa1262-868', 'RF_Module/HOPERF_RFM9XW_SMD', '',  # LCSC C5356644, hand-soldered
           'NiceRF LoRa1262-868 (hand-soldered), SX1262 + 0.5 ppm TCXO (DIO3 = TCXO control, DIO2 = RF switch inside the module). '
           'Same 16x16 mm / 2 mm pitch package and pin numbers as RFM95W; RFM95W fits with JP3 on 2-3',
           {'1': 'GND', '2': 'SPI_MISO', '3': 'SPI_MOSI', '4': 'SPI_SCK', '5': 'LORA_NSS', '6': 'LORA_RST',
            '8': 'GND', '10': 'GND',  # 9 ANT: antenna wire soldered straight onto the module pad
            '13': '3V3', '14': 'LORA_P14', '15': 'LORA_DIO1',
            '16': 'LORA_P16'}),
    'JP3': (('Jumper', 'SolderJumper_3_Bridged12'), 'BUSY/DIO0', 'Jumper/SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm', '',
            'D7 to module pin 16 (LoRa1262 BUSY, default 1-2) or pin 14 (RFM95W DIO0, cut 1-2 and bridge 2-3)',
            {'1': 'LORA_P16', '2': 'LORA_BUSY', '3': 'LORA_P14'}),
    'C8': (('Device', 'C'), '10u', C0603, 'C19702', 'LoRa module bulk (TX current)', {'1': '3V3', '2': 'GND'}),
    'C9': (('Device', 'C'), '100n', C0603, 'C14663', 'LoRa module decoupling', {'1': '3V3', '2': 'GND'}),
    'R5': (('Device', 'R'), '10k DNP', R0603, 'C25804', 'NRESET pull-up, not fitted: SX127x/SX126x NRESET is driven by the chip during POR; footprint only', {'1': '3V3', '2': 'LORA_RST'}),
    'R6': (('Device', 'R'), '1M', R0603, 'C22935', 'NSS pull-up (radio off the bus during MCU boot)', {'1': '3V3', '2': 'LORA_NSS'}),
    # ---- sensors (both JLC Economic PCBA; Bosch LGA parts like BME280/BME690 are "Standard Only")
    # BMP388 (TOKMAS clone, C54582187): pressure + temperature, Bosch BMP3 register map, I2C 0x76 (SDO = GND),
    # CSB = VDDIO selects I2C. Spec 300-1100 hPa; Bosch-type sensors keep reading below that (less accurate).
    'U5': ('gen:BMP388', 'BMP388', 'own/TOKMAS_BMP388_LGA-10_2x2mm_P0.5mm', 'C54582187',
           'TOKMAS BMP388 barometric pressure sensor, LGA-10 2x2 mm, I2C 0x76',
           {'1': '3V3', '2': 'I2C_SCL', '3': 'GND', '4': 'I2C_SDA', '5': 'GND', '6': '3V3', '8': 'GND', '9': 'GND', '10': '3V3'}),
    'C10': (('Device', 'C'), '100n', C0603, 'C14663', 'BMP388 decoupling', {'1': '3V3', '2': 'GND'}),
    # SHT40-AD1B: temperature + humidity, I2C 0x44 (central pad optional per Sensirion, not used)
    'U6': (('Sensor_Humidity', 'SHT4x'), 'SHT40-AD1B', 'Sensor_Humidity/Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad',
           'C2848306', 'Sensirion SHT40-AD1B temperature + humidity, I2C 0x44',
           {'1': 'I2C_SDA', '2': 'I2C_SCL', '3': '3V3', '4': 'GND'}),
    'C11': (('Device', 'C'), '100n', C0603, 'C14663', 'SHT40 decoupling', {'1': '3V3', '2': 'GND'}),
    'R7': (('Device', 'R'), '10k', R0603, 'C25804', 'I2C SDA pull-up', {'1': '3V3', '2': 'I2C_SDA'}),
    'R8': (('Device', 'R'), '10k', R0603, 'C25804', 'I2C SCL pull-up', {'1': '3V3', '2': 'I2C_SCL'}),
    # ---- test points
    'TP1': (('Connector', 'TestPoint'), 'VCAP', 'TestPoint/TestPoint_Pad_D1.0mm', '', '', {'1': 'VCAP'}),
    'TP2': (('Connector', 'TestPoint'), 'VMID', 'TestPoint/TestPoint_Pad_D1.0mm', '', '', {'1': 'VMID'}),
    'TP3': (('Connector', 'TestPoint'), '3V3', 'TestPoint/TestPoint_Pad_D1.0mm', '', '', {'1': '3V3'}),
    'TP4': (('Connector', 'TestPoint'), 'EN', 'TestPoint/TestPoint_Pad_D1.0mm', '', '', {'1': 'EN'}),
    'TP5': (('Connector', 'TestPoint'), 'GND', 'TestPoint/TestPoint_Pad_D1.0mm', '', '', {'1': 'GND'}),
}
# board-only parts (no symbol): mounting holes, positions in the board script
PWR_FLAGS = ['GND', 'VCAP', 'SOLAR_IN']
DNP = {'JP2', 'R5'}  # footprint on the board, not fitted

# schematic placement (mm, A3), grouped by function
SLOTS = {
    'J1': (30, 50), 'D1': (55, 50), 'J2': (30, 75), 'C1': (85, 45), 'C2': (85, 70), 'C3': (105, 50), 'C4': (120, 50),
    'TP1': (105, 30), 'TP2': (120, 30),
    'U2': (170, 60), 'L1': (170, 30), 'R1': (205, 75), 'C5': (225, 50), 'C6': (240, 50), 'TP3': (225, 30), 'JP1': (260, 50),
    'U3': (60, 125), 'D2': (100, 125), 'R2': (125, 135), 'TP4': (125, 115), 'JP2': (260, 75),
    'R3': (160, 120), 'R4': (160, 140), 'C7': (180, 140),
    'U1': (75, 210), 'U4': (180, 210), 'JP3': (150, 245), 'C8': (225, 200), 'C9': (240, 200), 'R5': (225, 225), 'R6': (240, 225),
    'U5': (310, 125), 'C10': (335, 100), 'U6': (370, 125), 'C11': (390, 100), 'R7': (300, 170), 'R8': (320, 170), 'TP5': (350, 170),
}
GROUPS = [((15, 15, 140, 95), 'Solar input + supercapacitors (2x 10 F series, max ~5.2 V)'),
          ((145, 15, 285, 95), 'Buck-boost TPS63900: VCAP 1.8-5.5 V -> 3V3'),
          ((15, 100, 140, 150), 'Start-up: TPS3840 (VCAP >= 3.0 V) OR PWR_HOLD -> EN'),
          ((145, 100, 200, 150), 'VCAP measurement (ADC on D1)'),
          ((15, 160, 285, 260), 'XIAO + LoRa1262 (SX1262, TCXO); D-pin map works on all XIAO variants, see HW_PLAN.md'),
          ((290, 85, 400, 185), 'BMP388 (0x76) + SHT40 (0x44), I2C')]


def tps3840_symbol():
    pins = [pin('output', 10.16, 2.54, 180, '~{RESET}', 1), pin('power_in', 0, 10.16, 270, 'VDD', 2),
            pin('power_in', 0, -10.16, 90, 'GND', 3), pin('input', -10.16, 2.54, 0, '~{MR}', 4),
            pin('passive', -10.16, -2.54, 0, 'CT', 5)]
    body = ['symbol', Str('TPS3840PL_0_1'), ['rectangle', ['start', -7.62, 7.62], ['end', 7.62, -7.62],
                                              ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]
    return ['symbol', Str('TPS3840PL'), ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', 'U', 0, 12.7), prop('Value', 'TPS3840PL', 0, -12.7),
            prop('Footprint', 'Package_TO_SOT_SMD:SOT-23-5', 0, 0, True), prop('Datasheet', 'https://www.ti.com/lit/ds/symlink/tps3840-q1.pdf', 0, 0, True),
            prop('Description', 'Nano-power voltage supervisor, push-pull active-low, SOT-23-5 (1 RESET, 2 VDD, 3 GND, 4 MR, 5 CT)', 0, 0, True),
            body, ['symbol', Str('TPS3840PL_1_1')] + pins]


def strip_zones(text):
    out, i = [], 0
    while True:
        j = text.find('\t(zone', i)
        if j < 0:
            return ''.join(out) + text[i:]
        out.append(text[i:j])
        depth, k = 0, j + 1
        while True:
            depth += {'(': 1, ')': -1}.get(text[k], 0)
            k += 1
            if depth == 0:
                break
        i = k + 1 if text[k:k + 1] == '\n' else k


def xiao_footprint(name):
    """OPL XIAO SMD footprint; bottom pads 15+ unused: copper only (no mask opening, no paste)."""
    text = open(XIAO + name + '.kicad_mod').read()
    return re.sub(r'(\(pad "(?:1[5-9]|2[0-9])" smd .*?\(layers )"F.Cu" "F.Paste" "F.Mask"\)', r'\1"F.Cu")', text, flags=re.S)


def bmp388_symbol():
    """TOKMAS BMP388 (datasheet ch. 8.1, Table 11)."""
    L = [(1, 'VDDIO', 'power_in'), (10, 'VDD', 'power_in'), (6, 'CSB', 'input'), (7, 'NC', 'no_connect')]
    R = [(2, 'SCL', 'input'), (4, 'SDA', 'bidirectional'), (5, 'SDO', 'passive')]
    pins = [pin(t, -12.7, 5.08 - 2.54 * i, 0, n, num) for i, (num, n, t) in enumerate(L)]
    pins += [pin(t, 12.7, 5.08 - 2.54 * i, 180, n, num) for i, (num, n, t) in enumerate(R)]
    pins += [pin('power_in', -2.54, -10.16, 90, 'GND', 3), pin('passive', 0, -10.16, 90, 'GND', 8, hidden_name=True),
             pin('passive', 2.54, -10.16, 90, 'GND', 9, hidden_name=True)]
    body = ['symbol', Str('BMP388_0_1'), ['rectangle', ['start', -10.16, 7.62], ['end', 10.16, -7.62],
                                           ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]
    return ['symbol', Str('BMP388'), ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', 'U', 0, 10.16), prop('Value', 'BMP388', 0, -12.7),
            prop('Footprint', 'seeedexplorer:TOKMAS_BMP388_LGA-10_2x2mm_P0.5mm', 0, 0, True),
            prop('Datasheet', 'https://www.lcsc.com/datasheet/C54582187.pdf', 0, 0, True),
            prop('Description', 'TOKMAS BMP388 pressure sensor, LGA-10 2x2 mm (I2C/SPI)', 0, 0, True),
            body, ['symbol', Str('BMP388_1_1')] + pins]


def lora1262_symbol():
    """NiceRF LoRa1262 (datasheet V2.1, pin table section 8)."""
    L = [(2, 'MISO', 'output'), (3, 'MOSI', 'input'), (4, 'SCK', 'input'), (5, 'NSS', 'input'), (6, 'NRESET', 'input')]
    R = [(9, 'ANT', 'bidirectional'), (15, 'DIO1', 'output'), (16, 'BUSY', 'output'), (11, 'DIO3/TCXO', 'passive'),
         (14, 'NC(DIO0)', 'passive'), (7, 'NC', 'no_connect'), (12, 'NC', 'no_connect')]
    pins = [pin(t, -12.7, 7.62 - 2.54 * i, 0, n, num) for i, (num, n, t) in enumerate(L)]
    pins += [pin(t, 12.7, 7.62 - 2.54 * i, 180, n, num) for i, (num, n, t) in enumerate(R)]
    pins += [pin('power_in', 0, 15.24, 270, 'VCC', 13), pin('power_in', -2.54, -15.24, 90, 'GND', 1),
             pin('passive', 0, -15.24, 90, 'GND', 8, hidden_name=True), pin('passive', 2.54, -15.24, 90, 'GND', 10, hidden_name=True)]
    body = ['symbol', Str('LoRa1262_0_1'), ['rectangle', ['start', -10.16, 12.7], ['end', 10.16, -12.7],
                                             ['stroke', ['width', 0.254], ['type', 'default']], ['fill', ['type', 'background']]]]
    return ['symbol', Str('LoRa1262'), ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', 'U', 0, 17.78), prop('Value', 'LoRa1262', 0, -17.78),
            prop('Footprint', 'RF_Module:HOPERF_RFM9XW_SMD', 0, 0, True), prop('Datasheet', 'https://www.nicerf.com', 0, 0, True),
            prop('Description', 'NiceRF LoRa1262 SX1262 LoRa module, TCXO, 16x16 mm SMD-16', 0, 0, True),
            body, ['symbol', Str('LoRa1262_1_1')] + pins]


def load(src):
    if src == 'xiao':
        return 'XIAO-nRF52840-SMD', load_symbol(XIAO + 'Seeed_Studio_XIAO_Series.kicad_sym', 'XIAO-nRF52840-SMD')
    if src == 'gen:TPS3840PL':
        return 'TPS3840PL', tps3840_symbol()
    if src == 'gen:BMP388':
        return 'BMP388', bmp388_symbol()
    if src == 'gen:LoRa1262':
        return 'LoRa1262', lora1262_symbol()
    return src[1], load_symbol(SYM + src[0] + '.kicad_sym', src[1])


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    syms, base = {}, {}
    for ref, (src, *_r) in PARTS.items():
        name, s = load(src)
        syms[ref] = name
        base.setdefault(name, s)
    base['PWR_FLAG'] = load_symbol(SYM + 'power.kicad_sym', 'PWR_FLAG')
    # every net pin must exist on its symbol
    for ref, (_s, _v, _f, _l, _d, nets) in PARTS.items():
        nums = {p[0] for p in symbol_pins(base[syms[ref]])}
        assert set(nets) <= nums, (ref, set(nets) - nums)

    symlib = ['kicad_symbol_lib', ['version', 20241209], ['generator', Str('seeedexplorer-gen')]]
    for name, s in base.items():
        symlib.append(rename_lib_symbol(s, name))
    open(os.path.join(outdir, LIB + '.kicad_sym'), 'w').write(dump(symlib) + '\n')

    pretty = os.path.join(outdir, LIB + '.pretty')
    shutil.rmtree(pretty, ignore_errors=True)
    os.makedirs(pretty)
    for ref, (_s, _v, fp, *_r) in PARTS.items():
        folder, name = fp.split('/')
        if folder == 'xiao':
            open(os.path.join(pretty, name + '.kicad_mod'), 'w').write(xiao_footprint(name))
        elif folder == 'own':
            shutil.copy(os.path.join(HERE, 'footprints', name + '.kicad_mod'), pretty)
        elif folder == 'piv':
            shutil.copy(os.path.join(HERE, 'pivoyager_footprints', name + '.kicad_mod'), pretty)
        else:
            text = open(FP + folder + '.pretty/' + name + '.kicad_mod').read()
            if name.startswith('Sensirion_'):
                # drop the no-copper zone under the SHT4x body: it covers the inner pad halves, so Freerouting
                # cannot reach the pads; tracks leave the pads outwards anyway
                text = strip_zones(text)
            open(os.path.join(pretty, name + '.kicad_mod'), 'w').write(text)
    shutil.copy(os.path.join(HERE, 'pivoyager_footprints', 'MountingHole_2.0mm_NPTH.kicad_mod'), pretty)
    open(os.path.join(outdir, 'sym-lib-table'), 'w').write(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")(options "")(descr "SeeedExplorer project symbols"))\n)\n' % (LIB, LIB))
    open(os.path.join(outdir, 'fp-lib-table'), 'w').write(
        '(fp_lib_table\n\t(version 7)\n\t(lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")(options "")(descr "SeeedExplorer project footprints"))\n)\n' % (LIB, LIB))

    sheet = str(uid())
    sch = ['kicad_sch', ['version', 20250114], ['generator', Str('eeschema')], ['generator_version', Str('10.0')],
           ['uuid', Str(sheet)], ['paper', Str('A3')],
           ['title_block', ['title', Str('SeeedExplorer')], ['rev', Str('0.1')],
            ['comment', 1, Str('Generated by hw/kicad/tools/gen_seeedexplorer.py, design notes in docs/HW_PLAN.md')]]]
    sch.append(['lib_symbols'] + [rename_lib_symbol(s, LIB + ':' + n) for n, s in base.items()])
    for (x0, y0, x1, y1), title in GROUPS:
        sch.append(['rectangle', ['start', x0, y0], ['end', x1, y1], ['stroke', ['width', 0.2], ['type', 'dash']],
                    ['fill', ['type', 'none']], ['uuid', uid()]])
        sch.append(['text', Str(title), ['exclude_from_sim', 'no'], ['at', x0 + 2, y0 + 4, 0],
                    ['effects', ['font', ['size', 2, 2], ['bold', 'yes']], ['justify', 'left', 'bottom']], ['uuid', uid()]])
    labels, nocons = [], []
    for ref, (src, value, fp, lcsc, descr, nets) in PARTS.items():
        name = syms[ref]
        X, Y = (round(round(v / 2.54) * 2.54, 2) for v in SLOTS[ref])  # connection grid
        big = name in ('XIAO-nRF52840-SMD', 'LoRa1262', 'TPS63900', 'BMP388')
        inst = ['symbol', ['lib_id', Str(LIB + ':' + name)], ['at', X, Y, 0], ['unit', 1],
                ['exclude_from_sim', 'no'], ['in_bom', 'no' if ref.startswith(('TP', 'JP')) else 'yes'], ['on_board', 'yes'],
                ['dnp', 'yes' if ref in DNP else 'no'], ['uuid', uid()],
                ['property', Str('Reference'), Str(ref), ['at', X + (0 if big else 3), Y - (27 if big else 2), 0],
                 ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left'] if not big else ['justify', 'left']]],
                ['property', Str('Value'), Str(value), ['at', X + (0 if big else 3), Y + (27 if big else 2), 0],
                 ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left']]],
                ['property', Str('Footprint'), Str(LIB + ':' + fp.split('/')[1]), ['at', X, Y, 0], font(hide=True)],
                ['property', Str('Datasheet'), Str(''), ['at', X, Y, 0], font(hide=True)],
                ['property', Str('Description'), Str(descr), ['at', X, Y, 0], font(hide=True)],
                ['property', Str('LCSC'), Str(lcsc), ['at', X, Y, 0], font(hide=True)]]
        pins = symbol_pins(base[name])
        for num, *_r in pins:
            inst.append(['pin', Str(num), ['uuid', uid()]])
        inst.append(['instances', ['project', Str(PROJECT), ['path', Str('/' + sheet), ['reference', Str(ref)], ['unit', 1]]]])
        sch.append(inst)
        seen = set()
        for num, _pn, px, py in pins:
            ax, ay = round(X + px, 4), round(Y - py, 4)
            if (ax, ay) in seen:
                continue  # stacked pins (EP/GND) share one label
            seen.add((ax, ay))
            net = nets.get(num)
            if net:
                left = px < 0
                labels.append(['label', Str(net), ['at', ax, ay, 180 if left else 0], ['fields_autoplaced', 'yes'],
                               ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'right' if left else 'left', 'bottom']],
                               ['uuid', uid()]])
            else:
                nocons.append(['no_connect', ['at', ax, ay], ['uuid', uid()]])
    flag = base['PWR_FLAG']
    for i, net in enumerate(PWR_FLAGS, start=1):
        fx, fy = 299.72 + 25.4 * (i - 1), 228.6
        sch.append(['symbol', ['lib_id', Str(LIB + ':PWR_FLAG')], ['at', fx, fy, 0], ['unit', 1],
                    ['exclude_from_sim', 'no'], ['in_bom', 'no'], ['on_board', 'no'], ['dnp', 'no'], ['uuid', uid()],
                    ['property', Str('Reference'), Str('#FLG0%d' % i), ['at', fx, fy - 3.81, 0], font(hide=True)],
                    ['property', Str('Value'), Str('PWR_FLAG'), ['at', fx, fy - 5.08, 0], font()],
                    ['property', Str('Footprint'), Str(''), ['at', fx, fy, 0], font(hide=True)],
                    ['property', Str('Datasheet'), Str(''), ['at', fx, fy, 0], font(hide=True)],
                    ['pin', Str('1'), ['uuid', uid()]],
                    ['instances', ['project', Str(PROJECT), ['path', Str('/' + sheet), ['reference', Str('#FLG0%d' % i)], ['unit', 1]]]]])
        _n, _nm, px, py = symbol_pins(flag)[0]
        labels.append(['label', Str(net), ['at', fx + px, fy - py, 0], ['fields_autoplaced', 'yes'],
                       ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left', 'bottom']], ['uuid', uid()]])
    sch += labels + nocons
    sch.append(['sheet_instances', ['path', Str('/'), ['page', Str('1')]]])
    open(os.path.join(outdir, PROJECT + '.kicad_sch'), 'w').write(dump(sch) + '\n')

    pro_path = os.path.join(outdir, PROJECT + '.kicad_pro')
    pro = json.load(open(pro_path)) if os.path.exists(pro_path) else {}
    pro.setdefault('meta', {"filename": PROJECT + ".kicad_pro", "version": 3})
    pro.setdefault('board', {}).setdefault('design_settings', {})['rules'] = {
        "min_clearance": 0.15, "min_copper_edge_clearance": 0.3, "min_track_width": 0.15,
        "min_via_diameter": 0.6, "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.13}
    def nc(name, track, clearance=0.15):
        return {"name": name, "clearance": clearance, "track_width": track, "via_diameter": 0.6, "via_drill": 0.3,
                "wire_width": 6, "bus_width": 12, "line_style": 0, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25,
                "diff_pair_width": 0.2, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                "priority": 2147483647 if name == "Default" else 0}
    power = ['VCAP', 'VMID', 'SOLAR_IN', '3V3', 'XIAO_3V3', 'XIAO_5V', 'LX1', 'LX2', 'GND']
    pro['net_settings'] = {"classes": [nc("Default", 0.25), nc("Power", 0.4)], "meta": {"version": 4},
                           "net_colors": None, "netclass_assignments": None,
                           "netclass_patterns": [{"netclass": "Power", "pattern": "/" + n} for n in power]}
    pro['sheets'] = [[sheet, "Root"]]
    pro.setdefault('schematic', {})
    pro.setdefault('text_variables', {})
    json.dump(pro, open(pro_path, 'w'), indent=2)
    n = sum(len(p[5]) for p in PARTS.values())
    print('ok', len(PARTS), 'parts,', n, 'pin connections,', len(labels), 'labels,', len(nocons), 'no-connects')


if __name__ == '__main__':
    main()
