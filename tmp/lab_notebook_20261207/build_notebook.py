"""Build an English retrospective lab notebook and a portable evidence folder."""
import csv
import hashlib
import html
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "tmp/lab_notebook_20261207"
OUT = ROOT / "output/lab_notebook_20261207/ECE445_Lab_Notebook_Package"
OUT.mkdir(parents=True, exist_ok=True)
TZ = ZoneInfo("America/Chicago")
HISTORY = json.loads((WORK / "history_reviewed.json").read_text(encoding="utf-8"))
STEM = "ECE445_Team29_Zhenyu_Zhang_Lab_Notebook"

ENTRIES = []
def entry(eid, date, title, problem, work, result, evidence, next_step="", basis="Chat timestamps and retained project artifacts"):
    ENTRIES.append(dict(id=eid, date=date, title=title, problem=problem, work=work,
                        result=result, evidence=evidence, next_step=next_step, date_basis=basis))

entry("P00", "Dates unrecorded; contribution discussed 2026-11-01", "Sensor selection and hardware preparation",
      "The electronic nose needed gas sensors that could be assembled on the custom PCB and read by the STM32.",
      "I helped select the sensors, prepare components, and assist with soldering. I used a hot-air tool to remove bare sensor devices from purchased development modules. I also helped check supply and signal voltages with a multimeter, and prepared the extra programming and communication connections.",
      "My main responsibility became software configuration and integration, supported by component preparation and hardware measurements. The exact dates of these earlier activities were not recorded in this conversation.",
      "Conversation review; contribution description discussed on 2026-11-01.",
      basis="User-reported background; no exact activity dates")
entry("E01", "2026-10-24", "Map the tutorial to the actual PCB",
      "The PCB had been designed and manufactured, but the STM32 project still needed a practical software bring-up plan.",
      "I reviewed the tutorial alongside the schematic, PCB, and existing project. I identified the STM32F072CBT6, SWD programming pins, USART1, I2C1, four ADC inputs, and four heater-control signals.",
      "The original USB-C connector supplied board power; it did not provide MCU USB data communication. The initial plan therefore used ST-Link for programming and a separate UART connection for PC data.",
      "L01; conversation dated 2026-10-24.", "Verify one subsystem at a time before combining sensor acquisition and displays.")
entry("E02", "2026-10-24", "Create the first firmware configuration",
      "A simple firmware image was needed to check that the custom board could be programmed and run.",
      "I configured SWD on PA13/PA14 and USART1 on PA9/PA10 at 115200 baud, 8 data bits, no parity, and one stop bit. The first-stage program used the internal 8 MHz clock, a periodic heartbeat, and initially inactive heater outputs.",
      "STM32CubeIDE completed the first-stage build with 0 errors and 0 warnings. This was a build result; the first-stage note did not yet claim a successful board download.",
      "L01: build_stage1.log; first-stage configuration note reviewed in the project.", "Connect ST-Link and verify both download and continued execution.")
entry("E03", "2026-10-29", "Connect ST-Link and verify programming",
      "The programming connector and board power arrangement needed to be checked, and the ST-Link update window initially did not offer an active upgrade button.",
      "I reviewed J2 signal assignments and distinguished target-voltage reference from a programmer power output. The programming connection used SWDIO, SWCLK, ground, and reset. I also checked the board's normal USB-C-to-3.3 V power path and the BOOT0 setting.",
      "A subsequent saved download log identified an STM32F07x device with 128 KB Flash, a target voltage around 3.32 V, and 'Download verified successfully'. Programming success was then separated from application-running checks.",
      "Conversation dated 2026-10-29; L02 corroborates the later board download and execution.", "Resume the program after a debugger stop and inspect live variables.")
entry("E04", "2026-10-29", "Read four ADC channels and SHT31 without UART",
      "The UART adapter was not yet available, but the project needed an immediate way to see actual sensor readings.",
      "I configured PA0-PA3 as ADC inputs and added SHT31 temperature/humidity acquisition over I2C. The application stored readings, validity flags, sample counters, and errors in sensor_data, which could be inspected through ST-Link Live Expressions.",
      "The saved board-check note reports increasing sample counters, valid ADC and SHT31 states, and zero recorded errors. With only the first gas sensor installed, one snapshot was approximately RAW [125,0,0,0] and [100,0,0,0] mV, with temperature 25.55 C and humidity 39.83% RH.",
      "L02: English verification extract; L03: sensor-monitor build log.", "Use the valid readings as the basis for heater and display tests.")
entry("E05", "2026-10-29", "Enable the first MQ-3B heater",
      "The first MQ-3B needed its heater enabled before evaluating its gas response.",
      "I checked the heater-control path and enabled PB0/HEAT_EN1 after initialization, while leaving the other heater outputs inactive at this stage. I rebuilt and downloaded the firmware, then checked the running state with Live Expressions.",
      "The recorded heater mask was 1 and the firmware continued sampling without recorded ADC or I2C errors. During warm-up, the first channel was about RAW 1315 and 1056 mV. These readings documented operation during warm-up rather than a gas-concentration calibration.",
      "L02: MQ-3B verification extract; L04: build_mq3b_heater.log.", "Observe empty-chamber stabilization before comparing fruit measurements.")
entry("E06", "2026-11-01", "Extend heater control to the second and third sensors",
      "The second and third sensors had been soldered onto the board and needed their heaters enabled.",
      "I extended the normal initialization sequence to activate PB0, PB1, and PB2, while PB10 remained inactive. Sensor sampling periods and the UART field order were retained.",
      "The build completed with 0 errors and 0 warnings. The expected heater mask was 7. The saved validation note explicitly records that ST-Link was not detected for this particular check, so this entry records a completed firmware build rather than a new physical heater measurement.",
      "L02: heater-extension verification extract; L05: build_heaters_1_2_3.log.", "Download the updated image when the programming connection is available.")
entry("E07", "2026-11-01", "Check a silent UART connection",
      "Tera Term showed no output even though the board had been programmed. I had added a USB-to-UART adapter and confirmed a successful TX/RX loopback test.",
      "I compared COM3 and STM32 settings, checked the CP210x device identity, and inspected USART and clock registers through ST-Link. I also created a receive-only terminal reader so actual bytes and error flags could be logged consistently.",
      "The saved tests show COM3 opening successfully at 115200/8N1 with no flow control, but receiving zero valid data and reporting BREAK. The firmware image matched the board Flash, and the main loop and sensor counters were running. These results narrowed the problem beyond the terminal settings alone.",
      "L06: English UART/driver audit; L07: initial receive test; L08: reader verification extract.", "Inspect the physical TX path and compare connected/disconnected signal conditions.")
