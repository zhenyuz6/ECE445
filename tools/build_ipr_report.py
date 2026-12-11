from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BASE = Path(r'D:\STM32CubeIDE_1.19.0\final')
OUT = BASE / 'output' / 'individual_progress_report'
ASSETS = BASE / 'tmp' / 'ipr_assets'
OUT.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(parents=True, exist_ok=True)
DOCX = OUT / 'ECE445_Team29_Zhenyu_Zhang_Individual_Progress_Report.docx'

FONT = Path(r'C:\Windows\Fonts\times.ttf')
BOLD = Path(r'C:\Windows\Fonts\timesbd.ttf')
SANS = Path(r'C:\Windows\Fonts\arial.ttf')

def picture_setup(w, h):
    im = Image.new('RGB', (w, h), 'white')
    return im, ImageDraw.Draw(im)

def centered(draw, box, text, size=30, bold=False):
    font = ImageFont.truetype(str(BOLD if bold else SANS), size)
    x0, y0, x1, y1 = box
    bb = draw.multiline_textbbox((0, 0), text, font=font, spacing=8, align='center')
    draw.multiline_text(((x0+x1-bb[2])/2, (y0+y1-bb[3])/2-2), text,
                        font=font, fill='black', spacing=8, align='center')

def box(draw, rect, text, size=28):
    draw.rectangle(rect, fill='#F4F4F4', outline='black', width=3)
    centered(draw, rect, text, size)

def arrow(draw, start, end):
    import math
    draw.line([start, end], fill='black', width=4)
    a = math.atan2(end[1]-start[1], end[0]-start[0])
    p = [(end[0]-18*math.cos(a-.4), end[1]-18*math.sin(a-.4)), end,
         (end[0]-18*math.cos(a+.4), end[1]-18*math.sin(a+.4))]
    draw.line(p, fill='black', width=4)

# Original diagrams drawn for this individual report, not copied from the team PDF.
im, dr = picture_setup(1800, 480)
box(dr, (35,65,350,205), 'Four MQ\nsensors', 32)
box(dr, (430,65,815,205), 'Divider and buffer\non the PCB', 30)
box(dr, (905,65,1285,205), 'STM32 firmware\nacquire and check', 30)
box(dr, (1380,65,1760,205), 'OLED\nreadings and status', 30)
for a,b in [((350,135),(430,135)), ((815,135),(905,135)), ((1285,135),(1380,135))]:arrow(dr,a,b)
box(dr, (905,295,1285,425), 'SHT31\ntemperature and humidity', 28)
arrow(dr, (1095,295),(1095,205))
centered(dr,(30,280,820,430),'Board power and heater switches support acquisition\nMy work connects assembly and measurements with firmware',27)
im.save(ASSETS/'system_flow.png',dpi=(300,300))

im, dr = picture_setup(1800, 440)
positions=[(20,70,310,205),(385,70,710,205),(785,70,1100,205),(1175,70,1490,205)]
labels=['Initialize peripherals\nand heater outputs','Read gas channels\nand reference','Read SHT31\nwhen due','Update OLED\none transfer at a time']
for r,t in zip(positions,labels):box(dr,r,t,26)
for i in range(3):arrow(dr,(positions[i][2],137),(positions[i+1][0],137))
dr.line([(1490,137),(1730,137),(1730,310),(550,310)],fill='black',width=4)
arrow(dr,(550,310),(550,205))
centered(dr,(1120,330,1775,420),'Repeat the main loop\nUART reporting remains available in firmware',25)
centered(dr,(25,330,1030,425),'Invalid readings are marked; a missing OLED is retried\nADC approximately 100 ms   SHT31 1000 ms   OLED 500 ms',25)
im.save(ASSETS/'firmware_flow.png',dpi=(300,300))

