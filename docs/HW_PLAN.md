# SeeedExplorer: plán HW (v0, návrh k diskusi)

Nová sonda pro picoballoon. Vychází z PiVoyager (kulatá deska, superkondenzátory, solár, RFM95, BME680).
RP2040-Zero nahrazuje modul Seeed Studio XIAO, který lze vyměnit za jinou variantu (nRF52840, nRF54L15, ESP32-C3/C6/S3,
RP2040/RP2350, MG24, SAMD21, RA4M1). Firmware se primárně počítá pro nRF.

Stav: plán. Nic není nakreslené ani spočítané v KiCadu; čísla jsou odhady z datasheetů a fór (viz Ověřit).

---

## 1. Co zůstává z PiVoyageru a co se mění

| Blok | PiVoyager | SeeedExplorer |
|---|---|---|
| MCU | Waveshare RP2040-Zero | Seeed XIAO (14 castellated pinů, SMD na plocho, ručně pájené) |
| Rádio | RFM95W modul (SX1276) | **NiceRF LoRa1262-868** (SX1262 + TCXO 0,5 ppm, LCSC C5356644, JLC ho umí osadit). Stejné pouzdro i čísla pinů jako RFM95W, ten jde osadit jako záloha (JP3) |
| Senzor | Waveshare BME680 modul (má vlastní LDO a pull-upy, které pořád berou proud) | **BMP388 TOKMAS** (tlak, C54582187, klon Bosche) + **SHT40-AD1B** (teplota/vlhkost, C2848306), oba osadí JLC v Economic PCBA |
| Akumulace | 2× 10 F / 2,7 V v sérii | beze změny: 2× 10 F / 2,7 V v sérii, bez balancování (viz 3.4) |
| Solár | dioda D1 → VBAT | dioda s nízkým svodem → VCAP (viz 3.1) |
| Napájení logiky | VBAT → 5V pin → LDO na RP2040-Zero (pracuje jen nad ~3,5 V) | **buck-boost TPS63900 (1,8–5,5 V → 3,3 V) přímo na pin 3V3 XIAO** |
| Měření | dělič 470k/330k trvale na VBAT (~6,5 µA, víc než celý spánek MCU) | dělič 10M/10M + C (~0,26 µA) |
| Start/vypnutí | žádný UVLO | supervisor + „hold“ z MCU (hystereze, hibernace) |

Poznámka k PiVoyager BOM: D1 má hodnotu „SK33“, ale objednací číslo C328592 je 1N4007W (usměrňovací dioda, úbytek ~0,8–1 V).
Na nové desce bude Schottky.

---

## 2. Proč ne LDO na XIAO (a kdy ano)

Energie kondenzátorů 2× 10 F v sérii (C = 5 F): E = ½·C·V² = 2,5·V² [J].

| Spodní mez, kam se kondenzátory vybíjí | Využitelná energie z 5,2 V (67,6 J) | Podíl |
|---|---|---|
| ~3,5 V (3,3V LDO na XIAO + úbytek) | 37 J | **55 %** |
| 2,2 V (vypnutí řízené FW) | 55,5 J | **82 %** |
| 1,9 V (těsně nad UVLO TPS63900, 1,65 V při poklesu) | 58,6 J | **87 %** |

- Napájecí cesty jednotlivých XIAO se liší. nRF52840 má na VIN 3,3V LDO a dobíječ, nRF54L15 má buck TPS62843 (vstup 1,8–5,5 V,
  ale před ním load switch a power-path supervisor a Seeed udává BAT 3,7–4,2 V), ESP32 a RP2350 mají vlastní power-path.
  Na **5V pin** to nejde rozumně navrhnout pro všechny varianty, **BAT pady** jsou zespodu a RP2040/SAMD21 je nemají.
  Cesta přes BAT pady také není přenositelná.
- **Napájení do pinu 3V3** je jediné, které se na všech XIAO chová stejně: obchází regulátor modulu, jeho vlastní spotřebu
  i jeho dropout. Výstupní LDO modulu je potom napájené zpětně z výstupu. Takhle napájí XIAO běžně (Seeed to dovoluje),
  ale na každé variantě to ověříme měřením spotřeby.
- **TPS63900** (LCSC C1518762, extended, ~1 USD, WSON-10 2,5×2,5): vstup 1,8–5,5 V, **Iq 75 nA**, > 400 mA při VI ≥ 2,0 V / 3,3 V výstup.
  Výstupní napětí se nastavuje odpory na CFG (32 hodnot), pin SEL přepíná mezi dvěma výstupními napětími (DVS), volitelně
  lze omezit vstupní proud (1–100 mA). Buck-boost znamená, že výstup je 3,3 V celou dobu, ať jsou na kondenzátorech 5,2 V
  nebo 1,9 V. Rádio proto má v TX pořád plné napětí a ESP32 (min 3,0 V) i flash na XIAO jsou spokojené.