entry("E08", "2026-11-01", "Add an SSD1306 OLED to the sensor I2C bus",
      "A local display would make sensor readings visible independently of the PC UART connection.",
      "Following the TA discussion, I developed support for a 128 x 64 SSD1306 OLED sharing PB6/SCL and PB7/SDA with the SHT31. The display showed four channel values, temperature, humidity, validity flags, and elapsed operation time.",
      "The ARM build completed with 0 errors and 0 warnings. Host tests checked formatting, framebuffer bounds, I2C commands, missing-display behavior, and recovery. The initial firmware was prepared before the display was wired. We subsequently obtained a working screen after wiring and programming.",
      "L09: SSD1306 validation; L10: OLED build log; F01: simulated framebuffer preview.", "Check startup behavior when the board is powered independently.")
entry("E09", "2026-11-01", "Investigate an intermittent standalone startup",
      "The screen worked with ST-Link attached but did not always light after a fresh USB-only startup. We measured about 1.45 V on NRST without ST-Link, compared with a stable high level when ST-Link was attached.",
      "I reviewed BOOT0, the reset button, the intended R29/C20 reset circuit, and the common 3.3 V network. We compared reset voltages with and without ST-Link and confirmed the OLED supply was 3.3 V.",
      "The observations suggested an intermittent startup/reset condition. A particular component failure or environmental cause was not established on that day. The later recovery is recorded separately below.",
      "Conversation dated 2026-11-01; L11: follow-up supplied on 2026-12-07.", "Repeat an independent power cycle and record whether the symptom persists.")
entry("E10", "2026-11-01", "Document the individual software contribution",
      "The individual progress report needed to explain the work in ordinary engineering language and distinguish completed work from planned analysis.",
      "I organized sensor selection and preparation, soldering assistance, voltage checks, STM32 configuration, heater control, ADC/SHT31 acquisition, and the OLED improvement into the report. A revised PCB's USB data capability and additional OLED connection were mentioned as a future integration update.",
      "The saved report was 11 pages with 10 references. Its calculations and simulation section identified further analysis as planned. The notebook does not turn that plan into a completed simulation result.",
      "R01: existing Individual Progress Report; L12: report validation extract.", "Continue collecting measured system and fruit-response results.")
entry("E11", "Approximately 2026-11-02", "Standalone startup recovered without a dedicated repair",
      "The preceding day's reset/startup symptom needed a follow-up outcome.",
      "In my retrospective update on 2026-12-07, I clarified that the reset voltage and normal operation recovered spontaneously after about one day. No dedicated hardware repair was performed for this issue.",
      "The symptom is recorded as recovered, rather than as an ongoing unresolved fault. Temperature or static effects were suggested as possible explanations, but neither was experimentally confirmed. The calendar date is approximate because it is inferred from my 'next day' recollection.",
      "L11: dated follow-up note.", basis="User's 2026-12-07 retrospective clarification; approximate activity date")
entry("E12", "2026-11-06", "Separate UART framing errors from usable measurements",
      "With the adapter ground disconnected, bytes appeared as unreadable characters. With ground connected, reception stopped, while the OLED time counter continued increasing.",
      "I captured the incoming bytes, checked for valid protocol rows, and compared the signal connected to the adapter RX input with that input disconnected. I also reviewed the firmware UART initialization and the board TX voltage measurements.",
      "A capture contained 70,352 bytes but zero valid sensor rows. With the PCB TX connected and common ground present, another test returned zero bytes and BREAK; disconnecting RX removed BREAK. This supported investigating the board-side TX signal path instead of treating the garbled bytes as sensor readings.",
      "L13: decode analysis extract; L14: two-wire test; L15: RX-disconnected test.", "Trace PA9 to J3 and inspect the protection branch.")
entry("E13", "2026-11-06", "Locate D3 on the UART TX route",
      "J3-2 remained around 0.81 V even after the external adapter and logic-analyzer signal connections were removed.",
      "I checked the PCB export and copper connectivity from MCU PA9 to J3-2, identified D3 as a parallel TX-protection branch, and prepared location and possible test-point diagrams. We also performed unpowered resistance checks.",
      "The PCB review located the branch to inspect and showed that a direct MCU-to-J3 route was intended. It did not, by itself, prove that the physical diode or soldering was defective. The useful confirmation came from the later before/after reception test.",
      "F02: D3 location rendering; F03: copper-connection rendering; L16: geometry extract.", "Compare actual UART reception after the board-side change.")
entry("E14", "2026-11-08", "Confirm UART reception after D3 removal",
      "After we removed D3, the apparent serial output needed to be checked and decoded.",
      "I read COM3 at the existing serial settings and checked the received fields and validity flags.",
      "The saved receive log contains 777 bytes and 12 valid sensor rows in about 12 seconds. Its final row was approximately CH0 1001 mV, CH1 746 mV, CH2 1665 mV, CH3 2 mV, temperature 24.81 C, and humidity 25.50% RH. The before/after comparison supports the D3 branch being associated with the previous TX problem.",
      "L17: original post-removal UART log; D01: matching raw UART bytes.", "Use the restored data link to save fruit experiments locally.")
entry("E15", "2026-11-08", "Build a separate UART data collector",
      "Fruit experiments needed repeatable local files and a simple way to start, pause, and finish saving.",
      "I developed a Windows collector with a live table, recording controls, and a history view. The shared parser extracted four channel voltages plus temperature and humidity, and supported converting earlier LOG and BIN captures to CSV.",
      "Actual COM3 checks validated recording, pausing, and resuming. The earlier post-removal LOG and BIN converted to matching 12-row datasets. The six CSV columns provided a consistent input format for the later analysis scripts.",
      "L18: English collector summary; F04: later English-UI test screenshot; D01: source UART bytes.", "Assign each fruit an ID and collect baseline and response data consistently.")
entry("E16", "2026-11-08", "Extend sensor operation and plan fruit measurements",
      "The fourth sensor channel was being assembled, while the team needed a practical baseline-and-detection workflow.",
      "I extended firmware support for the fourth heater output and discussed empty-chamber baseline measurement, recording during fruit insertion, response features, and repeat measurements. Mean change, peak increment, and fitted slope were considered as candidate features.",
      "The work established the acquisition-to-classification plan. The first rotten-banana dataset contained one baseline and five recordings of the same fruit. It showed repeatable responses, but it did not yet provide the fresh-fruit comparison needed for a useful classification test.",
      "Conversation dated 2026-11-08; D02: representative legacy banana baseline and response files.", "Collect both fresh and deteriorated fruit using a consistent recording procedure.")