im, dr = picture_setup(1800, 470)
f=ImageFont.truetype(str(SANS),29)
dr.text((20,157),'Sensor output',font=f,fill='black')
dr.line([(230,180),(350,180)],fill='black',width=4)
zig=[(350,180),(365,160),(385,200),(405,160),(425,200),(445,160),(460,180)]
dr.line(zig,fill='black',width=4)
dr.line([(460,180),(730,180),(800,180)],fill='black',width=4)
dr.ellipse((606,173,620,187),fill='black')
dr.line([(613,180),(613,245)],fill='black',width=4)
dr.line([(613,245),(593,260),(633,280),(593,300),(633,320),(613,335)],fill='black',width=4)
dr.line([(613,335),(613,380)],fill='black',width=4)
dr.line([(575,380),(650,380)],fill='black',width=4)
dr.line([(586,392),(639,392)],fill='black',width=4)
dr.line([(598,404),(627,404)],fill='black',width=4)
dr.text((300,90),'R7 100 kΩ',font=f,fill='black')
dr.text((350,280),'R11 150 kΩ',font=f,fill='black')
dr.line([(730,180),(730,267)],fill='black',width=4)
dr.line([(705,267),(755,267)],fill='black',width=4)
dr.line([(705,282),(755,282)],fill='black',width=4)
dr.line([(730,282),(730,380)],fill='black',width=4)
dr.line([(695,380),(765,380)],fill='black',width=4)
dr.line([(706,392),(754,392)],fill='black',width=4)
dr.line([(718,404),(743,404)],fill='black',width=4)
dr.text((775,290),'C16\n100 nF',font=f,fill='black',spacing=8)
box(dr,(965,105,1280,250),'MCP6004\nvoltage follower',28)
arrow(dr,(800,180),(965,180))
dr.line([(1280,180),(1370,180)],fill='black',width=4)
dr.line([(1370,180),(1385,160),(1405,200),(1425,160),(1445,200),(1465,160),(1480,180)],fill='black',width=4)
arrow(dr,(1480,180),(1750,180))
dr.text((1340,90),'R15 100 Ω',font=f,fill='black')
dr.text((1540,215),'PA0 ADC input',font=f,fill='black')
centered(dr,(975,320,1760,430),'Nominal voltage ratio 0.600\nThe other three channels use the same arrangement',27)
im.save(ASSETS/'analog_path.png',dpi=(300,300))

doc=Document()
sec=doc.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=sec.bottom_margin=sec.left_margin=sec.right_margin=Inches(1)
sec.header_distance=sec.footer_distance=Inches(.5)
styles=doc.styles
for name in ['Normal','Body Text','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption']:
    s=styles[name]
    s.font.name='Times New Roman';s.font.color.rgb=RGBColor(0,0,0)
    rfonts=s._element.get_or_add_rPr().rFonts
    for attr in list(rfonts.attrib):
        if 'theme' in attr.lower():del rfonts.attrib[attr]
    for key in ['ascii','hAnsi','eastAsia','cs']:rfonts.set(qn('w:'+key),'Times New Roman')
    for border in list(s.element.get_or_add_pPr().findall(qn('w:pBdr'))):s.element.pPr.remove(border)
normal=styles['Normal'];normal.font.size=Pt(12)
normal.paragraph_format.line_spacing=1.05
normal.paragraph_format.space_after=Pt(6)
normal.paragraph_format.widow_control=True
for name,size in [('Heading 1',16),('Heading 2',12),('Heading 3',12)]:
    s=styles[name];s.font.size=Pt(size);s.font.bold=True
    s.paragraph_format.space_before=Pt(10);s.paragraph_format.space_after=Pt(7)
    s.paragraph_format.keep_with_next=True
styles['Title'].font.size=Pt(24);styles['Title'].font.bold=True
styles['Subtitle'].font.size=Pt(16)
styles['Caption'].font.size=Pt(10);styles['Caption'].font.italic=False
styles['Caption'].font.bold=False
styles['Caption'].paragraph_format.space_after=Pt(8)
styles['Caption'].paragraph_format.line_spacing=1.0
front=styles.add_style('Front Heading',WD_STYLE_TYPE.PARAGRAPH)
front.base_style=styles['Heading 1']
front.font.name='Times New Roman';front.font.size=Pt(16);front.font.color.rgb=RGBColor(0,0,0)
outline=OxmlElement('w:outlineLvl');outline.set(qn('w:val'),'9');front.element.get_or_add_pPr().append(outline)

body_words=[]
def para(text, style=None):
    p=doc.add_paragraph(text,style)
    if not style:p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    body_words.append(text)
    return p
def heading(text,level=1):return doc.add_paragraph(text,f'Heading {level}')
def newpage():doc.add_page_break()
def fig(file,caption,width=6.4):
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next=True
    run=p.add_run();run.add_picture(str(ASSETS/file),width=Inches(width))
    inline=run._r.xpath('.//wp:docPr')
    if inline:inline[0].set('descr',caption)
    p=para(caption,'Caption');p.alignment=WD_ALIGN_PARAGRAPH.LEFT