- **Volitelně (DNP) zůstanou propojky** pro staré chování, pro experiment s nRF54L15:
  `JP_5V` (VCAP → 5V pin) a pady pro drátek z BAT+ pod modulem. Ve výchozím stavu jsou rozpojené.

Výstupní napětí: **3,3 V** jako výchozí (sedí všem variantám). Pro nRF lze odporem na CFG nastavit nižší napětí (2,5 V)
nebo použít DVS (SEL na pevnou úroveň, nebo propojkou na GPIO). To je až experiment ve FW fázi.

---

## 3. Napájecí řetězec (blokově)

```
 SOLAR+ ──D1 (Schottky, nízký svod)──┬── VCAP ───────────────┬──► TPS63900 VIN ──► 3V3 ──► XIAO 3V3, LoRa1262, BMP388, SHT40
                                     │                       │        ▲ EN
                                   C1 10F                    │        │
                                     │                       │    ┌───┴────────── BAT54C (OR)
                                   C2 10F                    │    │               │
 SOLAR− ─────────────────────────────┴── GND                 │  TPS3840 (VCAP ≥ 3,0 V)   PWR_HOLD (GPIO)
                                                             └─ 10M ─┬─10M─ GND
                                                                     └──► VCAP_SENSE (ADC) + 100 nF
```

### 3.1 Solár a dioda
- Panel max 5,5 V. Úbytek Schottky diody (~0,25–0,35 V při malém proudu) **zároveň omezí kondenzátory na ~5,2 V**,
  tj. ~2,6 V na článek, pod 2,7 V. Proto stačí série bez balancování (3.4).
- Svod diody v noci teče z kondenzátorů zpátky do panelu. Kandidát: BAT54 (pref., 200 mA, IR ≤ 2 µA @ 25 V,
  při 5 V a v mrazu výrazně méně) nebo 2× paralelně. Proud panelu ověřit: pokud jde nad ~150 mA, vybereme SS14/SS34
  s horším svodem, případně low-leakage Schottky.
- MPPT harvester (BQ25570, C506250, ~4,5 USD) by pomohl při slabém světle a studeném startu, stojí ale cenu, místo i Iq.
  Pro v1 **ne**, pady na solár zůstanou kompatibilní s PiVoyagerem.

### 3.2 Start a vypnutí (UVLO s hysterezí, kterou řídí FW)
Problém: kondenzátory jsou ráno prázdné. Regulátor naběhne při 1,75 V a MCU se začne bootovat, odebere proud a napětí spadne.
Smyčka boot/brownout tak může sníst celé ranní nabíjení.

Řešení (2 součástky + GPIO):
1. **TPS3840PL30** (push-pull, 3,0 V, Iq 300 nA, SOT-23-5, C2860959 / varianta s 2,9 V: C1852117) hlídá VCAP.
2. Výstup supervisoru a GPIO `PWR_HOLD` jdou přes **BAT54C** (OR, C37704) na **EN** TPS63900 (pull-down 10M).
3. Při VCAP ≥ 3,0 V se zapne regulátor a MCU nabootuje. Jako první věc nastaví `PWR_HOLD = 1`.
4. Dál běží, i když VCAP klesne pod 3,0 V. FW měří VCAP a sama se rozhoduje, kdy přestat vysílat, kdy jen spát
   a kdy **úplně vypnout napájení** (`PWR_HOLD = 0`, např. pod 2,2 V nebo cíleně přes noc).
5. Ze stavu „vypnuto“ systém nabootuje znovu, až VCAP dosáhne 3,0 V. Tvrdá dolní mez je UVLO TPS63900 (1,65 V).

V hibernaci odebírá celá deska jen supervisor + regulátor ve vypnutém stavu + děliče, tj. ~0,6 µA.
GPIO musí držet úroveň ve spánku: nRF (System ON) ano, ESP32 jen s `gpio_hold_en`, RP2040 v dormant ano. Bude to ve FW poznámkách.

Alternativa čistě v HW: nanopower komparátor TLV3691 (75 nA, C180352) s hysterezí z odporů. Potřebuje ale referenci,
takže vyjde dráž a složitěji. Zatím ne.