entry("E17", "2026-11-09", "Compare candidate banana-response features",
      "The early data included different record lengths and different delays between fruit insertion and recording.",
      "I compared baseline-subtracted response means, peak-like values, and fitted slopes across 14 recordings from four banana groups. I then evaluated 15 new continuous rotten-banana recordings that included the initial empty-chamber segment.",
      "A first baseline-adjusted screening prototype was produced, followed by a 29-record prototype with automatic response-onset detection. Its historical grouped comparison reported 24/29 correct binary outcomes. The new continuous recordings had identifiable onsets around records 10-13.",
      "Conversation dated 2026-11-09; D02 and D03: legacy and continuous examples; M01: English model-development summary.", "Add continuous fresh-banana recordings and preserve fruit identity across repeat measurements.")
entry("E18", "2026-11-09", "Create the recording-and-detection application",
      "The team needed a separate program that could keep showing UART data while collecting a complete detection run and returning a result.",
      "I built a WinForms detector with serial connection controls, Start and Finish and Classify actions, live curves, automatic CSV saving, and a result area. I subsequently added CH3 to the visible readings and curve, and changed the bottom log to a newest-first table of all four channels and temperature/humidity.",
      "Historical replay verified recording, saving, and classification. The initial detector check used replay because the existing collector occupied COM3. This preserved a clear distinction between software replay verification and a new live-port measurement.",
      "Conversation dated 2026-11-09; F05: later detector replay screenshot; L18: software workflow summary.", "Keep the collector and detector from opening COM3 simultaneously.")
entry("E19", "2026-11-09", "Expand the banana model and distinguish result states",
      "New continuous fresh-banana data became available, and the application needed to distinguish intermediate results from incomplete or failed recordings.",
      "I incorporated 15 fresh recordings, bringing the working training collection to 44 curves. I compared feature versions using whole-banana grouping and added Fresh, Normal, and Suspected Spoilage display bands. Data or processing failures remained a separate Unable to Classify state.",
      "The historical peak-focused version reported 40/44 correct outcomes in its binary grouped comparison. Normal represented an intermediate score band, rather than a separately trained third biological class.",
      "Conversation dated 2026-11-09; M01: model-development summary; D03: continuous-recording examples.", "Continue checking borderline records using the saved curve, not only the displayed label.")
entry("E20", "2026-11-09", "Add smoothing and slope features; repair model-file access",
      "The model needed a cleaner curve representation, and one detection run showed Permission denied when loading model.json.",
      "I added a seven-point Hampel check for isolated outliers, a five-point weighted moving average, and least-squares slopes from the original and filtered curves. The feature combination emphasized the peak. Separately, I repaired inherited file access and changed model publication to use a temporary file in the destination directory before replacement.",
      "The saved 71-point run that previously failed could be replayed successfully and returned Normal. The access failure was a file-loading problem, distinct from the measured sensor response. The shared filtering and feature pipeline became reusable in subsequent models.",
      "Conversation dated 2026-11-09; D04: the saved run; M01: algorithm summary.", "Preserve the measurement CSV even when a model-loading error occurs.")
entry("E21", "2026-11-12", "Explain and document the software pipeline",
      "The system now had firmware, two Windows programs, and Python analysis, so the role of each part needed to be clear.",
      "I documented the firmware-to-sensor_data path, UART parsing, CSV writing, feature extraction, and model inference. I also worked through baseline subtraction, robust onset detection, smoothing, peak increment, and the difference between raw and filtered fitted slopes.",
      "The code responsibilities were separated clearly: C on the MCU, C++ for serial reading, C# for both Windows interfaces, and Python for feature calculation and classification.",
      "Conversation dated 2026-11-12; Appendix A: current code map.")
entry("E22", "2026-11-20", "Align MQ-138 readings and recheck programming access",
      "MQ-138 was now installed on the fourth channel, and the display and PC files needed consistent ADC-based voltage readings. A separate CubeIDE launch also timed out.",
      "I revised the fourth-channel reporting path to use the measured ADC voltage and checked the common OLED/UART output. On the PC side, the parser could derive CH3 voltage from the packet's raw ADC and VDDA. I also distinguished the local GDB server connection from the COM3 UART connection.",
      "The firmware changes compiled and passed the recorded voltage/display tests. A PC readback check showed a stable derived CH3 near 1519-1521 mV. The debug error was narrowed to target communication, rather than a Tera Term serial-port setting; a later successful new flash was not established by that error log alone.",
      "Conversation dated 2026-11-20; L18: aligned acquisition description; Appendix A: parser and firmware files.", "Use the working acquisition path while checking SWD connections independently.")
entry("E23", "2026-11-20", "Improve banana features for chamber changes and startup transients",
      "Mounting the PCB on the chamber lid changed the sensor-to-fruit arrangement. Some measurements also showed an initial high response lasting several samples before settling.",
      "I reviewed baseline-relative rather than absolute voltage features, expanded scoring to CH0-CH2, and added a 13-point median stage plus an initial response interval excluded from feature extraction. Original and smoothed slopes were calculated over the same later segment.",
      "The final recorded three-channel version used 44 curves and whole-group validation, reporting 38/44 correct binary outcomes. A retained transient example replayed as Fresh. The comparison and later figure show why the raw first spike and the peak used by the analysis are different quantities.",
      "M01: current banana model summary; D05: retained transient example; F08 and F09: later replay figures.", "Keep the chamber arrangement and empty-chamber recording procedure consistent.")
entry("E24", "2026-11-20", "Train the original apple model and add fruit selection",
      "Apple data needed its own interpretation instead of reusing banana scores.",
      "I processed ten fresh-apple and ten oxidized-apple recordings, extracted peak and two slope features from each of the four channels, and trained the original weighted logistic-regression model. I added a Banana/Apple selector so the detector could call the matching analysis.",
      "Five blocked recording folds reported 17/20 correct outcomes for the original apple exercise. Each class consisted of repeated recordings of one apple. This describes the recording-level experiment, not testing across twenty different apples.",
      "M01: original apple summary; D06: representative original apple records; F06: apple replay interface.", "Keep later apple response-screening revisions separate from this original training result.")
entry("E25", "2026-11-20", "Translate both Windows applications into English",
      "The collection and detection programs needed consistent English controls and result text for demonstration and documentation.",
      "I translated buttons, prompts, table headings, charts, history views, errors, and result labels in both programs. I rebuilt the applications and checked normal and minimum window sizes.",
      "The collector and detector had English interfaces while retaining the same acquisition and saving workflow. The stored UI review images are software test captures rather than photographs of a new physical measurement.",
      "F04: collector UI test; F05 and F06: detector replay captures.")
entry("E26", "2026-11-20", "Add a trial pear reference rule",
      "A fresh-pear recording and an oxidized-pear recording were available, but there were not enough independent records for another fitted classifier.",
      "I calculated four-channel peak increments and raw/filtered slopes and constructed a weighted interpolation between the two recorded references. I added Pear to the selector and checked recording, saving, and result display.",
      "The reference recordings contained 77 and 75 data points. The rule gave a low score at the fresh reference and a high score at the oxidized reference by construction. It was documented as a two-reference trial, without a held-out accuracy claim.",
      "M01: pear reference summary; D07: original pear examples; F07: later pear replay capture.", "Collect additional pears before treating the reference rule as a trained population model.")
