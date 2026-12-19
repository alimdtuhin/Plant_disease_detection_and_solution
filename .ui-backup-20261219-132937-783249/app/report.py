from io import BytesIO
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from xml.sax.saxutils import escape, quoteattr
def pdf(lines):
    stream=BytesIO()
    styles=getSampleStyleSheet()
    story=[Paragraph('LeafCare | Screening report',styles['Title'])]
    for line in lines:
        text=escape(line)
        if line.startswith('Source: https://'):
            text='<link color="blue" href='+quoteattr(line[8:])+'>Open agricultural guidance source</link>'
        story.extend([Spacer(1,12),Paragraph(text,styles['BodyText'])])
    SimpleDocTemplate(stream,pagesize=A4).build(story)
    return stream.getvalue()