### 3.3 Měření napětí
- **VCAP_SENSE**: dělič 10M/10M + 100 nF na ADC pin (~0,26 µA při 5,2 V, bez spínacího tranzistoru a bez GPIO).
  Kondenzátor dodá náboj pro sample & hold ADC. FW čte jen jednou za minuty, takže časová konstanta (~0,5 s) nevadí.
- Na volné pozici (DNP) pady pro spínaný dělič, kdyby měl ESP32 s vysokou impedancí zdroje problém s přesností.

### 3.4 Kondenzátory a balancování
- **Rozhodnuto: 2× 10 F / 2,7 V v sérii, bez balancování a bez měření středu.** Články jsou ze stejné série a let trvá
  pár dní, max týden. Dlouhodobé rozjíždění svodů tedy nehrozí a dioda drží ~2,6 V na článek.
- Série místo paralelního zapojení: využitelná energie ~59 J proti ~37 J (regulátor potřebuje 1,8 V na celé sadě,
  v sérii tedy stačí ~0,95 V na článek), sedí na napětí panelu a regulátor většinu času snižuje napětí (lepší účinnost).
- Kondenzátory jsou THT (ruční pájení, JLC je neosazuje). Footprint Ø10, rozteč P = 5 mm jako na PiVoyageru.
- **Univerzální pozice:** C1 a C2 jsou dole vedle sebe, středy 11 mm od sebe. Díry leží na x = −8 (VCAP, čtvercový pad +),
  −3 a +3 (VMID) a +8 (GND, značka „−“).
  - Dva samostatné články v sérii (2× 10 F nebo 2× 15 F) zabírají všechny čtyři díry.
  - AVX 5,5 V / 2,5 F (dva slepené články, rozteč vývodů 16 mm, 4,60 g) jde jen do dvou krajních děr. Plus patří
    do čtvercového padu vlevo, prostřední díry VMID zůstanou prázdné a TP2 pak nic neměří.
  - Na 2× 15 F platí Ø10 jen tehdy, když mají průměr 10 mm. Větší průměr se vedle sebe nevejde a musely by ležet.
- Mráz: v −50 °C roste ESR kondenzátorů. Na 3V3 dáme 2× 22 µF + 100 nF k rádiu, na VCAP 22 µF (kryje TX špičku 45–120 mA).

### 3.5 Odhad energetiky (ověřit měřením)
- Spánek: XIAO nRF52840 napájené do 3V3 jednotky µA, LoRa1262 sleep 1,9–2,3 µA (datasheet NiceRF, holý SX1262 0,16 µA, RFM95 ~0,2 µA), BMP388 sleep ~2 µA (ověřit), SHT40 idle ~0,08 µA, TPS63900 75 nA,
  TPS3840 0,3 µA, děliče ~0,3 µA. **Cíl ≤ 5 µA na 3V3, tj. ~20 µW z kondenzátorů.**
- Jeden cyklus (probuzení, BMP388 + SHT40, TX SF7 14 dBm ~50–60 ms) odhadem 20–40 mJ.
- Při 58 J využitelné energie by sonda teoreticky přežila celou noc a vysílala každých 5 min (~144 × 30 mJ ≈ 4,3 J za 12 h).
  Byla by to podstatná změna proti PiVoyageru. **Nutné ověřit měřením** (kapacita v mrazu, skutečný spánek XIAO).

---

## 4. Přiřazení pinů XIAO (kompatibilita napříč variantami)

Používáme **jen 14 castellated pinů** (D0–D10, 3V3, GND, 5V). Spodní pady (BAT, NFC, SWD, extra GPIO na „Plus“ verzích)
nezapojujeme, mají jen masku. Pravidla, která z toho plynou:
- Analog je na všech variantách jen na **D0–D2** (RP2040/RP2350 mají ADC jen na D0–D3, ESP32-C3 má na D3 ADC2, které je nespolehlivé).
- I2C je všude na D4/D5 a SPI všude na D8/D9/D10 (hardwarové periferie a výchozí piny v Arduino jádrech).
- D6 (UART TX) **na ESP32 vypisuje boot log**, nesmí tedy vést na výstup rádia. D7 (RX) je na MCU vstup.
- ESP32-C3: D0 = GPIO2, D8 = GPIO8 a D9 = GPIO9 jsou strapping piny. Na D9 (MISO) je rádio v hi-Z, jen když je NSS v log. 1,
  proto **pull-up na NSS** (1M).