entry("E27", "2026-11-25", "Split the plot into four channel views and compare responses",
      "Four curves on one voltage axis made smaller channel changes hard to see, and the extra CH0 smoothed trace made the interface less clear.",
      "I replaced the combined plot with a 2 x 2 layout containing one chart per channel and removed the extra smoothed trace from the operating interface. I also summarized baseline-relative peak increments from the retained training records.",
      "The plots kept a common time axis with independent voltage scales. Reported median increments for fresh/rotten banana were approximately CH0 96/221 mV, CH1 82/136 mV, and CH2 64/109 mV. Original apple groups were about 18/42, 17/33, 14/28, and 11/21 mV for CH0-CH3.",
      "F06 and F07: four-chart replay captures; M02: dated channel-response summary.", "Read each channel's voltage scale when comparing the four plots.")
entry("E28", "2026-12-02", "Review an apple false-positive and improve the response window",
      "An apple we identified as fresh was reported as Suspected Oxidation by the earlier apple analysis.",
      "I replayed the saved recording, traced its feature values, and compared the early transient with the later response. I extended the transient-handling approach to apple analysis and reviewed later repeat recordings of the same apple.",
      "The old result was reproducible: the Alcohol channel had an early response much larger than its original reference pattern. The review motivated using a more stable response segment and repeated-point confirmation. Later apple-specific response screening was treated separately from the original four-channel training exercise.",
      "D08: saved apple review record; conversation dated 2026-12-02; M01: distinction between model versions.", "Keep the saved recording available so feature calculations can be checked after a result.")
entry("E29", "2026-12-02 to 2026-12-03", "Use clearer gas-response labels and document the final data path",
      "The channel names and the difference between data collection, filtering, training, and inference needed to be understandable during demonstration.",
      "I updated the interface labels to Alcohol, Organic volatile gas, Sulfides, and Acetone. I documented the CSV parser/writer, baseline-relative peaks, least-squares slopes, and the logistic-regression fitting process.",
      "The interface retained mV units. Banana used the trained multi-channel score, the original apple exercise used four-channel logistic regression, later apple screening used a stable-response decision path, and pear used reference interpolation. The labels identify sensor-response channels rather than measured gas concentrations.",
      "F08: current-label replay image; M01: English method summary; Appendix A: code map.")
entry("E30", "2026-12-06", "Prepare a full replay view and a baseline-increment figure",
      "The documentation needed a clear example showing which early interval was skipped and which response supplied the peak feature.",
      "I used a retained banana recording from 2026-11-20 to produce a full interface replay and a separate increase-above-baseline plot. Both figures used the same data and analysis boundaries.",
      "The baseline was 984.5 mV. The raw peak increment was 68.5 mV, while the filtered peak used by the analysis was 40.5 mV. Dashed lines marked records 13 and 23, the excluded interval comprised records 13-22, and features used records 23-52. The replay result was Fresh.",
      "D05: original recording; F08: full replay; F09: baseline-increment figure; M03: figure provenance.")

