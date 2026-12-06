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
| Rádio | RFM95W modul | RFM95W, nebo pin-kompatibilní DL-RFM95-868M (LCSC C2844472, JLC ho umí osadit) |
| Senzor | Waveshare BME680 modul (má vlastní LDO a pull-upy, které pořád berou proud) | holý BME680 LGA-8 (C125972, osadí JLC), volitelně pady pro modul |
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
 SOLAR+ ──D1 (Schottky, nízký svod)──┬── VCAP ───────────────┬──► TPS63900 VIN ──► 3V3 ──► XIAO 3V3, RFM95, BME680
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
- Kondenzátory jsou THT (ruční pájení, JLC je neosazuje). Pozice a rozteč (P = 5 mm, Ø10) převezmeme z PiVoyageru.
- Mráz: v −50 °C roste ESR kondenzátorů. Na 3V3 dáme 2× 22 µF + 100 nF k rádiu, na VCAP 22 µF (kryje TX špičku 45–120 mA).

### 3.5 Odhad energetiky (ověřit měřením)
- Spánek: XIAO nRF52840 napájené do 3V3 jednotky µA, RFM95 sleep ~0,2 µA, BME680 sleep ~0,15 µA, TPS63900 75 nA,
  TPS3840 0,3 µA, děliče ~0,3 µA. **Cíl ≤ 5 µA na 3V3, tj. ~20 µW z kondenzátorů.**
- Jeden cyklus (probuzení, BME680 bez plynu, TX SF7 14 dBm ~50–60 ms) odhadem 20–40 mJ.
- Při 58 J využitelné energie by sonda teoreticky přežila celou noc a vysílala každých 5 min (~144 × 30 mJ ≈ 4,3 J za 12 h).
  Byla by to podstatná změna proti PiVoyageru. **Nutné ověřit měřením** (kapacita v mrazu, skutečný spánek XIAO).

---

## 4. Přiřazení pinů XIAO (kompatibilita napříč variantami)

Používáme **jen 14 castellated pinů** (D0–D10, 3V3, GND, 5V). Spodní pady (BAT, NFC, SWD, extra GPIO na „Plus“ verzích)
nezapojujeme, mají jen masku. Pravidla, která z toho plynou:
- Analog je na všech variantách jen na **D0–D2** (RP2040/RP2350 mají ADC jen na D0–D3, ESP32-C3 má na D3 ADC2, které je nespolehlivé).
- I2C je všude na D4/D5 a SPI všude na D8/D9/D10 (hardwarové periferie a výchozí piny v Arduino jádrech).
- D6 (UART TX) **na ESP32 vypisuje boot log**, nesmí tedy vést na výstup rádia. D7 (RX) je na MCU vstup.
- ESP32-C3: D0 = GPIO2, D8 = GPIO8 a D9 = GPIO9 jsou strapping piny. Na D9 (MISO) je RFM95 v hi-Z, jen když je NSS v log. 1,
  proto **pull-up na NSS** (1M).

| Pin | Signál | Proč tady |
|---|---|---|
| D0 | `PWR_HOLD` (výstup, přes BAT54C na EN) | digitální, strapping GPIO2 na C3 nevadí (dioda je v závěrném směru) |
| D1 | `VCAP_SENSE` (ADC) | ADC na všech variantách (C3: ADC1_CH3) |
| D2 | `RFM_DIO1` | volný ADC pin, kdyby bylo potřeba měřit ještě něco (např. napětí panelu) |
| D3 | `RFM_NSS` (+1M pull-up) | |
| D4 | `I2C_SDA` (BME680) | |
| D5 | `I2C_SCL` (BME680) | |
| D6 | `RFM_RST` (vstup rádia) | boot log z TX rádio jen resetuje, nic nekoliduje |
| D7 | `RFM_DIO0` (výstup rádia) | RX pin je na MCU vstup |
| D8 | `SPI_SCK` | |
| D9 | `SPI_MISO` | |
| D10 | `SPI_MOSI` | |
| 3V3 | výstup TPS63900 | |
| 5V | nezapojeno / `JP_5V` (DNP) | |

Všech 11 pinů D0–D10 je obsazených, bez sdílení. Kdyby bylo potřeba uvolnit pin, jako první půjde pryč `RFM_RST`
(RFM95 má power-on reset a RadioLib běží i bez RST pinu).

