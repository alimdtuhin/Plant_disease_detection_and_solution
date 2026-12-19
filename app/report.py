from io import BytesIO
from xml.sax.saxutils import escape, quoteattr
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Table, TableStyle, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from matplotlib import get_data_path
from pathlib import Path

def pdf(r, photos=False):
    for name, suffix in [('Leaf',''),('LeafBold','-Bold')]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name,str(Path(get_data_path())/'fonts/ttf'/('DejaVuSans'+suffix+'.ttf'))))
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=38,rightMargin=38,topMargin=86,bottomMargin=62,title='LeafCare | '+r['title'])
    def page(c, doc):
        c.setFillColor(HexColor('#124b37'))
        c.rect(0,781,596,61,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1)
        c.setFont('LeafBold',18)
        c.drawString(44,804,'LeafCare')
        c.setFont('Leaf',10)
        c.drawRightString(550,806,'REFERENCE SHEET' if r['reference'] else 'LEAF SCREENING REPORT')
        c.setFillColor(HexColor('#415e52'))
        c.setFont('Leaf',8)
        c.drawString(44,32,'Educational use  /  Confirm findings with a local agricultural adviser before treatment.')
        c.drawRightString(550,32,str(doc.page))
    story=[]
    def write(text,size=10,bold=False,color='#243e35',gap=5,link=None):
        style=ParagraphStyle('text',fontName='LeafBold' if bold else 'Leaf',fontSize=size,
                             leading=size*1.37,spaceBefore=gap,textColor=HexColor(color),keepWithNext=bold)
        text=escape(str(text))
        if link:
            text='<link href='+quoteattr(link)+'><u>'+text+'</u></link>'
        story.append(Paragraph(text,style))
    write(r['date']+'    /    '+r['id'],8,color='#537263')
    write(r['title'],20,True,'#135739')
    write(r['status']+'   /   '+r['crop'],10,True,'#337252')
    write(r['message'])
    for heading,body in r['sections']:
        write(heading,11,True,'#126343',9)
        write(body,gap=2)
    if r['scores']:
        write('Top model scores  /  uncalibrated',10,True)
        for label,score in r['scores']:
            write(f'{label}   {score:.1%}',9,gap=1)
    if photos and r.get('photo'):
        pics=[]
        for im in [r['photo'],r.get('cam')]:
            if im is None: continue
            buf=BytesIO()
            im.save(buf,format='JPEG',quality=90)
            buf.seek(0)
            scale=min(196/im.width,110/im.height)
            pics.append(Image(buf,width=im.width*scale,height=im.height*scale))
        story.append(Spacer(1,8))
        story.append(Table([pics],colWidths=[210]*len(pics),hAlign='LEFT',style=TableStyle([('ALIGN',(0,0),(-1,-1),'CENTER')])))
        write('Leaf photo  /  Grad-CAM shows model influence, not lesion boundaries.' if len(pics)>1 else 'Leaf photo',8)
    if r['source']:
        write('Open source  /  '+r['publisher'],9,color='#00633f',link=r['source'])
    write(r['version'],8,color='#537263')
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return out.getvalue()