COPIES = []
EVIDENCE = []
def copy_evidence(eid, source, relative, kind, date, description):
    source = ROOT / source
    target = OUT / "Evidence" / relative
    if not source.is_file():
        raise FileNotFoundError(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
    COPIES.append(dict(evidence_id=eid, packaged_file=str(target.relative_to(OUT)).replace("\\", "/"),
                       original_file=str(source), sha256=digest))
    EVIDENCE.append(dict(id=eid, kind=kind, date=date, file=str(target.relative_to(OUT)).replace("\\", "/"), description=description))

for eid, src, dest, date, desc in [
    ("L01", "logs/build_stage1.log", "Build_Stage1_20261024.log", "2026-10-24", "Original first-stage ARM build output."),
    ("L03", "logs/build_sensor_monitor.log", "Build_Sensor_Monitor_20261029.log", "2026-10-29", "Original ADC and SHT31 firmware build output."),
    ("L04", "logs/build_mq3b_heater.log", "Build_First_Heater_20261029.log", "2026-10-29", "Original first-heater firmware build output."),
    ("L05", "logs/build_heaters_1_2_3.log", "Build_Three_Heaters_20261101.log", "2026-11-01", "Original three-heater firmware build output."),
    ("L07", "logs/uart_reader_initial_test.log", "UART_Initial_No_Data_20261101.log", "2026-11-01", "COM3 opened but no valid data was received."),
    ("L09", "logs/ssd1306_validation.md", "OLED_Host_Validation_20261101.md", "2026-11-01", "Original English OLED build and host-test record; simulated tests are identified."),
    ("L10", "logs/build_ssd1306.log", "Build_OLED_20261101.log", "2026-11-01", "Original OLED firmware build output."),
    ("L14", "logs/uart_two_wire_20261106_2f8197b9.log", "UART_TX_Connected_20261106.log", "2026-11-06", "Original zero-byte/BREAK comparison log."),
    ("L15", "logs/uart_rxd_disconnected_20261106_ce702212.log", "UART_RX_Disconnected_20261106.log", "2026-11-06", "Original disconnected-RX comparison log."),
    ("L17", "logs/uart_d3_removed_20261108_c70b084f.log", "UART_After_D3_Removal_20261108.log", "2026-11-08", "Original successful capture: 777 bytes, 12 valid rows."),
]:
    copy_evidence(eid, src, "Logs/" + dest, "Original saved log", date, desc)

IMAGES = [
    ("F01", "logs/ssd1306_layout_preview.png", "OLED_Framebuffer_Preview.png", "2026-11-01", "Host-generated OLED preview with simulated values; not a board photograph."),
    ("F02", "output/pcb_uart_d3_location/D3_location.png", "UART_D3_Location.png", "2026-11-06", "Rendering from the supplied PCB, used to locate D3 and J3; not a photograph."),
    ("F03", "output/pcb_uart_d3_location/D3_copper_connection.png", "UART_D3_Copper_Route.png", "2026-11-06", "PCB copper-route interpretation for the UART TX branch."),
    ("F04", "tmp/english_ui_review/collector_live.png", "Collector_English_UI_Test.png", "2026-11-20", "English collector layout test with a test packet; not a live fruit measurement."),
    ("F05", "tmp/english_ui_review/detector_banana_normal.png", "Banana_Detector_English_Replay.png", "2026-11-20", "Historical banana replay used for the English interface review."),
    ("F06", "tmp/quad_chart_review/新鲜苹果_1_result.png", "Apple_Four_Chart_Replay.png", "2026-11-25", "Saved apple data replay in the four-chart interface."),
    ("F07", "tmp/quad_chart_review/新鲜梨_1_result.png", "Pear_Four_Chart_Replay.png", "2026-11-25", "Saved pear reference replay in the four-chart interface."),
    ("F08", "output/figures/peak_exclusion_20261206/01_detector_full_interface.png", "Full_Interface_Transient_Replay.png", "2026-12-06", "Full historical replay of a November 20 banana record; two boundaries mark the skipped transient."),
    ("F09", "output/figures/peak_exclusion_20261206/02_increase_above_baseline.png", "Increase_Above_Baseline.png", "2026-12-06", "Raw and filtered baseline-relative response from the same recording as F08."),
]
for eid, source, name, date, desc in IMAGES:
    copy_evidence(eid, source, "Images/" + name, "Image with stated provenance", date, desc)

for eid, src, dest, desc in [
    ("D01", "logs/uart_d3_removed_20261108_c70b084f.bin", "UART_After_D3_Removal.bin", "Original UART byte capture matching L17."),
    ("D02", "output/banana_training/腐烂  _香蕉1/baseline_01.csv", "Banana_Legacy_Baseline.csv", "Example separate baseline from the first rotten-banana group."),
    ("D02", "output/banana_training/腐烂  _香蕉1/banana_01.csv", "Banana_Legacy_Response.csv", "Example response paired with the legacy baseline."),
    ("D03", "output/banana_training/腐烂香蕉_1/1.csv", "Banana_Continuous_Rotten_Example.csv", "Example continuous rotten-banana recording."),
    ("D03", "output/banana_training/新鲜香蕉_1/1.csv", "Banana_Continuous_Fresh_Example.csv", "Example continuous fresh-banana recording."),
    ("D04", "output/banana_detection/banana_20261109_162017_987627f6.csv", "Banana_Model_Access_Review_20261109.csv", "Saved recording associated with the model-file access error."),
    ("D05", "output/banana_detection/banana_20261120_130511_d3b0c177.csv", "Banana_Transient_Example_20261120.csv", "Unchanged measurement behind F08 and F09."),
    ("D06", "output/apple_training/新鲜苹果_1/1.csv", "Apple_Original_Fresh_Example.csv", "Example from the original ten-record fresh-apple class."),
    ("D06", "output/apple_training/氧化苹果_1/1.csv", "Apple_Original_Oxidized_Example.csv", "Example from the original ten-record oxidized-apple class."),
    ("D07", "output/pear_training/新鲜梨_1/1.csv", "Pear_Fresh_Reference.csv", "Original fresh pear reference."),
    ("D07", "output/pear_training/氧化梨_1/1.csv", "Pear_Oxidized_Reference.csv", "Original oxidized pear reference."),
    ("D08", "output/apple_detection/apple_20261202_144149_9c89dc1e.csv", "Apple_Response_Review_20261202.csv", "Saved record used to investigate an apple false-positive."),
]:
    copy_evidence(eid, src, "Data_Examples/" + dest, "Unchanged source data example", "See associated notebook entry", desc)

copy_evidence("R01", "output/individual_progress_report/ECE445_Team29_Zhenyu_Zhang_Individual_Progress_Report.pdf",
              "Reports/Individual_Progress_Report_20261101.pdf", "Previously prepared English report", "2026-11-01", "Earlier report, included as documentation of work completed at that stage.")
copy_evidence("M02", "output/channel_response_review/response_summary_20261125.json",
              "Analysis/Channel_Response_Summary_20261125.json", "Saved numerical analysis", "2026-11-25", "Retained per-channel response summaries and source-file hashes.")
copy_evidence("M03", "output/figures/peak_exclusion_20261206/provenance.json",
              "Analysis/Transient_Figure_Provenance_20261206.json", "Saved figure provenance", "2026-12-06", "Original recording/model hashes, sampling windows, and figure values.")

NOTES = """ENGLISH SOURCE NOTES
Prepared 2026-12-07 from retained records. These are English summaries, not newly performed hardware tests.

L02. Sensor and heater board checks, 2026-10-29 and 2026-11-01
The saved sensor-monitor note reports a verified download, advancing ADC/SHT31 counters, RAW approximately [125,0,0,0], voltages approximately [100,0,0,0] mV, VDDA 3285 mV, temperature 25.55 C, and humidity 39.83% RH. Only the first gas sensor was installed at that point. The first-heater note reports heater mask 1 and zero recorded sampling errors. The three-heater extension built successfully on November 1; its own note says ST-Link was not detected for a new download during that check.
Original sources: logs/sensor_monitor_hardware_check.md, logs/mq3b_heater_hardware_check.md, logs/heaters_1_2_3_validation.md.

L06. UART/driver audit, 2026-11-01
The saved audit identified a CP210x device on COM3 and matching 115200/8N1 settings with no flow control. The board Flash matched the built firmware. Registers showed the configured USART1 path and a running application. Physical TX reception still failed, so the software/driver review did not by itself prove a good pin waveform.
Original source: logs/uart_driver_firmware_audit_20261101.md.

L08. Reader verification, 2026-11-01
The C++ reader compiled and passed protocol tests. It opened COM3 but received zero bytes during the initial test. Later read-only ST-Link checks found increasing uptime and valid sensor states, while UART tests still returned no valid rows.
Original source: tools/uart_reader/verification.md.

L11. Reset/startup follow-up, supplied 2026-12-07
The user clarified that the abnormal reset voltage and intermittent standalone startup recovered spontaneously after about one day, without a dedicated repair. Temperature or static effects were suggested possibilities; neither cause was verified. The inferred recovery date around 2026-11-02 is approximate.

L12. Progress report verification, 2026-11-01
The retained validation reports 11 pages, 10 references, 3 figures, and 4 tables. Simulation was planned rather than completed at that point.
Original source: logs/ipr_report_validation_20261101.json.

L13. Garbled UART capture review, 2026-11-06
The saved analysis records 70,352 bytes and zero valid sensor rows, including after the tested byte transformations. The log comparison L14/L15 records BREAK with the signal connected, and no BREAK with RX disconnected.
Original source: logs/uart_decode_analysis_20261106.json.

L16. PCB route evidence, 2026-11-06
The retained KiCad-derived figures identify PA9/U1 pin 30, J3-2, and the D3 protection branch. This is design connectivity evidence, not a physical solder-joint measurement.
Original source: output/pcb_uart_d3_location/uart_tx_copper_geometry.json.

L18. Collection and integration summary
The collector and detector share a C++ COM reader and a C# decoder. The six-column collection CSV stores CH0-CH3 mV, temperature C, and humidity %RH. Detector recordings also store elapsed_s and mcu_ms. The fourth channel can be reconstructed from raw ADC and VDDA in the same packet. The collector supports start, pause, resume, finish, and conversion of historical LOG/BIN/CSV records. The detector saves a run before invoking Python inference.

ARCHIVE NOTE
Several early clipboard screenshot paths from the conversation no longer exist in the Windows temporary folder. They have not been recreated or presented as original images. Available retained logs and the images listed in Evidence_Index.csv provide the supporting material in this package. A UI test capture and a recorded-data replay are labeled as such.
"""
notes_path = OUT / "Evidence/English_Source_Notes.txt"
notes_path.write_text(NOTES, encoding="utf-8")
for eid in ("L02", "L06", "L08", "L11", "L12", "L13", "L16", "L18"):
    EVIDENCE.append(dict(id=eid, kind="English source summary", date="See note heading", file="Evidence/English_Source_Notes.txt", description="See the matching numbered note. Original machine logs are included where applicable."))

model = json.loads((ROOT / "tools/banana_classifier/model.json").read_text(encoding="utf-8-sig"))
original_apple_path = ROOT / "backups/apple_before_transient_20261202_4ff55d2f/tools/banana_classifier/apple_model.json"
apple = json.loads(original_apple_path.read_text(encoding="utf-8-sig"))
pear = json.loads((ROOT / "tools/banana_classifier/pear_model.json").read_text(encoding="utf-8-sig"))
summary = {
    "description": "English development summary; not a deployable model file.",
    "banana": {"curves": 44, "channels": ["CH0", "CH1", "CH2"],
               "method": "Standardized peak and two slope features, preset weighted combination, L2 logistic regression.",
               "validation": "Five whole-banana groups held out in turn; final recorded binary comparison 38/44.",
               "model_sha256": hashlib.sha256((ROOT / "tools/banana_classifier/model.json").read_bytes()).hexdigest()},
    "original_apple": {"curves": 20, "class_recordings": [10,10], "physical_apples_reported": 2,
                       "channels": ["CH0", "CH1", "CH2", "CH3"], "method": "Four-channel weighted logistic regression.",
                       "validation": {key: apple["validation"].get(key) for key in ("method", "correct", "total")},
                       "model_sha256": hashlib.sha256(original_apple_path.read_bytes()).hexdigest()},
    "later_apple": {"method": "Separate stable-response screening path; original training results belong to the original model only."},
    "pear": {"curves": 2, "method": "Two-reference weighted feature interpolation.", "independent_validation": "Not reported."},
    "feature_processing": ["Baseline median and baseline subtraction", "MAD-based response-onset detection where configured",
                           "Hampel outlier replacement", "Median stage for later transient-handling versions", "Triangular weighted smoothing", "Least-squares original and filtered slopes", "Maximum filtered increment in the analysis window"],
    "logistic_solver": {"implementation": "Python and NumPy", "optimizer": "Newton/IRLS-type update", "batch": "All complete recording-level samples", "maximum_updates": 50, "convergence_step_norm": 1e-9, "l2": 0.25},
}
model_summary = OUT / "Evidence/Analysis/Model_Development_Summary_EN.json"
model_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
EVIDENCE.append(dict(id="M01", kind="English analysis summary", date="Prepared 2026-12-07", file=str(model_summary.relative_to(OUT)).replace("\\", "/"), description="Methods, sample units, original apple evaluation, and current banana evaluation."))

def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)