I2C pull-upy (2× 10k, při 3,3 V a 400 kHz klidně 22k) jsou na naší desce, proud tečou jen během komunikace.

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
| BME680 | modul na 4pinovém hřebínku dole, **přesahuje okraj desky** | holý čip u spodního okraje, odizolovaný slotem |
| Rádio | RFM95W vpravo nahoře, ANT pad nezapojený (drát přímo na modul) | stejné místo, ANT na pad pro drát u okraje |
| MCU | RP2040-Zero vlevo nahoře | XIAO vlevo nahoře, USB-C k hornímu okraji |
| Pravidla | cesta 0,3 mm, mezera 0,152 mm, via 0,61/0,305 mm, bez rozlité mědi | cesty 0,3 mm (napájení 0,5 mm), mezera 0,15 mm, GND pour na B.Cu |

Poučení z PiVoyageru (DRC v KiCadu):
- BAT_MON cesta vede 0,10 mm od + padu C1, pod pravidlem. Na nové desce dodržet ≥ 0,15 mm, nejlépe 0,2 mm.
- Courtyardy C1/C2 se dotýkají otvorů H2/H3. Kondenzátory mírně posunout ke středu, nebo zmenšit hlavu šroubu.
- Bez rozlité mědi teče zem jen po cestách. Nově GND pour na B.Cu kvůli odběrovým špičkám TX i stínění.
- Návrh nového rozvržení: horní půlka MCU + rádio jako dosud, pás mezi solárními pady pro napájecí část,
  spodní půlka kondenzátory + BME680.

- Napájecí část (TPS63900 + L 2,2 µH + C, TPS3840, BAT54C, děliče) do ~8×8 mm na F.Cu.
- 2 vrstvy, **tloušťka 0,8 mm** (hmotnost; u JLC bez příplatku nebo skoro bez), GND pour na B.Cu,
  pod anténou rádia a pod čipovou anténou XIAO žádná měď.
- JLC Economic PCBA: všechny SMD na F.Cu. Ručně: XIAO, RFM95W (pokud ne DL-RFM95), superkondenzátory, solární dráty.
- Testovací body: VCAP, 3V3, EN, GND. Plus pájecí propojka mezi 3V3 a XIAO kvůli měření proudu (µA metr).

### Předběžný BOM (osazení JLC)
| Ref | Díl | LCSC | Typ | Pozn. |
|---|---|---|---|---|
| U1 | XIAO (nRF52840) | ručně | | |
| U2 | TPS63900DSKR | C1518762 | ext | buck-boost 75 nA |
| L1 | 2,2 µH, Isat ≥ 1,5 A, nízké DCR | vybrat | ext | podle datasheetu TPS63900 |
| U3 | TPS3840PL30 (nebo 29) | C2860959 / C1852117 | ext | supervisor 300 nA |
| D2 | BAT54C | C37704 | pref | OR na EN |
| D1 | BAT54 / SS14 | vybrat | pref/basic | solár |
| U4 | BME680 | C125972 | ext | ~11 USD, alternativa BME280 C92489 (bez plynu) |
| U5 | RFM95W / DL-RFM95-868M | C2844472 | ext | |
| R | 10M, 1M, 10k, CFG odpory (E96) | basic 0402/0603 | basic | |
| C | 22 µF, 100 nF, 10 µF | basic | basic | |
| C1, C2 | 10 F / 2,7 V (HCC, jako PiVoyager) | ručně | | |

Extended dílů vychází ~5–6, tedy ~5× poplatek za extended. Pokud bude potřeba, sloučíme hodnoty.

---

## 7. Postup (kicad-pcb skill)

1. **Podklady**: hotovo, PiVoyager je převedený do KiCadu (repo PiVoyageru, `docs/kicad/`). Mechanika viz kap. 6.
   SeeedExplorer začne jako kopie tohoto projektu (obrys, otvory, solární pady, pozice kondenzátorů),
   zapojení se kreslí nově.
2. **Datasheety**: TPS63900 (rozložení padů, cívka, CFG tabulky), TPS3840, BME680 (doporučené pady LGA), RFM95.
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

## 8. Ověřit / otevřené body
- [x] Průměr desky, otvory a pozice solárních bodů (z PiVoyager PCB, kap. 6).
- [ ] Proud a napětí panelu (Isc, Vmp) kvůli diodě D1.
- [ ] BME680 holý čip (JLC, ~11 USD) vs modul. Je plynový senzor vůbec potřeba (BME280 je levnější a úspornější)?
- [ ] Spotřeba XIAO nRF52840 napájeného do 3V3 (zpětné napájení LDO modulu) změřit. Totéž pro nRF54L15/MG24, pokud se použijí.
- [ ] Analogové piny D0–D2 na nRF54L15 / MG24 / RA4M1 ověřit z wiki.
