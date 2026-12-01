"""Build the four-page English proposal using the bundled document runtime."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs'
OUT.mkdir(exist_ok=True)
STEM = 'MovieKG_Project_Proposal_HU_HANSEN'

# All design output is original. Existing findings are read from saved artifacts.
base = json.loads((ROOT/'outputs/task1/empty_database_verification.json').read_text())
assert base['passed']
qs = json.loads((ROOT/'outputs/task1/questions/question_results.json').read_text(encoding='utf-8'))
pilot = json.loads((ROOT/'data/raw/pilot_selection.json').read_text(encoding='utf-8'))
assert len(pilot['films']) == 5

# Exact domain topology, rendered as a diagram rather than generated imagery.
image = Image.new('RGB',(1800,580),'white')
draw = ImageDraw.Draw(image)
font_path = 'C:/Windows/Fonts/arial.ttf'
bold_path = 'C:/Windows/Fonts/arialbd.ttf'
f = ImageFont.truetype(font_path,30)
fb = ImageFont.truetype(bold_path,35)
fs = ImageFont.truetype(font_path,27)
boxes = {
 'person':(35,190,420,380), 'movie1':(685,35,1075,225),
 'movie2':(685,330,1075,520), 'work':(1375,190,1765,380)
}
def arrow(start,end,label,y,dashed=False):
    x1,y1=start; x2,y2=end
    if dashed:
        steps=24
        for i in range(0,steps,2):
            a=i/steps;b=min((i+1)/steps,1)
            draw.line((x1+(x2-x1)*a,y1+(y2-y1)*a,x1+(x2-x1)*b,y1+(y2-y1)*b),fill='#606060',width=4)
    else:
        draw.line((x1,y1,x2,y2),fill='#333333',width=4)
    import math
    angle=math.atan2(y2-y1,x2-x1)
    points=[(x2,y2),(x2-19*math.cos(angle-.45),y2-19*math.sin(angle-.45)),(x2-19*math.cos(angle+.45),y2-19*math.sin(angle+.45))]
    draw.polygon(points,fill='#333333')
    mid=(x1+x2)/2
    bbox=draw.textbbox((0,0),label,font=fs)
    w=bbox[2]-bbox[0]
    draw.rectangle((mid-w/2-8,y-2,mid+w/2+8,y+36),fill='white')
    draw.text((mid,y),label,font=fs,fill='black',anchor='mt')
arrow((420,245),(685,145),'PARTICIPATED_IN',165)
arrow((420,325),(685,410),'PARTICIPATED_IN',387)
arrow((1075,145),(1375,245),'BASED_ON',165,True)
arrow((1075,410),(1375,325),'BASED_ON',387,True)
for key,rect in boxes.items():
    draw.rounded_rectangle(rect,radius=15,fill='#F4F5F6',outline='#555555',width=3)
    title={'person':'Person','movie1':'Movie A','movie2':'Movie B','work':'Work'}[key]
    lines={'person':['nconst  |  name'], 'movie1':['tconst  |  title  |  year'], 'movie2':['tconst  |  title  |  year'], 'work':['work_id  |  title','author  |  kind']}[key]
    x=(rect[0]+rect[2])/2
    draw.text((x,rect[1]+27),title,font=fb,fill='black',anchor='mt')
    for i,line in enumerate(lines): draw.text((x,rect[1]+90+i*38),line,font=f,fill='black',anchor='mt')
draw.text((900,548),'Solid edges are Task 1    Dashed edges are planned Task 2',font=fs,fill='#333333',anchor='mt')
diagram=OUT/'images'/'proposal_schema.png'
diagram.parent.mkdir(exist_ok=True)
image.save(diagram)

D = Document()
sec = D.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=Inches(.62);sec.bottom_margin=Inches(.62)
sec.left_margin=Inches(.7);sec.right_margin=Inches(.7)
sec.footer_distance=Inches(.25)
styles=D.styles
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
    styles[name].font.name='Arial';styles[name].font.color.rgb=RGBColor(0,0,0)
styles['Normal'].font.size=Pt(11)
styles['Normal'].paragraph_format.line_spacing=1.04
styles['Normal'].paragraph_format.space_after=Pt(5)
styles['Title'].font.size=Pt(19)
styles['Title'].paragraph_format.space_after=Pt(5)
styles['Subtitle'].font.size=Pt(11.5)
styles['Subtitle'].paragraph_format.space_after=Pt(7)
for name in ['Heading 1','Heading 2']:
    styles[name].font.size=Pt(12.5 if name=='Heading 1' else 11)
    styles[name].font.bold=True
    styles[name].paragraph_format.space_before=Pt(8)
    styles[name].paragraph_format.space_after=Pt(4)
styles['Caption'].font.size=Pt(9)
styles['Caption'].font.italic=False
styles['Caption'].paragraph_format.space_after=Pt(5)
D.core_properties.title='Movie Knowledge Graph Project Proposal'
D.core_properties.author='HU HANSEN'
D.core_properties.subject='Construction and enrichment from structured IMDb data and text'
D.core_properties.keywords='knowledge graph, IMDb, Neo4j, text extraction, entity matching'
p=sec.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run();r.font.size=Pt(9)
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');r._r.addnext(fld)
md=[]
def title(text): D.add_paragraph(text,'Title');md.extend(['# '+text,''])
def heading(text,level=1): D.add_paragraph(text,'Heading '+str(level));md.extend(['#'*(level+1)+' '+text,''])
def para(text,bold=False,size=None):
    p=D.add_paragraph();r=p.add_run(text);r.bold=bold
    if size:r.font.size=Pt(size)
    md.extend([text,'']);return p

def table(headers,rows,widths,font_size=9.7):
    t=D.add_table(rows=1, cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for c,w in zip(t.columns,widths): c.width=Inches(w)
    for c,text in zip(t.rows[0].cells,headers):c.text=text
    for row in rows:
        cells=t.add_row().cells
        for cell,text in zip(cells,row):cell.text=str(text)
    tblPr=t._tbl.tblPr
    borders=OxmlElement('w:tblBorders')
    for tag in ['top','left','bottom','right','insideH','insideV']:
        b=OxmlElement('w:'+tag);b.set(qn('w:val'),'single');b.set(qn('w:sz'),'4');b.set(qn('w:color'),'D9D9D9');borders.append(b)
    tblPr.append(borders)
    for i,row in enumerate(t.rows):
        trPr=row._tr.get_or_add_trPr()
        cant=OxmlElement('w:cantSplit');trPr.append(cant)
        if i==0:repeat=OxmlElement('w:tblHeader');trPr.append(repeat)
        for j,cell in enumerate(row.cells):
            cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcPr=cell._tc.get_or_add_tcPr()
            margin=OxmlElement('w:tcMar')
            for tag,val in [('top',65),('bottom',65),('left',85),('right',85)]:
                e=OxmlElement('w:'+tag);e.set(qn('w:w'),str(val));e.set(qn('w:type'),'dxa');margin.append(e)
            tcPr.append(margin)
            if i==0 or i%2==0:
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'24364B' if i==0 else 'F3F5F7');tcPr.append(shade)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.02
                if j==0 and len(headers)>2:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.name='Arial';r.font.size=Pt(font_size);r.bold=i==0
                    r.font.color.rgb=RGBColor(255,255,255) if i==0 else RGBColor(0,0,0)
    D.add_paragraph().paragraph_format.space_after=Pt(0)
    md.append('| '+' | '.join(headers)+' |');md.append('| '+' | '.join(['---']*len(headers))+' |')
    for row in rows:md.append('| '+' | '.join(str(x).replace('\n',' / ') for x in row)+' |')
    md.append('');return t

def page():D.add_page_break();md.extend(['<!-- page break -->',''])
def linkrun(p,label,url):
    h=OxmlElement('w:hyperlink');rid=p.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True);h.set(qn('r:id'),rid)
    r=OxmlElement('w:r');pr=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'000000');pr.append(color);sz=OxmlElement('w:sz');sz.set(qn('w:val'),'18');pr.append(sz);r.append(pr);t=OxmlElement('w:t');t.text=label;r.append(t);h.append(r);p._p.append(h)

# PAGE 1

title('Movie Knowledge Graph Project Proposal')
D.add_paragraph('Construction and Enrichment from Structured Data and Text','Subtitle')
para('HU HANSEN  |  23 October 2026',size=10)
para('I propose to extend an existing IMDb movie graph with source-supported links to literary novels. The project will let film enthusiasts trace collaborations and compare adaptations while checking the evidence behind each new fact. The structured baseline has been rebuilt successfully; automated text extraction and its evaluation are planned work.')
heading('1 Users Problem and Scope')
para('The intended users are film enthusiasts and students exploring who worked together and which films adapt the same book. Separate tables make these connections difficult to follow. A graph connects films through people and novels, supporting the five questions on page 2. Answers describe the selected data, not a complete filmography or all end credits.')
para('The retained baseline includes movie records dated 2020 onward. Q3-Q5 are restricted to dataset years 2020-2025. Task 2 adds novels and explicit adaptation facts only. Sequels, remakes, shared franchises, filming locations, recommendation models and a chatbot are outside this proposal. A sequel can share a novel only when its own source text supports that adaptation.')
heading('2 Data Sources and Current Preparation')
para('Structured inputs are IMDb title.basics, title.principals and name.basics TSV files [2]. The current CSV snapshot produces 123,293 Movie nodes, 745,175 Person nodes and 1,538,570 PARTICIPATED_IN relationships. Export hashes, zero-growth reimport checks and an independent empty-database rebuild are saved in outputs/task1. The original TSV download date was not recorded; any reacquisition will record its date and hashes.')
rows=[]
for i,item in enumerate(pilot['films'],3):rows.append([item['movie_title'],str(item['movie_year']),item['movie_id'],f'[{i}]'])
table(['Pilot movie','Year','IMDb ID','Text source'],rows,[3.1,.55,1.9,1.55],10)
para('Five English Wikipedia body excerpts have been saved with source revisions and CC BY-SA attribution. Each is only 10-24 words, sometimes assembled from separate source spans with boundaries recorded. They are development examples, not evaluation data. I plan to expand to 20-30 films with complete relevant passages and negative or ambiguous cases, subject to teacher agreement.')
para('Source examples: Movie {tconst: tt1160419, title: Dune: Part One, year: 2021}; participation {nconst: nm0898288, tconst: tt1160419, role: director}. A saved text clause reads "adapted from the 2006 novel by Louis Bayard" [7]; its film identity is supplied by the article context.',size=10)

# PAGE 2
page();heading('3 Five Questions and Verification')
questions=[
('Q1 Principal credits',
 'Which actors, directors and writers are recorded for Dune: Part One (2021) in the Task 1 baseline?',
 'Task 1 returns person IDs and the recorded actor, actress, director or writer roles for movie tt1160419. The observed result is 15 person-role rows representing 14 people. I check IDs and categories against the source CSV and will manually inspect selected source facts. The writer category can include an original author, not only a screenwriter.'),
('Q2 Shared personnel',
 'Which people are recorded as participating in both Dune: Part One (2021) and Dune: Part Two (2024), and what roles do they have in each film?',
 'Task 1 follows two participation edges through one Person. The observed answer is 15 shared IDs, with roles retained separately for each movie. An independent intersection of the source edge lists confirms the result. I will explain differences from full cast lists rather than claim complete coverage.'),
('Q3 Actor and director collaborations',
 'Which directors worked with Javier Bardem through films dated 2020-2025 in the Task 1 baseline, and which films connect them?',
 'Task 1 follows actor to movie to director using nm0000849. The observed result contains 9 actor-director-film combinations across 8 films and 8 directors. Each row requires an acting credit and a director credit on the same movie. Source CSV joins confirm the pairs and years; co-directors remain separate rows.'),
('Q4 Literary adaptations by the selected director',
 'Which films dated 2020-2025 and directed by Denis Villeneuve are supported by the selected texts as adaptations of literary novels, and which novels do they adapt?',
 'Task 2 combines IMDb director/year facts with text-derived BASED_ON links. Source-backed positive expectations are the two Dune films and Frank Herbert\'s Dune [3,4]. Every returned movie-work link must resolve to an exact supporting passage and a documented identity match. This answer is currently unsupported by the baseline, not a negative finding.'),
('Q5 Films sharing a literary source',
 'Which different films dated 2020-2025 adapt Frank Herbert\'s novel Dune, and which principal cast and crew are recorded for each film?',
 'Task 2 follows two Movie nodes to the same Work and then retrieves their principal personnel. The expected positive pair is tt1160419 and tt15239678 [3,4]. I will verify each adaptation independently, resolve the shared novel identity and return each unordered film pair once. Shared cast alone is insufficient evidence.')]
for label,question,explanation in questions:
    heading(label,2);para(question,bold=True);para(explanation)
para('Q2 and Q3 each traverse at least two domain relationships; Q4 and Q5 add further multi-hop, mixed-source answers. Links to documents do not count as domain hops. Q1-Q3 queries and results are saved; Q4-Q5 files are marked planned and have only passed syntax checks.',size=10)

# PAGE 3
page();heading('4 Graph Model Identity and Evidence')
p=D.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.add_run().add_picture(str(diagram),width=Inches(7.05))
D.add_paragraph('Figure 1  Two movie instances can connect the same person and literary work','Caption')
md.extend(['![Domain schema](images/proposal_schema.png)',''])
para('Movie uses the existing IMDb tconst and Person uses nconst. Work has an immutable local work_id, title, author and kind, initially novel. For example, work:frank-herbert:dune identifies the literary work rather than an edition, franchise or film. A reviewed registry preserves IDs and aliases. Author remains a property in this minimal model [8].')
para('I will resolve movie mentions with title, year, director and article context, and works with title, author and type. Same spelling does not prove identity. Uncertain candidates remain unresolved. BASED_ON points from Movie to Work and accepts only explicitly supported adaptations. Repeated imports merge the same endpoint pair and retain unique supporting evidence IDs.')
para('Versioned files retain document ID, source URL/revision, exact text, text hash and offsets. Evidence records add the resolved IDs, extraction method, run ID and match decision. Run metadata stores code/settings, prompts or rules, model details when applicable and exact raw outputs before correction. The graph stores assertion_id, accepted status and evidence references; a non-empty ID alone is not proof of support.')
heading('5 Five Source Facts Mapped to the Model')
facts=[
 ['F1','IMDb edge CSV: Denis Villeneuve is credited as director on Dune: Part One.','Person nm0898288 -> Movie tt1160419; PARTICIPATED_IN role=director.'],
 ['F2','IMDb edge CSV: Javier Bardem is credited as actor on Dune: Part One.','Person nm0000849 -> Movie tt1160419; PARTICIPATED_IN role=actor.'],
 ['F3','The first Dune film adapts Frank Herbert\'s novel [3].','Movie tt1160419 -> Work Dune; BASED_ON, with passage evidence.'],
 ['F4','Dune: Part Two continues adapting that same novel [4].','Movie tt15239678 -> the SAME Work Dune; separate supporting evidence.'],
 ['F5','Enola Holmes adapts The Case of the Missing Marquess by Nancy Springer [6].','Movie tt7846844 -> Work for the specific novel; not the series node.'],
]
table(['Fact','Source-supported statement','Graph mapping'],facts,[.45,3.35,3.3],9.6)
para('F1-F2 already exist and were checked against the source CSV. F3-F5 are inspected source facts illustrating the proposed mapping; no extraction pipeline or BASED_ON import has yet produced them. The novel links in the Dune and Enola articles provide context where a short excerpt does not name the complete work.',size=10)

# PAGE 4
page();heading('6 Implementation Plan and Deliverables')
table(['Stage','Discussion and deadline','Work and deliverables'],[
 ['Proposal','28 Oct / 3 Nov','Agree questions, schema, corpus size, evaluation sample and submission format.'],
 ['Task 1','17 Nov / 1 Dec','Retain the verified baseline; finish manual source checks and provenance; submit rebuild code, checks and Q1-Q3 results.'],
 ['Task 2','15 Dec / December credit day','Expand texts; extract and match; validate evidence; evaluate baseline/change; run all five questions and compare before/after.'],
],[.8,1.7,4.6],9.5)
para('For Task 1, I will manually verify a proposed 30 source facts spanning movie properties, person properties and participation roles. For Task 2, I will freeze development rules, match mentions to the registry, retain rejected/unresolved outputs and import only accepted facts into the same graph. The public GitHub submission will include code, access instructions, graph exports, checks, saved answers and reconstruction steps. IMDb access and redistribution will follow its non-commercial terms [2]; access instructions can replace restricted uploads.')
heading('7 Evaluation Tools and Fallbacks')
para('Proposed evaluation: 30 complete passages from at least 10 previously unused film articles, including positive, negative and ambiguous cases; the teacher must confirm the size and selection. Exclude the five pilot articles and any other development examples. A person will annotate all Movie/Work mentions, BASED_ON relations and identity matches covered by the schema. Authors are matching context, not new Person extractions. Fix span/type and identity rules before testing; do not tune on this sample.')
para('Compare a rule baseline detecting "based on" with one change: add the cues "adapted from", "adapts" and "adaptation of". Keep the same inputs, entity recognizer, matching rules and scoring. Report entity and relation precision, recall and F1 separately, with correct/incorrect/missed counts. Precision measures correct predictions; recall measures recovered reference items. Relations require correct type, direction and grounded endpoints. For matching, report correct matches, all checked mentions, resolved totals and unresolved cases. Save pre-correction outputs, explain errors and report the actual comparison even without improvement.')
para('Tools: Python 3.11.9, Neo4j Enterprise 2026.10.0, driver 6.4.1, pandas and Cypher; FastAPI/ECharts remain optional presentation tools. The initial extractor uses rules. ChatGPT/Codex assists planning, coding and editing; record session dates and prompts, noting that its exact backend version is not exposed. Any later LLM experiment must log the available model ID/version, settings and raw outputs. LLM responses are not factual sources. If a source is unavailable, use a cited licensed alternative; if a model/API is unavailable, keep the rule pipeline. Reduce corpus size only with teacher agreement, preserving evaluation independence.')
heading('References')
refs=[
 ('[1] Course project assignment brief. Supplied handout, 3 pages. Schedule and submission requirements.',None),
 ('[2] IMDb. Non Commercial Datasets. Data fields, access and licensing.', 'https://data.imdb.com/non-commercial-datasets/'),
 ('[3] Wikipedia contributors. Dune 2021 film. Revision 1380568702.', 'https://en.wikipedia.org/w/index.php?title=Dune_(2021_film)&oldid=1380568702'),
 ('[4] Wikipedia contributors. Dune Part Two. Revision 1380719911.', 'https://en.wikipedia.org/w/index.php?title=Dune:_Part_Two&oldid=1380719911'),
 ('[5] Wikipedia contributors. The White Tiger 2021 film. Revision 1379136852.', 'https://en.wikipedia.org/w/index.php?title=The_White_Tiger_(2021_film)&oldid=1379136852'),
 ('[6] Wikipedia contributors. Enola Holmes film. Revision 1381147107.', 'https://en.wikipedia.org/w/index.php?title=Enola_Holmes_(film)&oldid=1381147107'),
 ('[7] Wikipedia contributors. The Pale Blue Eye. Revision 1381311390.', 'https://en.wikipedia.org/w/index.php?title=The_Pale_Blue_Eye&oldid=1381311390'),
 ('[8] Negro A et al. Knowledge Graphs and LLMs in Action. Manning, 2026. Chapters 3 and 5-8.',None),
]
for text,url in refs:
    p=D.add_paragraph();p.paragraph_format.space_after=Pt(2);p.paragraph_format.line_spacing=1
    r=p.add_run(text+' ');r.font.size=Pt(8.5)
    if url:linkrun(p,'Source',url)
    md.extend([text+(' [Source]('+url+')' if url else ''),''])
para('Web sources inspected 23 October 2026. Wikipedia excerpts retain CC BY-SA 4.0 attribution in data/raw/ATTRIBUTION.md. Evaluation sizes and expanded data volume are proposals for instructor agreement, not completed results.',size=8.5)

D.save(OUT/(STEM+'.docx'))
(OUT/'proposal.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
print('SAVED',OUT/(STEM+'.docx'))
print('Paragraphs',len(D.paragraphs),'tables',len(D.tables))
print('Approximate words',sum(len(p.text.split()) for p in D.paragraphs)+sum(len(c.text.split()) for t in D.tables for row in t.rows for c in row.cells))