write_csv(OUT / "Chronology.csv", ["id", "date", "title", "problem", "work", "result", "evidence", "next_step", "date_basis"], ENTRIES)
write_csv(OUT / "Evidence_Index.csv", ["id", "kind", "date", "file", "description"], EVIDENCE)
write_csv(OUT / "Evidence/Source_File_Manifest.csv", ["evidence_id", "packaged_file", "original_file", "sha256"], COPIES)
chat_rows = []
for turn in sorted(HISTORY, key=lambda t:t["startedAt"]):
    local = datetime.fromtimestamp(turn["startedAt"], TZ)
    chat_rows.append(dict(date=local.date().isoformat(), time=local.strftime("%H:%M:%S"), timezone="America/Chicago",
                          turn_id=turn["id"], user_messages=sum(m["type"]=="userMessage" for m in turn["messages"]),
                          final_response_available=any(m.get("phase")=="final_answer" for m in turn["messages"])))
write_csv(OUT / "Conversation_Date_Index.csv", ["date", "time", "timezone", "turn_id", "user_messages", "final_response_available"], chat_rows)

doc = Document()
section = doc.sections[0]
section.page_width = Inches(8.5); section.page_height = Inches(11)
section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
section.header_distance = section.footer_distance = Inches(.45)
for name in ("Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "Heading 3", "Caption", "Header", "Footer"):
    style = doc.styles[name]
    style.font.name = "Times New Roman"; style.font.color.rgb = RGBColor(0,0,0)
    rpr = style.element.get_or_add_rPr(); fonts = rpr.find(qn("w:rFonts"))
    if fonts is None: fonts = OxmlElement("w:rFonts"); rpr.append(fonts)
    for key in ("ascii", "hAnsi", "eastAsia", "cs"): fonts.set(qn("w:"+key), "Times New Roman")
    for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"): fonts.attrib.pop(qn("w:"+key), None)
doc.styles["Normal"].font.size = Pt(12)
doc.styles["Normal"].paragraph_format.line_spacing = 1.1
doc.styles["Normal"].paragraph_format.space_after = Pt(6)
doc.styles["Title"].font.size = Pt(19)
doc.styles["Heading 1"].font.size = Pt(15)
doc.styles["Heading 1"].paragraph_format.space_before = Pt(12)
doc.styles["Heading 2"].font.size = Pt(12)
doc.styles["Heading 2"].font.bold = True
doc.styles["Heading 2"].paragraph_format.space_before = Pt(9)
doc.styles["Caption"].font.size = Pt(10)
doc.styles["Caption"].font.italic = False
for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"): border.set(qn("w:val"), "nil")
header = section.header.paragraphs[0]
header.text = "ECE 445 Team 29   Electronic Nose Development"
header.runs[0].font.size = Pt(10)
footer = section.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
field = OxmlElement("w:fldSimple"); field.set(qn("w:instr"), "PAGE"); footer._p.append(field)
doc.core_properties.title = "Electronic Nose Lab Notebook"
doc.core_properties.author = "Zhenyu Zhang"
doc.core_properties.subject = "Retrospective development records and supporting evidence"
doc.core_properties.comments = "Prepared on 2026-12-07 from dated conversations and retained project records."

HTML = []
def para(text, label=None):
    p = doc.add_paragraph()
    if label: p.add_run(label+" ").bold = True
    p.add_run(text)
    HTML.append("<p>"+("<strong>"+html.escape(label)+"</strong> " if label else "")+html.escape(text)+"</p>")
    return p
def heading(text, level=1):
    doc.add_heading(text, level)
    HTML.append(f"<h{min(level+1,4)}>{html.escape(text)}</h{min(level+1,4)}>")
def table(headers, rows, widths=None):
    t=doc.add_table(rows=1, cols=len(headers)); t.autofit=False
    if widths:
        for column,width in zip(t.columns,widths): column.width=Inches(width)
    for cell,text in zip(t.rows[0].cells,headers): cell.text=text
    for row in rows:
        cells=t.add_row().cells
        for cell,text in zip(cells,row): cell.text=str(text)
    for ir,row in enumerate(t.rows):
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(4); p.paragraph_format.line_spacing=1.0
                for run in p.runs: run.font.size=Pt(10); run.bold=(ir==0)
            tcpr=cell._tc.get_or_add_tcPr(); borders=OxmlElement("w:tcBorders")
            for side in ("top","left","bottom","right"):
                edge=OxmlElement("w:"+side); edge.set(qn("w:val"),"single"); edge.set(qn("w:sz"),"4"); edge.set(qn("w:color"),"D9D9D9"); borders.append(edge)
            tcpr.append(borders)
            if ir==0:
                shade=OxmlElement("w:shd"); shade.set(qn("w:fill"),"EEEEEE"); tcpr.append(shade)
        if ir==0:
            repeat=OxmlElement("w:tblHeader"); row._tr.get_or_add_trPr().append(repeat)
    HTML.append("<table><thead><tr>"+"".join("<th>"+html.escape(h)+"</th>" for h in headers)+"</tr></thead><tbody>"+"".join("<tr>"+"".join("<td>"+html.escape(str(v))+"</td>" for v in row)+"</tr>" for row in rows)+"</tbody></table>")
    return t
def image_figure(eid, caption, width=6.4):
    record=next(e for e in EVIDENCE if e["id"]==eid)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(OUT/record["file"]), width=Inches(width))
    cp=doc.add_paragraph(caption,style="Caption")
    HTML.append('<figure><img src="'+html.escape(record["file"])+ '"><figcaption>'+html.escape(caption)+"</figcaption></figure>")