| Pin | Signál | Proč tady |
|---|---|---|
| D0 | `PWR_HOLD` (výstup, přes BAT54C na EN) | digitální, strapping GPIO2 na C3 nevadí (dioda je v závěrném směru) |
| D1 | `VCAP_SENSE` (ADC) | ADC na všech variantách (C3: ADC1_CH3) |
| D2 | `LORA_DIO1` (IRQ) | volný ADC pin, kdyby bylo potřeba měřit ještě něco (např. napětí panelu) |
| D3 | `LORA_NSS` (+1M pull-up) | |
| D4 | `I2C_SDA` (BMP388 0x76, SHT40 0x44) | |
| D5 | `I2C_SCL` (BMP388, SHT40) | |
| D6 | `LORA_RST` (vstup rádia) | boot log z TX rádio jen resetuje, nic nekoliduje |
| D7 | `LORA_BUSY` (výstup rádia; přes JP3 pin 16 = BUSY u SX1262, nebo pin 14 = DIO0 u RFM95) | RX pin je na MCU vstup |
| D8 | `SPI_SCK` | |
| D9 | `SPI_MISO` | |
| D10 | `SPI_MOSI` | |
| 3V3 | výstup TPS63900 | |
| 5V | nezapojeno / `JP_5V` (DNP) | |

Všech 11 pinů D0–D10 je obsazených, bez sdílení. Kdyby bylo potřeba uvolnit pin, jako první půjde pryč `LORA_RST`
(rádio má power-on reset a RadioLib běží i bez RST pinu).

**Externí pull-upy** (vnitřní pull-upy MCU nestačí: jejich hodnota i výchozí stav se mezi variantami XIAO liší
a během resetu, bootu a spánku nejsou zaručené):
- **I2C SDA/SCL: 2× 10k** na 3V3. Holé senzory je na rozdíl od modulu nemají a vnitřní pull-upy (13–80k)
  jsou na I2C moc slabé. Proud teče jen během komunikace.
- **LORA_RST: bez pull-upu** (pozice R5 10k jen jako neosazený footprint). Datasheet SX1276, kap. 7.2: NRESET má být
  během power-on resetu **plovoucí**. Ruční reset znamená stáhnout pin na ≥ 100 µs do 0, pustit (high-Z)
  a počkat 5 ms. Pull-down MCU po resetu (RP2040/RP2350) jen prodlouží reset rádia, dokud FW pin neuvolní,
  a to nevadí. **Pravidlo pro FW:** RST pin nikdy nenechávat s pull-downem ani v 0, mimo reset ho držet jako
  vstup bez pullu (open-drain styl). Poznámka „10k pull-up na RST“ z PiVoyageru je tím vyřešená ve FW, ne v HW.
- **LORA_NSS: 1M** na 3V3. Rádio je odpojené ze SPI, dokud MCU nenastaví pin. Na ESP32-C3 je MISO (D9)
  strapping pin.
- K rádiu **10 µF + 100 nF** co nejblíž pinu 3,3V: TX špička 45–120 mA a vyšší ESR kondenzátorů v mrazu.

### Rádio: NiceRF LoRa1262-868 (SX1262) místo RFM95W
- **Proč:** TCXO 0,5 ppm (krystal RFM95 v −50 °C ujede o desítky ppm, a to je u dlouhých SF12 paketů znát), RX
  < 6,5 mA místo 10,8 mA, +22 dBm, SF5–SF12. LLCC68 moduly jsou levnější, ale neumí SF11/SF12 na 125 kHz,
  takže nepřichází v úvahu. Vollgo SX1262S8S+T potřebuje na pinu RXE ovládání anténního přepínače z dalšího
  GPIO, a to nemáme.
- **Cena:** $7.93 (1 ks), levnější než klon RFM95 (DL-RFM95 $10.35).
- **Kompatibilita:** stejné pouzdro 16×16 mm, rozteč 2 mm a stejná čísla pinů jako RFM95W (1 GND, 2 MISO, 3 MOSI,
  4 SCK, 5 NSS, 6 NRESET, 9 ANT, 13 VCC, 15 DIO1). Rozdíl je jen pin 16 (BUSY u SX1262, DIO2 u RFM95)
  a pin 14 (NC, DIO0 u RFM95). Propojkou JP3 jde osadit i RFM95W jako záloha.
- **Spánek:** NiceRF uvádí 1,9 µA (cold sleep) až 2,3 µA (warm sleep), víc než RFM95 (~0,2 µA).
  Do rozpočtu ~5 µA se to vejde. Změřit na kusu.
