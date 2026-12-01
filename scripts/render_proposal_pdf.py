"""Render the proposal content to a four-page PDF without requiring desktop Office.

Run with the bundled primary-runtime Python. The DOCX is an intermediate source;
its desktop pagination is not claimed to have been verified in this environment.
"""
from pathlib import Path
from io import BytesIO
from xml.sax.saxutils import escape
from docx import Document
from docx.text.paragraph import Paragraph as WordParagraph
from docx.table import Table as WordTable
from docx.oxml.ns import qn
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
STEM='MovieKG_Project_Proposal_HU_HANSEN'
source=ROOT/'docs'/(STEM+'.docx')
target=source.with_suffix('.pdf')
for name,file in [('Arial','arial.ttf'),('Arial-Bold','arialbd.ttf'),('Arial-Italic','ariali.ttf'),('Arial-BoldItalic','arialbi.ttf')]:
    pdfmetrics.registerFont(TTFont(name,'C:/Windows/Fonts/'+file))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='Arial-Bold',italic='Arial-Italic',boldItalic='Arial-BoldItalic')
styles={
 'Normal':ParagraphStyle('Body',fontName='Arial',fontSize=11,leading=12.5,spaceAfter=5,textColor=colors.black),
 'Title':ParagraphStyle('Title',fontName='Arial-Bold',fontSize=19,leading=22,spaceAfter=6,textColor=colors.black),
 'Subtitle':ParagraphStyle('Subtitle',fontName='Arial',fontSize=11.5,leading=14,spaceAfter=7,textColor=colors.black),
 'Heading 1':ParagraphStyle('H1',fontName='Arial-Bold',fontSize=12.5,leading=15,spaceBefore=8,spaceAfter=4,keepWithNext=True,textColor=colors.black),
 'Heading 2':ParagraphStyle('H2',fontName='Arial-Bold',fontSize=11,leading=13,spaceBefore=8,spaceAfter=4,keepWithNext=True,textColor=colors.black),
 'Caption':ParagraphStyle('Caption',fontName='Arial',fontSize=9,leading=11,spaceAfter=5,textColor=colors.black),
}
doc=Document(source)
flow=[]
page_words=[0]

def xmltext(element):
    return ''.join(element.itertext()) if False else ''.join(t.text or '' for t in element.iter(qn('w:t')))

def paragraph_html(p):
    pieces=[]
    for element in p._p:
        if element.tag==qn('w:r'):
            text=escape(xmltext(element))
            if not text:continue
            pr=element.find(qn('w:rPr'))
            if pr is not None and pr.find(qn('w:b')) is not None and pr.find(qn('w:b')).get(qn('w:val'))!='0':text='<b>'+text+'</b>'
            pieces.append(text)
        elif element.tag==qn('w:hyperlink'):
            label=escape(xmltext(element))
            rel_id=element.get(qn('r:id'))
            url=p.part.rels[rel_id].target_ref
            pieces.append('<link href="'+escape(url,{'"':'&quot;'})+'" color="black">'+label+'</link>')
    return ''.join(pieces)

for element in doc.element.body:
    if element.tag==qn('w:p'):
        p=WordParagraph(element,doc)
        if any(br.get(qn('w:type'))=='page' for br in element.iter(qn('w:br'))):
            flow.append(PageBreak());page_words.append(0);continue
        drawings=list(element.iter(qn('a:blip')))
        if drawings:
            rid=drawings[0].get(qn('r:embed'))
            blob=doc.part.related_parts[rid].blob
            im=Image(BytesIO(blob),width=507.6,height=507.6*580/1800)
            im.hAlign='CENTER';flow.append(im);continue
        text=paragraph_html(p)
        if not text:
            flow.append(Spacer(1,3));continue
        style=styles.get(p.style.name,styles['Normal'])
        if p.runs and p.runs[0].font.size:
            size=p.runs[0].font.size.pt
            style=ParagraphStyle('Direct'+str(len(flow)),parent=style,fontSize=size,leading=size*1.15)
        if p.style.name=='Normal' and p.paragraph_format.space_after is not None and p.paragraph_format.space_after.pt<=2:
            style=ParagraphStyle('Ref'+str(len(flow)),parent=style,spaceAfter=2)
        flow.append(Paragraph(text,style));page_words[-1]+=len(p.text.split())
    elif element.tag==qn('w:tbl'):
        table=WordTable(element,doc)
        widths=[column.width.pt for column in table.columns]
        data=[]
        for i,row in enumerate(table.rows):
            cells=[]
            for j,cell in enumerate(row.cells):
                first=cell.paragraphs[0].runs[0]
                size=first.font.size.pt if first.font.size else 9.7
                style=ParagraphStyle('Cell',fontName='Arial-Bold' if i==0 else 'Arial',fontSize=size,leading=size*1.1,textColor=colors.white if i==0 else colors.black,alignment=TA_CENTER if j==0 and len(widths)>2 else TA_LEFT)
                cells.append(Paragraph(escape(cell.text).replace('\n','<br/>'),style));page_words[-1]+=len(cell.text.split())
            data.append(cells)
        rendered=Table(data,colWidths=widths,repeatRows=1,hAlign='CENTER')
        commands=[('GRID',(0,0),(-1,-1),.4,colors.HexColor('#D9D9D9')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#24364B')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('LEFTPADDING',(0,0),(-1,-1),4.25),('RIGHTPADDING',(0,0),(-1,-1),4.25),('TOPPADDING',(0,0),(-1,-1),3.25),('BOTTOMPADDING',(0,0),(-1,-1),3.25)]
        for i in range(2,len(data),2):commands.append(('BACKGROUND',(0,i),(-1,i),colors.HexColor('#F3F5F7')))
        rendered.setStyle(TableStyle(commands));flow.append(rendered)

def footer(canvas,document):
    canvas.saveState();canvas.setFont('Arial',9);canvas.setFillColor(colors.black)
    canvas.drawCentredString(letter[0]/2,22,str(document.page));canvas.restoreState()

pdf=SimpleDocTemplate(str(target),pagesize=letter,rightMargin=50.4,leftMargin=50.4,topMargin=44.64,bottomMargin=44.64,
 title='Movie Knowledge Graph Project Proposal',author='HU HANSEN',subject='Construction and enrichment from structured data and text')
pdf.build(flow,onFirstPage=footer,onLaterPages=footer)
reader=PdfReader(target)
print('PDF_PAGES',len(reader.pages))
print('SOURCE_PAGE_WORDS',page_words)
for i,page in enumerate(reader.pages,1):
    text=page.extract_text()
    print('PAGE',i,'WORDS',len(text.split()),'START',text[:100].replace('\n',' '),'END',text[-100:].replace('\n',' '))
if len(reader.pages)!=4:raise SystemExit('Expected four pages; revise layout before delivery.')