doc.add_paragraph("Electronic Nose Lab Notebook", style="Title")
HTML.append("<h1>Electronic Nose Lab Notebook</h1>")
para("Zhenyu Zhang\nECE 445, Team 29\nRecorded development period: October 24 to December 6, 2026\nRetrospective compilation: December 7, 2026")
heading("Scope and record basis")
para("This notebook summarizes my work on bringing up the custom electronic-nose PCB, acquiring sensor data, building the Windows collection and detection tools, and evaluating fruit-response features. It consolidates repeated discussions into the major engineering steps rather than reproducing the conversation verbatim.")
para("Dates were reconstructed from the current project's conversation timestamps and checked against saved logs, source data, and dated backups. All times are interpreted in America/Chicago. Earlier component-preparation work has no exact date. The spontaneous recovery of the reset issue is an approximate date clarified retrospectively on December 7.")
para("Evidence distinguishes board measurements, software builds, host simulations, PCB renderings, and historical-data replays. A replay screenshot demonstrates the software's handling of a retained recording; it is not described as a new physical experiment.")
heading("Personal contribution")
para("My primary role was STM32 software configuration and system integration. I also participated in sensor selection, component preparation and desoldering, soldering assistance, extra wiring, and multimeter checks. These activities connected the team's PCB and signal-conditioning work to a readable and usable acquisition system.")
heading("Package contents")
para("The package contains this editable notebook and its PDF, an English chronology, an evidence index, original machine logs, representative unchanged data files, and retained figures at full resolution. English source notes explain the earlier records and the later reset clarification. The conversation date index supports chronology without duplicating the full chat.")
doc.add_page_break(); HTML.append("<hr>")
heading("Chronological overview")
overview = [
    ("Dates unrecorded", "Sensor selection, component preparation, desoldering, soldering and voltage checks", "P00"),
    ("Oct 24", "PCB/tutorial review and first-stage firmware build", "E01-E02"),
    ("Oct 29", "Programming, ADC/SHT31 live readings and first heater", "E03-E05"),
    ("Nov 1", "Heater extension, UART/driver checks, OLED, startup investigation and progress report", "E06-E10"),
    ("About Nov 2", "Startup/reset symptom recovered spontaneously, as later clarified", "E11"),
    ("Nov 6", "UART framing-error comparisons and D3 route inspection", "E12-E13"),
    ("Nov 8", "UART recovery, collector, fourth-channel support and first fruit trials", "E14-E16"),
    ("Nov 9", "Feature comparisons, first detector, fresh data, smoothing and model-file access fix", "E17-E20"),
    ("Nov 12", "Code responsibilities and feature mathematics documented", "E21"),
    ("Nov 20", "MQ-138 alignment, transient handling, multi-channel banana, apple, English UI and pear", "E22-E26"),
    ("Nov 25", "Four separate charts and channel-response summaries", "E27"),
    ("Dec 2-3", "Apple response review, clearer gas labels and method documentation", "E28-E29"),
    ("Dec 6", "Matching interface and baseline-increment evidence figures", "E30"),
]
table(["2026 date", "Main work", "Entries"],overview,[.9,4.6,1.0])
para("Detailed entries follow. Evidence IDs refer to Evidence_Index.csv and to the files under Evidence/.")
doc.add_page_break(); HTML.append("<hr>")
heading("Development entries")
current_date=None
for item in ENTRIES:
    if item["date"]!=current_date:
        heading(item["date"]); current_date=item["date"]
    heading(item["id"]+". "+item["title"],2)
    para(item["problem"],"Problem or objective:")
    para(item["work"],"Work performed:")
    para(item["result"],"Observation and outcome:")
    if item["next_step"]: para(item["next_step"],"Follow-up:")
    p=para(item["evidence"],"Evidence:")
    for run in p.runs: run.font.size=Pt(10)
    if item["date_basis"]!="Chat timestamps and retained project artifacts":
        p=para(item["date_basis"],"Date basis:")
        for run in p.runs: run.font.size=Pt(10)