- **Firmware:** SX126x má jiný ovladač než SX1276 (PicoLoRa z PiVoyageru je psaná na registry SX1276), použijeme
  RadioLib `SX1262`. Nastavit: DIO3 jako ovládání TCXO (`tcxoVoltage`, napětí ověřit, datasheet uvádí výchozí
  2,8 V / volitelně 1,8 V), DIO2 jako přepínač RF (`setDio2AsRfSwitch`), čekání na BUSY před každým SPI příkazem,
  IRQ na DIO1.

---

## 5. Spánek jednotlivých XIAO (deska, ne holý čip)

Tabulka Seeed a měření z fór. Čísla platí při napájení přes BAT, tedy **včetně regulátoru modulu**. Při napájení do 3V3
z TPS63900 by měla být stejná nebo nižší.

| Varianta | Deep sleep (deska) | Spánek s RTC/časovačem a držením GPIO | Poznámka |
|---|---|---|---|
| **XIAO MG24** | ~1,95 µA (Seeed) | EM2/EM4 s RTC | nejnižší, Silabs EFR32MG24, podpora v Arduinu je mladší |
| **XIAO nRF54L15** | Seeed neuvádí, z fóra ~0,8 µA System OFF + GRTC (jeden zdroj) | System ON idle jednotky µA | nejlepší čip. Fórum ale hlásí, že regulátor desky kolem 3,3 V na BAT hodně bere. Napájení do 3V3 to obchází |
| **XIAO nRF52840** | ~5 µA (Seeed, fórum 4–5 µA) | System ON + RTC ~2–3 µA čip, plus flash v deep power-down | výchozí volba FW: zralé jádro, RadioLib/LMIC. Ne verze **Sense** (IMU a mikrofon berou proud) |
| **XIAO ESP32-S3** | ~14 µA (měřeno 12–13 µA) | deep sleep, RTC timer, `gpio_hold` | z deep sleepu bootuje celý FW znovu (~stovky ms při ~40 mA) |
| **XIAO ESP32-C6** | ~15 µA (měřeno 14–17 µA) | LP core může běžet ve spánku | |
| **XIAO ESP32-C3** | ~44 µA (měřeno 42–45 µA) | | nejhorší z ESP32, navíc min. 3,0 V |
| **XIAO RA4M1** | ~45 µA (Seeed) | | |
| **XIAO RP2350** | ~50 µA (Seeed) | dormant / powman | |
| **XIAO RP2040** | Seeed neuvádí, prakticky stovky µA až mA | dormant | má **trvale svítící power LED**, kterou je nutné odpájet |
| **XIAO SAMD21** | Seeed neuvádí, nízké jednotky–desítky µA v standby | | power LED |

Co z toho plyne pro energetiku: při ~20 µW na 3,3 V (nRF52840) je spánek zanedbatelný proti TX. ESP32-C3, RA4M1 a RP2350
(~45–50 µA, ~160 µW) by sežraly ~7 J za 12h noc, pořád se ale vejdou do 58 J. Dražší jsou probouzení a TX
(ESP32 bootuje znovu). **Pořadí pro sondu: MG24 ≈ nRF54L15 > nRF52840 ≫ ESP32-S3/C6 > ostatní.**
nRF52840 zůstává výchozí kvůli zralosti SW, nRF54L15 je kandidát na v2 FW.

---

## 6. Deska

Mechanika převzatá z PiVoyageru (EasyEDA PCB, převedeno do KiCadu v repu PiVoyageru: `docs/kicad/pivoyager/`):

| Prvek | PiVoyager (od středu desky, +x vpravo, +y dolů) | SeeedExplorer |
|---|---|---|
| Obrys | kruh **Ø60 mm** | stejný |
| Montážní/závěsné otvory | 3× NPTH **Ø2,0 mm** na poloměru **28 mm**: (0; −28), (−24,25; +14), (+24,25; +14), tj. 120° | stejné (kompatibilní s uchycením) |
| Solární pady | J1 SOLAR+ (−26,0; 0), J2 SOLAR− (+26,0; 0), pad Ø4 mm, vrták 3 mm | stejné pozice, přibude popisek +/− |
| Superkondenzátory | C1 (−17,8; +10,2), C2 (+17,8; +10,3), Ø10 mm, rozteč 5 mm, stojící | stejné, kladný vývod do středu desky |
| BME680 → BMP388 + SHT40 | modul na 4pinovém hřebínku dole, **přesahuje okraj desky** | holý čip vpravo mezi solárním padem a regulátorem, bez slotu |
| Rádio | RFM95W vpravo nahoře, ANT pad nezapojený (drát přímo na modul) | LoRa1262 na stejném místě, anténní drát (λ/4 = 82 mm) **přímo na pin 9 modulu**, bez mezipadů (kratší cesta, lepší signál) |
| MCU | RP2040-Zero vlevo nahoře | XIAO vlevo nahoře, USB-C k hornímu okraji |
| Pravidla | cesta 0,3 mm, mezera 0,152 mm, via 0,61/0,305 mm, bez rozlité mědi | cesty 0,3 mm (napájení 0,5 mm), mezera 0,15 mm, GND pour na B.Cu |