def field(p,name,display='1'):
    f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),name)
    rr=OxmlElement('w:r');tt=OxmlElement('w:t');tt.text=display;rr.append(tt);f.append(rr);p._p.append(f)
def set_numbering(section,fmt,start):
    sp=section._sectPr
    for old in list(sp.findall(qn('w:pgNumType'))):sp.remove(old)
    e=OxmlElement('w:pgNumType');e.set(qn('w:fmt'),fmt);e.set(qn('w:start'),str(start));sp.append(e)
def footer(section):
    section.footer.is_linked_to_previous=False
    p=section.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after=Pt(0)
    field(p,'PAGE')
    for r in p.runs:r.font.size=Pt(10)
def table(title,headers,rows,widths):
    p=para(title,'Caption');p.paragraph_format.keep_with_next=True
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for i,w in enumerate(widths):t.columns[i].width=Inches(w)
    tPr=t._tbl.tblPr
    borders=OxmlElement('w:tblBorders')
    for edge in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement(f'w:{edge}');e.set(qn('w:val'),'single');e.set(qn('w:sz'),'5');e.set(qn('w:color'),'D9D9D9');borders.append(e)
    tPr.append(borders)
    margins=OxmlElement('w:tblCellMar')
    for edge,v in [('top',70),('bottom',70),('left',85),('right',85)]:
        e=OxmlElement('w:'+edge);e.set(qn('w:w'),str(v));e.set(qn('w:type'),'dxa');margins.append(e)
    tPr.append(margins)
    for idx,data in enumerate([headers]+rows):
        row=t.rows[0] if idx==0 else t.add_row()
        pr=row._tr.get_or_add_trPr();ns=OxmlElement('w:cantSplit');pr.append(ns)
        if idx==0:
            th=OxmlElement('w:tblHeader');pr.append(th)
        for i,txt in enumerate(data):
            cell=row.cells[i];cell.width=Inches(widths[i]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=cell.paragraphs[0];p.paragraph_format.line_spacing=1.0;p.paragraph_format.space_after=Pt(0)
            p.alignment=WD_ALIGN_PARAGRAPH.LEFT
            r=p.add_run(txt);r.font.size=Pt(10.5);r.font.name='Times New Roman'
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E7E7E7' if idx==0 else ('F7F7F7' if idx%2==0 else 'FFFFFF'))
            cell._tc.get_or_add_tcPr().append(shade)
            if idx==0:r.bold=True
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t
def mr(text):
    r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=text;r.append(t);return r
def frac(a,b):
    f=OxmlElement('m:f');num=OxmlElement('m:num');den=OxmlElement('m:den')
    num.append(mr(a));den.append(mr(b));f.extend([num,den]);return f
def equation(parts,num):
    p=doc.add_paragraph();p.paragraph_format.space_after=Pt(8)
    tabs=p.paragraph_format.tab_stops;tabs.add_tab_stop(Inches(3.05),WD_ALIGN_PARAGRAPH.CENTER)
    # Right aligned equation numbers are set through OOXML to avoid layout tables.
    pp=p._p.get_or_add_pPr();tabsxml=pp.find(qn('w:tabs'))
    if tabsxml is None:tabsxml=OxmlElement('w:tabs');pp.append(tabsxml)
    for pos,align in [(4392,'center'),(9360,'right')]:
        tab=OxmlElement('w:tab');tab.set(qn('w:val'),align);tab.set(qn('w:pos'),str(pos));tabsxml.append(tab)
    p.add_run('\t');m=OxmlElement('m:oMath')
    for part in parts:m.append(mr(part) if isinstance(part,str) else part)
    p._p.append(m);p.add_run(f'\t({num})')
    return p

# Cover.
sec.different_first_page_header_footer=True
p=doc.add_paragraph();p.paragraph_format.space_after=Pt(62)
p=doc.add_paragraph('Compact Electronic Nose for Food Identification and Freshness Monitoring','Title')
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p=doc.add_paragraph('Individual Progress Report','Subtitle');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after=Pt(36)
for text in ['Zhenyu Zhang','zhenyuz6','Team 29','ECE 445 Senior Design Laboratory']:
    p=doc.add_paragraph(text);p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(7)
p=doc.add_paragraph('Teaching Assistant  Shengkun Cui');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before=Pt(24)
for text in ['November 1 2026','University of Illinois Urbana Champaign','Department of Electrical and Computer Engineering']:
    p=doc.add_paragraph(text);p.alignment=WD_ALIGN_PARAGRAPH.CENTER

# Front matter.
s=doc.add_section(WD_SECTION_START.NEW_PAGE);s.different_first_page_header_footer=False
set_numbering(s,'lowerRoman',2);footer(s)
doc.add_paragraph('Abstract','Front Heading')
para('My main contribution to Team 29 has been configuring and integrating the software that reads the electronic nose and makes its measurements visible. I also participated in sensor selection, removed bare sensors from purchased modules with a hot-air tool, assisted with assembly, and checked hardware voltages with a multimeter. These activities connected the team\'s printed circuit board (PCB) design with the firmware needed to test it.')
para('The current firmware acquires four analog channels, reads temperature and humidity, controls the installed sensor heaters, and displays measurements on an SSD1306 organic light-emitting diode (OLED) display. The display was added following teaching assistant (TA) feedback so that the team could inspect the board without relying entirely on the computer serial connection. Firmware download and local display operation have been demonstrated. Reliable computer-side data transfer and repeatable startup from Universal Serial Bus (USB) power still require verification. This report presents my design decisions, supporting calculations, available test evidence, and remaining work. A more detailed circuit simulation is specified as planned work; its results and fruit-classification performance are not claimed here.')
newpage()
doc.add_paragraph('Contents','Front Heading')
tocp=doc.add_paragraph()
toc=OxmlElement('w:fldSimple');toc.set(qn('w:instr'),'TOC \\o "1-2" \\h \\z \\u')
rr=OxmlElement('w:r');tt=OxmlElement('w:t');tt.text='Contents will be updated during document rendering.';rr.append(tt);toc.append(rr);tocp._p.append(toc)

# Main page 1.
s=doc.add_section(WD_SECTION_START.NEW_PAGE);set_numbering(s,'decimal',1);footer(s)
heading('1 Introduction')
para('Team 29 is developing a compact electronic nose to study the response of gas sensors to fruit and, eventually, estimate fruit type and condition. The team\'s printed circuit board (PCB) uses four MQ sensors, an STM32F072CBT6 microcontroller, and an SHT31 temperature and humidity sensor [1]. Our immediate task is to obtain dependable measurements from the assembled board. Fruit identification will require a later dataset and a separate evaluation of the resulting classification rules.')
para('I have mainly been responsible for the STM32 software configuration, firmware integration, and the tools used to observe the measurements. My work includes mapping the schematic signals to the microcontroller, reading the gas and environmental sensors, controlling heater outputs, and implementing an organic light-emitting diode (OLED) display. I also helped select the sensors, prepared components, assisted with soldering, and used a multimeter to compare actual voltages with the circuit\'s intended behavior. These measurements helped me work with my teammates on problems that could not be resolved from software alone.')
fig('system_flow.png','Figure 1. Relationship between the hardware signal path and my firmware and display work. Environmental data join the gas readings at the microcontroller.')
para('Figure 1 shows how my responsibilities connect to the rest of the project. The PCB power and analog circuits must provide suitable voltages before the firmware can produce useful data. In turn, the firmware helps the team inspect those circuits by displaying each channel separately. I did not independently design every board subsystem; I contributed to their assembly and verification while taking primary responsibility for software integration.')
para('As of this report, the board can be programmed through ST-Link and can show gas-channel readings and temperature and humidity on the OLED. The first three gas sensors have been installed and their heater controls enabled. The software includes a fourth channel, but this does not establish that all four physical sensors have passed response testing. The remaining work includes repeatable standalone startup, dependable experimental records, the planned simulation, and fruit-data collection and training.')

# Main page 2.
newpage();heading('2 Individual Design Work')
heading('2.1 Sensor selection and component preparation',2)
para('I participated in selecting MQ-3B, MQ135, MQ136, and MQ138 so that the system could observe several overlapping gas responses. The manufacturer lists alcohol sensitivity for MQ-3B and different response groups for the other sensors [2], [3]. Table 1 summarizes the selection rationale. A sensor name does not by itself identify a fruit: the combined response still needs to be measured under controlled conditions.')
table('Table 1. Selected sensing channels and their intended contributions [2], [3].',
      ['Channel','Sensor','Reason for including it'],[
      ['CH0','MQ-3B','Alcohol-sensitive response; useful for initial response checks.'],
      ['CH1','MQ135','Broad air-quality response that complements the other channels.'],
      ['CH2','MQ136','A different response associated with hydrogen sulfide sensitivity.'],
      ['CH3','MQ138','Broad volatile-organic-compound response for pattern comparison.']],
      [.65,.9,4.95])
para('The purchased sensors were supplied on development modules, whereas our PCB needed the bare sensing components. I used a hot-air tool to remove sensors from those modules and helped prepare the parts for assembly. I also assisted with soldering and the additional connections used during debugging. Reusing these parts made them available for the custom board, but removal and installation still require a functional check afterward; successful soldering alone does not verify a gas response.')
heading('2.2 Assembly and hardware measurements',2)
para('My hardware contribution also included checking whether measured voltages were reasonable for the nodes shown in the schematic. I used a multimeter during power, signal-path, and reset troubleshooting, and discussed the observations with my teammates. Comparing voltages at both ends of a component was especially useful because it connected a visible symptom to a particular part of the circuit.')
para('I purchased a Universal Serial Bus (USB) to serial adapter for the universal asynchronous receiver/transmitter (UART) interface and prepared the ST-Link connection. I also helped solder the extra wires needed for debugging and OLED integration. ST-Link provides a path for firmware download and inspection through the board\'s serial wire debug (SWD) connector [4]. I treated these connections as part of the system test setup: a working debugger is useful evidence, but it does not establish that the board starts correctly without it.')

# Main page 3.
newpage();heading('2.3 Firmware configuration and sensor acquisition',2)
para('I configured the STM32F072CBT6 project to match the assembled PCB. The four analog channels use PA0 through PA3. The gas readings are kept as 12-bit counts and also converted to millivolts. The device includes an analog-to-digital converter (ADC) and an internal voltage reference [5]. I used separate validity indicators so that a failed conversion or an unusable reference estimate would not be presented as a fresh voltage measurement.')
para('The firmware is configured to acquire the gas channels approximately every 100 ms. It reads the SHT31 over an inter-integrated circuit (I2C) bus approximately once per second and checks the data using the sensor\'s cyclic redundancy check (CRC) procedure [6]. These are programmed task intervals, rather than measured timing guarantees. A failed environmental read is flagged and retried without stopping gas acquisition. Figure 2 summarizes the main-loop sequence.')
fig('firmware_flow.png','Figure 2. Implemented acquisition and display sequence. Display data are transferred in small blocks so that the main loop can continue servicing acquisition.')
para('I enabled the first three active-high heater-control outputs after the corresponding sensors were installed. The fourth remains off. GPIO initialization starts the heater outputs low, and the fatal-error handler returns them low. This is a control implementation, not a measurement of heater temperature. Before collecting training data, I still need to establish a consistent warm-up procedure and verify the resulting baseline stability.')
heading('2.4 OLED display integration',2)
para('The initial interface relied on UART output to a computer. I checked serial settings and the adapter connection, but computer-side reception from the board was not established reliably. Following teaching assistant (TA) feedback, I proposed an additional OLED display so that the team could inspect the readings locally. I integrated an SSD1306 128 by 64 display on the existing I2C bus [7]. It shares PB6 and PB7 with the SHT31, using a separate device address.')
para('The OLED shows CH0 through CH3 as raw counts and millivolts, temperature, humidity, heater-control status, validity flags, and elapsed runtime. Its target refresh interval is 500 ms. The display has operated on the assembled board through the added wiring. It will serve as the main local output interface, with fruit and condition estimates added after training. The revised PCB adds an OLED signal connector and USB data capability; migrating and checking this revision remains future work.')

# Main page 4.
newpage();heading('2.5 Calculations and simulation',2)
para('I reviewed the analog path to understand what the firmware is measuring. Figure 3 reconstructs the first channel from the team schematic [1]. R7 and R11 reduce the sensor voltage, C16 filters the divider node, and the MCP6004 is connected as a voltage follower before the ADC input. The buffer helps separate the high-resistance divider from the sampling load; its nonideal behavior should be included in a detailed model [8], [9].')
fig('analog_path.png','Figure 3. Representative analog input path redrawn from the team schematic [1]. Component values are design values, not measurements of the assembled parts.',6.35)
equation(['K = ',frac('150 kΩ','100 kΩ + 150 kΩ'),' = 0.600'],1)
para('Equation (1) gives a nominal ADC input of 3.00 V for a 5.00 V sensor output. With 1% resistor limits, the largest ratio is approximately 0.6048. For an assumed 5.10 V maximum input, the predicted divider voltage is about 3.084 V. If the 3.3 V reference is at the team\'s lower 5% limit, 3.135 V, only about 51 mV of headroom remains. This is a conditional calculation before amplifier, transient, and measurement errors; it is not a verified input-margin result.')
equation(['VADC (mV) ≈ ',frac('RAW × VDDA (mV)','4095')],2)
para('The firmware uses Equation (2), rounded to the nearest millivolt. VDDA is estimated from the internal-reference reading and the factory calibration value measured at 3.3 V [5]. The ideal 12-bit step is VDDA/4096, about 0.806 mV at 3.3 V; the implemented division by 4095 is an endpoint approximation. The displayed voltage is after the 0.600 divider, not a gas concentration.')
para('With an ideal voltage source and negligible buffer-input loading, the divider resistance seen by C16 is 60 kΩ, giving a time constant of 6 ms. This describes the electrical filter, not sensor warm-up or chemical response. Detailed simulation remains planned: I will perform a direct-current (DC) input sweep, compare step and interference responses, and run a 1000-trial tolerance study. The model will include the buffer and an ADC sampling approximation [8], [9]. Parameter limits and random distributions will be documented, and worst-case combinations checked separately. No simulated curves or error distributions are reported as completed results in this draft.')

# Main page 5.
newpage();heading('3 Verification and Current Results')
heading('3.1 Firmware and acquisition checks',2)
para('I verified firmware download using the programming log and checked operation through the debugger before relying on an external interface. A download log reported successful verification, and Live Expressions allowed inspection of the sensor variables. This separated firmware execution from the UART reception problem. Table 2 distinguishes implemented behavior, available evidence, and verification that still needs to be completed.')
table('Table 2. Current implementation and verification status as of November 1 2026.',
      ['Function','Available evidence','Remaining verification'],[
      ['Firmware download','ST-Link reported a verified download; debugging and OLED operation were observed.','Repeat startup without the debugger.'],
      ['Analog acquisition','Four-channel firmware produces raw and millivolt fields; the first three sensors are installed.','Compare each channel with a meter; verify physical sensor responses.'],
      ['Temperature and humidity','SHT31 values are available through the acquisition and display path.','Compare with a reference instrument and observe drift.'],
      ['Heater control','The first three outputs are enabled in firmware; the fourth is off.','Measure heater operation, warm-up, and baseline stability.'],
      ['OLED display','A screen connected by additional wires has shown the implemented output.','Repeat power cycles and verify continued updates.'],
      ['UART output','115200 baud, 8 data bits, no parity, one stop bit are configured; adapter loopback worked.','Obtain a repeatable board-to-computer record.']],
      [1.05,2.95,2.5])
para('For the loopback check, the adapter was disconnected from the board, its transmit and receive pins were linked, and local echo was disabled in the terminal. Entering abc123 produced the returned text. This supports the basic adapter-and-terminal path, but it does not verify the board\'s transmit pin, wiring, or timing. Consequently I have not treated UART logging as completed.')
heading('3.2 Software checks and their limits',2)
para('The current Debug build completed with zero errors and zero warnings. Its reported text and initialized-data sizes total 25,060 bytes; initialized and zero-initialized static data total 3,512 bytes. These figures exclude runtime stack and heap use. Host-side tests also checked OLED formatting, channel ordering, complete frame transfer, address fallback, invalid data, and retry behavior with a simulated I2C interface. These tests check software behavior under supplied inputs; they do not measure gas sensitivity or establish physical display reliability.')

# Main page 6.
newpage();heading('3.3 Standalone startup investigation',2)
para('A remaining problem appears during some starts from USB power. The board has displayed data after programming, and the screen can remain active after ST-Link is removed. After power is disconnected and restored, however, the screen does not always start. Reconnecting ST-Link can restore the display. To distinguish a retained screen image from running firmware, I use the elapsed-seconds field as an indicator that acquisition and display updates continue. Table 3 summarizes the observations.')
table('Table 3. Reset-related observations recorded during integration.',
      ['Condition or node','Observed value or behavior'],[
      ['ST-Link connected','NRST approximately 3.3 V and stable.'],
      ['Failed standalone startup','NRST approximately 1.4 to 1.5 V; screen dark.'],
      ['Reset button pressed and released','NRST falls near 0 V and returns to about 1.45 V in the failing condition.'],
      ['Other reported checks','BOOT0 measured 0 V; OLED VCC measured 3.3 V. These were not a synchronized waveform capture.']],
      [2.05,4.45])
para('The schematic provides a 10 kΩ pull-up R29 and a 100 nF capacitor C20 on NRST [1]. Their nominal time constant is about 1 ms. This does not explain a long, stable intermediate voltage by ordinary charging alone. I also reported about 1.45 V at both ends of R29. Because its supply end should share the 3.3 V network with J2-1 and TP2, those readings need to be repeated with a fixed ground reference and the same connection state. A meter reading alone cannot distinguish a steady level from repeated reset pulses [5].')
heading('3.4 Tests still to be performed',2)
para('I will first record TP2 and NRST with ST-Link fully disconnected from the board, then compare them with the connected condition. If necessary, a waveform capture will determine whether reset pulses or supply changes are present. The cause has not yet been established, so I have not classified it as a confirmed schematic error.')
para('For voltage verification, I plan to compare the ADC indication with a multimeter at stable input levels near 0.5, 1.0, 2.0, and 3.0 V, one channel at a time. A provisional integration target is agreement within 20 mV; the measured error and instrument uncertainty will be recorded. I also plan ten independent USB power cycles, with all ten required to produce a changing runtime field and a display within three seconds. These are proposed acceptance checks, not completed test results. Fruit-response curves, channel repeatability, and classifier accuracy remain unmeasured.')

# Main page 7.
newpage();heading('4 Conclusion and Remaining Work')
heading('4.1 Progress assessment and schedule',2)
para('My work has moved the project from component preparation to a board that can acquire and display measurements. I have taken primary responsibility for firmware configuration and integration while sharing assembly and electrical checks with my teammates. The OLED addition gives us a practical local interface during testing. These tasks required coordination because board assembly, voltage checks, and firmware tests affected one another.')
para('Compared with the design-document schedule, integration is behind the planned complete computer logger and repeatable response testing [1]. Standalone startup, stable experimental records, and fruit training are the next priorities. Table 4 gives my proposed work windows. Tasks involving the revised board depend on its delivery; if it is delayed, I will continue acquisition and display checks on the current prototype while resolving the recording path.')
table('Table 4. Proposed remaining work and completion evidence.',
      ['Target window','Work','Completion evidence'],[
      ['Nov. 2 to 8','Verify startup and OLED updates; run analog simulations.','Power-cycle and meter records; clearly labeled simulation results.'],
      ['Nov. 9 to 15','Integrate the revised board when available; establish consistent fruit-data records.','Stable acquisition and a repeatable labeled recording procedure.'],
      ['Nov. 16 to 22','Collect pilot apple and banana data; develop initial classification rules.','Labeled measurements and an independent evaluation set.'],
      ['Nov. 23 to 29','Deploy suitable model parameters and test the complete process.','OLED results compared with known sample labels; failures retained.']],
      [1.05,2.75,2.7])
para('Training measurements will be retained for review. The rules or model parameters learned from them can be stored in the microcontroller firmware; the entire raw dataset need not be stored on the PCB. Before reusing old-board data, I will check that the revised board preserves the relevant sensing and scaling behavior. The OLED will remain the main local output for measurements, status, and eventually fruit-condition estimates. Classification performance will be reported only after testing samples that were not used to choose the model.')
heading('4.2 Ethical considerations',2)
para('The IEEE Code of Ethics calls for public safety, realistic technical claims, and proper credit for others\' work [10]. For this project, that means retaining failed trials, labeling planned simulation as unfinished, and distinguishing a displayed voltage from a validated fruit judgment. The prototype will estimate fruit condition under our test procedure; it will not certify food safety. Heated sensors and liquid samples require appropriate separation and supervised handling. Reusing available components and development tools can reduce waste, while accurate reporting of our remaining limitations helps the team make responsible design decisions.')

# References.
newpage();heading('References')
references=[
('[1]', 'Z. Zhang, H. Zhang, and H. Li, "Compact electronic nose for food identification and freshness monitoring," Team 29 Design Document, ECE 445 Senior Design Laboratory, University of Illinois Urbana Champaign, Oct. 2, 2026, unpublished.'),
('[2]', 'Zhengzhou Winsen Electronics Technology Co., Ltd., "Alcohol gas sensor Model MQ-3B," manual, ver. 1.5, Apr. 2018. [Online]. Available: https://www.winsen-sensor.com/d/files/manual/mq-3b.pdf. [Accessed: Nov. 1, 2026].'),
('[3]', 'Zhengzhou Winsen Electronics Technology Co., Ltd., "Winsen MQ sensor," product selection information. [Online]. Available: https://www.winsen-sensor.com/mq-sensor.html. [Accessed: Nov. 1, 2026].'),
('[4]', 'STMicroelectronics, "ST-LINK/V2 in-circuit debugger/programmer for STM8 and STM32," user manual UM1075, rev. 10, Apr. 2024. [Online]. Available: https://www.st.com/resource/en/user_manual/um1075-stlinkv2-incircuit-debuggerprogrammer-for-stm8-and-stm32-stmicroelectronics.pdf. [Accessed: Nov. 1, 2026].'),
('[5]', 'STMicroelectronics, "STM32F072x8 STM32F072xB," datasheet DS9826, rev. 6, Sep. 2019. [Online]. Available: https://www.st.com/resource/en/datasheet/stm32f072cb.pdf. [Accessed: Nov. 1, 2026].'),
('[6]', 'Sensirion AG, "Datasheet SHT3x-DIS Humidity and Temperature Sensor," ver. 7, Dec. 2022. [Online]. Available: https://sensirion.com/media/documents/213E6A3B/63A5A569/Datasheet_SHT3x_DIS.pdf. [Accessed: Nov. 1, 2026].'),
('[7]', 'Solomon Systech Ltd., "SSD1306 128 x 64 dot matrix OLED/PLED segment/common driver with controller," datasheet, rev. 1.1, Apr. 2008. [Online]. Available: https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf. [Accessed: Nov. 1, 2026].'),
('[8]', 'Microchip Technology Inc., "MCP6001/1R/1U/2/4 1 MHz low-power op amp," datasheet DS20001733L, 2020. [Online]. Available: https://ww1.microchip.com/downloads/aemDocuments/documents/MSLD/ProductDocuments/DataSheets/MCP6001-1R-1U-2-4-1-MHz-Low-Power-Op-Amp-DS20001733L.pdf. [Accessed: Nov. 1, 2026].'),
('[9]', 'STMicroelectronics, "How to optimize the ADC accuracy in the STM32 MCUs," application note AN2834, rev. 10, Oct. 2024. [Online]. Available: https://www.st.com/resource/en/application_note/an2834-how-to-optimize-the-adc-accuracy-in-the-stm32-mcus-stmicroelectronics.pdf. [Accessed: Nov. 1, 2026].'),
('[10]', 'IEEE, "IEEE Code of Ethics," reproduced by the IEEE Circuits and Systems Society. [Online]. Available: https://ieee-cas.org/about/ieee-code-ethics. [Accessed: Nov. 1, 2026].'),
]
for label,text in references:
    p=doc.add_paragraph();p.paragraph_format.left_indent=Inches(.32);p.paragraph_format.first_line_indent=Inches(-.32)
    p.paragraph_format.space_after=Pt(9);p.paragraph_format.line_spacing=1.0
    p.paragraph_format.keep_together=True
    r=p.add_run(label+' '+text);r.font.size=Pt(10)

settings=doc.settings.element
up=OxmlElement('w:updateFields');up.set(qn('w:val'),'true');settings.append(up)
doc.core_properties.author='Zhenyu Zhang'
doc.core_properties.title='Electronic Nose Individual Progress Report'
doc.core_properties.subject='ECE 445 Team 29 individual progress as of November 1 2026'
doc.core_properties.comments='Draft prepared from project records; simulation and fruit training remain planned work.'
doc.save(DOCX)
manifest={'docx':str(DOCX),'date':'2026-11-01','author':'Zhenyu Zhang','netid':'zhenyuz6',
          'prose_word_count':sum(len(x.split()) for x in body_words),'figures':3,'references':len(references),
          'simulation':'Planned only; no fabricated simulation results or fruit classification results.',
          'source_pdf':r'C:\Users\zheny\Desktop\ECE445\ECE445_Team29_Electronic_Nose_Design_Document.pdf'}
(ASSETS/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(manifest,indent=2))