heading("Appendix A. Software and data path")
table(["Part", "Language", "Principal files and purpose"],[
    ("Firmware", "C", "ElectronicNose_BringUp/Core/Src/main.c and sensor_monitor.c: initialization, sampling and periodic tasks."),
    ("Voltage conversion", "C", "sensor_math.c: ADC counts and VDDA-based mV conversion."),
    ("OLED", "C", "oled_view.c and oled_display.c: text/pixels, framebuffer and I2C transfer."),
    ("Serial reader", "C++", "tools/uart_reader/uart_reader.cpp: open the COM port and receive UART bytes."),
    ("Collector", "C#", "tools/uart_collector/CollectorForm.cs: interface; CaptureData.cs: decode and CSV writing."),
    ("Detector", "C#", "tools/banana_detector/DetectorForm.cs: interface; Detection.cs: save recording and call inference."),
    ("Analysis", "Python", "tools/banana_classifier/banana_classifier.py: preprocessing, features and inference; train.py, train_apple.py and train_pear.py: model/reference generation."),
],[1.1,.95,4.45])
para("The collection CSV uses ch0_mv, ch1_mv, ch2_mv, ch3_mv, temperature_c, and humidity_rh_pct. Detector recordings additionally keep elapsed_s and mcu_ms. The PC application first saves the recording, then loads the matching fruit analysis and displays its result.")
doc.add_page_break(); HTML.append("<hr>")
heading("Appendix B. Calculations used in the project")
para("ADC input voltage is estimated from the 12-bit raw reading and the estimated analog reference supply:")
para("V_ADC(mV) approximately equals RAW x VDDA(mV) / 4095.")
para("For a response curve, B is the median empty-chamber baseline and delta_i = V_i - B. A filtered peak is the maximum filtered delta within the selected analysis window. Slopes are fitted by least squares over the selected early points of that same window, with units of mV per recorded sample.")
para("The triangular five-point smoother uses weights 1, 2, 3, 2, 1, divided by their sum. Hampel processing uses a local median and median absolute deviation to identify isolated outliers. Later transient-handling versions also use a moving median and omit an initial response interval.")
para("For the trained logistic models, standardized features are combined into a weighted response M and mapped to a score p = 1 / (1 + exp(-(b + aM))). Training adjusts the mapping using full batches of complete recording-level examples and a regularized Newton/IRLS-type update. The preset feature contribution pattern is distinct from the fitted mapping parameters.")
table(["Analysis", "Data and feature basis", "Recorded evaluation"],[
    ("Banana", "44 curves; CH0-CH2; filtered peak plus raw/filtered slopes", "Final grouped binary comparison: 38/44 recordings. Displayed Normal is an intermediate band."),
    ("Original apple", "20 curves, ten per class; four channels; repeated recordings of two apples", "Original five-fold blocked recording comparison: 17/20."),
    ("Later apple", "Separate stable-response screening path", "Kept distinct from the original model's training result."),
    ("Pear", "One fresh and one oxidized reference; four-channel feature interpolation", "Reference replay; no independent held-out result."),
],[1.0,3.0,2.5])
para("Temperature and humidity were saved as contextual measurements. The gas-channel labels in the interface identify sensor-response categories; the reported values remain voltages rather than calibrated gas concentrations.")

doc.add_page_break(); HTML.append("<hr>")
heading("Appendix C. Selected evidence figures")
para("Full-resolution images are included under Evidence/Images. Small text inside an interface overview is best read in the original PNG. Figure dates identify when the retained image was produced, which can differ from the date of the underlying recording.")
image_figure("F01", "Figure 1. OLED framebuffer preview produced during the November 1 host tests. The values are simulated layout examples, not measurements from a photographed screen.",4.2)
image_figure("F02", "Figure 2. D3 location identified from the PCB export during the November 6 UART investigation. The successful November 8 receive log provides the later before/after functional evidence.")
for eid,caption in [
    ("F04", "Figure 3. English collector interface test retained on November 20. This is a software test-packet capture; the original November 8 UART log separately documents physical reception."),
    ("F07", "Figure 4. Four independent channel plots replaying the saved fresh-pear reference during the November 25 interface review. Independent vertical axes make each channel's change visible."),
    ("F08", "Figure 5. Full historical replay prepared December 6 from a November 20 banana record. The shaded interval between the dashed boundaries is omitted from feature extraction, while raw readings remain visible."),
    ("F09", "Figure 6. Increase above baseline for the same banana record. Baseline 984.5 mV; raw peak increment 68.5 mV; filtered analysis peak 40.5 mV. Boundaries are records 13 and 23, and the analysis window is records 23-52."),
]:
    doc.add_page_break(); HTML.append("<hr>"); image_figure(eid,caption)

heading("Record closure")
para("This retrospective compilation was completed on December 7, 2026. It incorporates my clarification that the reset/startup condition recovered after about one day. No new hardware measurements or model-training runs were performed in preparing this notebook.")
docx_path=OUT/(STEM+".docx")
doc.save(docx_path)
html_doc="""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Electronic Nose Lab Notebook</title><style>body{font:12pt 'Times New Roman',serif;line-height:1.25;max-width:7.5in;margin:2rem auto;color:#111}h1{font-size:20pt}h2{font-size:15pt;margin-top:1.3em}h3{font-size:12pt}p{margin:.4em 0 .6em}table{border-collapse:collapse;width:100%;font-size:10pt}td,th{border:1px solid #d9d9d9;padding:5px;text-align:left;vertical-align:top}th{background:#eee}figure{margin:1rem 0}img{max-width:100%;height:auto}figcaption{font-size:10pt}hr{border:0;break-before:page}@media print{@page{size:Letter;margin:1in}body{margin:0;max-width:none}h2,h3{break-after:avoid}figure{break-inside:avoid}}</style></head><body>"""+"\n".join(HTML)+"</body></html>"
(OUT / "Lab_Notebook_Editable.html").write_text(html_doc,encoding="utf-8")
(OUT / "README.txt").write_text("""ECE 445 TEAM 29 - LAB NOTEBOOK PACKAGE
Prepared December 7, 2026. All authored narrative and captions are in English.

START HERE
1. Read ECE445_Team29_Zhenyu_Zhang_Lab_Notebook.pdf.
2. Use the DOCX for editing. Lab_Notebook_Editable.html is an additional editable/readable copy.
3. Chronology.csv contains the detailed dated entries.
4. Evidence_Index.csv identifies the retained figures, logs, examples and English source notes.
5. Open Evidence/Images PNG files for full-resolution views.

RECORD BASIS
This is a retrospective compilation of the software bring-up and integration conversation and retained project artifacts. It consolidates repeated troubleshooting and trial discussions. Dates are based on America/Chicago conversation timestamps and saved records. Early component work is undated; the reset recovery date is approximate and based on the user's December 7 recollection.

EVIDENCE
Images are labeled as PCB renderings, host-test previews or historical-data replays where applicable. Early temporary clipboard images that are no longer available have not been recreated. Unchanged source data examples and original logs are included; they are representative examples, not the entire project or training archive. English_Source_Notes.txt summarizes the earlier source notes. Source_File_Manifest.csv records the origin and SHA-256 of copied files. Original-path metadata can retain the source directory names.

The notebook keeps the original apple training exercise distinct from later response screening. The earlier individual progress report is included only as an existing dated supporting document.
""",encoding="utf-8")
print(json.dumps({"entries":len(ENTRIES),"reviewed_completed_turns":len(HISTORY),"copied_evidence_files":len(COPIES),"docx":str(docx_path)},indent=2))