Poučení z PiVoyageru (DRC v KiCadu):
- BAT_MON cesta vede 0,10 mm od + padu C1, pod pravidlem. Na nové desce dodržet ≥ 0,15 mm, nejlépe 0,2 mm.
- Courtyardy C1/C2 se dotýkají otvorů H2/H3. Kondenzátory mírně posunout ke středu, nebo zmenšit hlavu šroubu.
- Bez rozlité mědi teče zem jen po cestách. Nově GND pour na B.Cu kvůli odběrovým špičkám TX i stínění.
- Návrh nového rozvržení: horní půlka MCU + rádio jako dosud, pás mezi solárními pady pro napájecí část,
  spodní půlka kondenzátory + senzory.

- Napájecí část (TPS63900 + L 2,2 µH + C, TPS3840, BAT54C, děliče) do ~8×8 mm na F.Cu.
- 2 vrstvy, **tloušťka 0,8 mm** (hmotnost; u JLC bez příplatku nebo skoro bez), GND pour na B.Cu,
  pod anténou rádia a pod čipovou anténou XIAO žádná měď.
- JLC Economic PCBA: všechny SMD na F.Cu. Ručně: XIAO, superkondenzátory, solární dráty. LoRa1262 osadí JLC, nebo ho připájíš ty (castellated pady).
- Testovací body: VCAP, 3V3, EN, GND. Plus pájecí propojka mezi 3V3 a XIAO kvůli měření proudu (µA metr).

### BOM v0.1 (podle schématu `hw/kicad/seeedexplorer`, ref. značky odpovídají schématu)
| Ref | Díl | LCSC | Typ | Pozn. |
|---|---|---|---|---|
| U1 | Seeed XIAO nRF52840 (jiná varianta se stejným footprintem) | ručně | | spodní pady 15–22 nepoužité, zakryté maskou |
| U2 | TPS63900DSKR | C1518762 | ext | SEL = EN (VO(2), log. 1 kdykoli běží), CFG1 36,5k + CFG2 0R = 3,3 V bez omezení vstupního proudu, CFG3 = GND |
| L1 | MAMK2520T2R2M 2,2 µH (1008) | C92925 | ext | Isat ~1,9 A, 117 mΩ. Datasheet chce ≥ 2 A jen pro režim „unlimited“ při přetížení, naše špička je ~0,3 A |
| R1 | 36,5k 1 % 0603 | C23029 | ext | CFG1 |
| U3 | TPS3840PL30DBVRQ1 | C2860959 | ext | VCAP_OK ≥ 3,0 V (+100 mV hystereze), MR a CT nezapojené |
| D2 | BAT54C | C37704 | pref | EN = VCAP_OK OR PWR_HOLD |
| R2, R3, R4 | 10M 0603 | C7250 | basic | pull-down EN, dělič VCAP |
| D1 | BAT54W (SOD-123) | C7502705 | pref | solár; při proudu panelu > 150 mA osadit B5819W C8598 (stejný footprint) |
| U4 | NiceRF LoRa1262-868 (TCXO) | C5356644 | ext | $7.93 (1 ks), footprint HOPERF_RFM9XW_SMD (16×16, rozteč 2 mm, stejné číslování). Při osazení ověřit orientaci pinu 1 |
| JP3 | 3pólová pájecí propojka, spojená 1-2 | – | | D7 → pin 16 (BUSY). Pro RFM95W rozpojit 1-2 a spojit 2-3 (pin 14 = DIO0) |
| U5 | BMP388 TOKMAS (LGA-10 2×2, rozteč 0,5) | C54582187 | ext | tlak + teplota, Bosch BMP3 registry, I2C **0x76** (SDO = GND, CSB = 3V3), $1.58, vlastní footprint podle datasheetu |
| U6 | SHT40-AD1B (DFN-4 1,5×1,5) | C2848306 | ext | teplota + vlhkost, I2C **0x44**, $1.86 |
| C10, C11 | 100 nF 0603 | C14663 | basic | blokování BMP388, SHT40 |
| R7, R8 | 10k 0603 | C25804 | basic | pull-up SDA, SCL |
| R5 | 10k 0603 | (C25804) | DNP | pull-up RST, neosazovat (viz kap. 4) |
| R6 | 1M 0603 | C22935 | basic | pull-up NSS |
| C3, C5, C6 | 22 µF 0805 25 V | C45783 | basic | vstup a výstup TPS63900 |
| C4, C7, C9, C10 | 100 nF 0603 | C14663 | basic | |
| C8 | 10 µF 0603 | C19702 | basic | rádio, TX špička |
| C1, C2 | 10 F / 2,7 V (HCC, jako PiVoyager) | ručně | | |
| J1, J2 | pady pro solár | – | | |
| JP1 | pájecí propojka, spojená | – | | 3V3 → XIAO, přerušit pro měření proudu / USB |
| JP2 | pájecí propojka, rozpojená | – | | volitelně VCAP → 5V pin XIAO |
| TP1–TP5 | testovací body VCAP, VMID, 3V3, EN, GND | – | | |

Extended typů je 7 (TPS63900, L1, 36,5k, TPS3840, LoRa1262, BMP388, SHT40), pref a basic díly jsou bez poplatku.
**LoRa1262 se pájí ručně** (v BOM pro JLC není). BME690 i BME280 jsou u JLC „Standard Only“ (LGA Bosch),
vynutily by dražší Standard PCBA. BMP388 TOKMAS a SHT40 jdou v Economic PCBA (originální Bosch BMP388 ne).

---

## 7. Postup (kicad-pcb skill)

1. **Podklady**: hotovo, PiVoyager je převedený do KiCadu (repo PiVoyageru, `docs/kicad/`). Mechanika viz kap. 6.
   SeeedExplorer začne jako kopie tohoto projektu (obrys, otvory, solární pady, pozice kondenzátorů),
   zapojení se kreslí nově.
2. **Datasheety**: TPS63900 (rozložení padů, cívka, CFG tabulky), TPS3840, BMP388 TOKMAS (LGA-10 2×2), SHT40 (Sensirion DFN-4), LoRa1262 (NiceRF V2.1).
   Ověřit pinout a analog piny všech XIAO z wiki (tabulka v kap. 4).
3. **Generátor schématu** `hw/kicad/tools/gen_seeedexplorer_sch.py`: symboly XIAO z Seeed OPL knihovny, nety jako dict,
   LCSC pole. Dále ERC = 0 a netlist.
4. **Generátor desky** `gen_seeedexplorer_pcb.py`: kulatý Edge.Cuts, placement tabulka, `mask_unused_pads.py` na spodní pady XIAO,
   keepout pod anténami.
5. DRC před routováním, potom keepouts, Freerouting a `route.sh`. Přijatelné je jen 0 unconnected / 0 parity / 0 errors.
6. Render top/bottom, kontrola orientace USB-C a antény.
7. `export_jlc.py` vyrobí Gerbery, BOM a CPL.
8. Oživení: proud ve spánku přes propojku, start z prázdných kondenzátorů pod lampou, test v mrazáku.

Struktura repa (návrh):
```
hw/kicad/            projekt, .pretty, .kicad_sym, tools/ (generátory + kopie skriptů skillu)
hw/production/       gerbers.zip, bom_jlc.csv, cpl_jlc.csv
docs/HW_PLAN.md      tento dokument
firmware/            později
```

---

## 7b. Stav desky v0.1 (2026-12-07)

`hw/kicad/tools/build.sh` (schéma) a `hw/kicad/tools/build_pcb.sh` (rozmístění, Freerouting, GND pour na obou
vrstvách, DRC, rendery v `docs/images/`, výstupy pro JLC v `hw/kicad/seeedexplorer/production/`).

- **Ověřeno:** ERC 0. DRC: 0 nepřipojených, 0 rozdílů mezi schématem a deskou,
  0 chyb mědi. Zbývají jen varování k potisku z knihovních footprintů. Render jsem prohlédl.
- **Rozmístění:** XIAO vlevo nahoře (USB-C k hornímu okraji), LoRa1262 vpravo nahoře (anténa přímo na pin 9, popisek ANT),
  regulátor (TPS63900, L1, C3–C6) mezi kondenzátory, logika zapínání (TPS3840, BAT54C) vpravo od něj,
  BMP388 vpravo (původní místo C2), SHT40 vlevo u I2C pinů XIAO, oba kondenzátory dole vedle sebe (viz 3.4), testovací body nad nimi. Ručně pájené díly (XIAO, superkondenzátory, solární pady) mají
  ≥ 1,8 mm volno kolem sebe, SMD díly mezi sebou ≥ 0,4 mm mezi courtyardy (`tools/clearance_report.py`).
  Obrys, otvory a solární pady jsou z PiVoyageru. Mezi C1 a C2 je mezera 0,5 mm, záměrně kvůli rozteči AVX.
- **Cesty:** signály 0,25 mm, napájení (VCAP, 3V3, LX1/LX2, GND, …) 0,4 mm (víc se nevejde do padů TPS63900
  s roztečí 0,5 mm). Kolem okraje pás 0,6 mm bez cest.
- **BOM pro JLC:** neosazené (DNP) R5 a JP2 a testovací body/propojky v BOM nejsou. XIAO, superkondenzátory
  a pady jsou bez LCSC, ty se pájí ručně.

Zkontrolovat před objednávkou:
- [x] Orientace pinů LoRa1262: ověřeno z fotky spodní strany (LCSC C5356644). Popisky jdou dokola stejně jako
  u RFM95: 1 GND, 2 MISO … 8 GND po jedné straně, 9 ANT … 16 BUSY zpět po druhé (ANT naproti GND 8, BUSY naproti
  GND 1). Sedí s footprintem HOPERF_RFM9XW_SMD (pohled shora: 1 vlevo nahoře, 9 ANT vpravo dole, 13 VCC vpravo).
- [x] Smyčka TPS63900: LX1/LX2, C3 → VIN, C4 → C3, VOUT → C5 a jejich zem jsou ručně předroutované a zamčené
  v `gen_seeedexplorer_pcb.py`, 2 zemní prokovy ve středním padu. SEL je spojený s EN.
- [x] Potisk: popisky J1/J2 skryté (mají SOLAR +/−), U1/U4 uvnitř obrysu modulů.
- [x] Tloušťka **0,8 mm** (laminát ~4,2 g, 1,6 mm ~8,4 g, 0,6 mm ~3,1 g, ale ohýbá se pod kondenzátory).
  **0,8 mm je minimum pro levné osazení:** JLC Economic PCBA bere jen 0,8–1,6 mm. Tenčí deska znamená
  Standard PCBA (vyšší setup, povinné okraje, deska min. 70×70 mm, takže panel) a příplatek za 0,4/0,6 mm u výroby DPS.
  Ohýbání nevadí: deska se připájí naplocho na panel (DPS na DPS).
- [ ] Rotace v JLC náhledu (CPL): u U2, U3, U4, U5, D1, D2 musí značka pinu 1 / katoda sedět se značkou na desce.
  Opravy rotací jsou v `hw/kicad/seeedexplorer/jlc_rotation.json` (U3 +270°, D2 +180°, ověřeno v náhledu JLC),
  `export_jlc.py` je přičte do CPL. U5/U6 (BMP388, SHT40) ověřit v náhledu. R, C a L na otočení o 180° nezáleží.
- [x] Slot kolem senzorů není potřeba (rozdíl teplot oproti okolí desky bude nepatrný).

## 8. Ověřit / otevřené body
- [x] Průměr desky, otvory a pozice solárních bodů (z PiVoyager PCB, kap. 6).
- [x] Panel má malý proud, D1 zůstává BAT54W (do 200 mA). B5819W (stejný footprint) jen při > 150 mA.
- [x] Senzor: **BMP388 (TOKMAS, C54582187) + SHT40-AD1B** (2026-12-13). Původně BME690, ale ten (i BME280, BMP581,
  originální BMP388) je u JLC „Standard Only“ a vynutil Standard PCBA (~$167 za 5 ks osazení). Nejdřív MS5611
  (10–1200 hPa, $6.13/ks, nejdražší díl desky), pak nahrazen levným klonem BMP388 ($1.58). Katalogový rozsah
  300–1100 hPa, Boschovy senzory ale podle zkušenosti měří i pod 300 hPa (méně přesně). SHT40 doplní vlhkost.
  Firmware: Bosch BMP3 API / knihovny pro BMP388, adresa 0x76.
- [ ] BMP388 i SHT40 mají provozní rozsah od −40 °C (SHT40 do +125 °C). Při −50 °C v tropopauze ověřit, že čtou.
- [x] Rádio: NiceRF LoRa1262-868 (SX1262 + TCXO), RFM95W jako záloha přes JP3.
- [ ] Spotřeba XIAO nRF52840 napájeného do 3V3 (zpětné napájení LDO modulu) změřit. Totéž pro nRF54L15/MG24, pokud se použijí.
- [ ] Analogové piny D0–D2 na nRF54L15 / MG24 / RA4M1 ověřit z wiki.
